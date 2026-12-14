"""From a question to a cited answer or "I don't know", with one trace either way.

embed the question, retrieve passages, stop there if none is close enough, otherwise have the
model draft an answer and keep only what its quotes really back.
"""

import logging
import math
import time
import uuid
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field

from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.access import Reader
from app.answerer import Answerer, DraftStatus, get_answerer
from app.citations import QuoteCheck, best_sentence, check_sentences, utf16_offset
from app.config import Settings
from app.embeddings import Embedder, get_embedder
from app.models import Trace
from app.pricing import Usage, cost_usd
from app.schemas import (
    STAGES,
    Answer,
    Channel,
    Citation,
    Passage,
    Question,
    Refusal,
    Sentence,
    Stage,
    StageLatency,
    TraceSummary,
)
from app.search import Hit, search_embedded

logger = logging.getLogger(__name__)

# The reasons shown with "I don't know". The model gives its own when it finds no support.
NOTHING_FOUND = "Nothing in the documents matched this question."
TOO_FAR = "No passage in the documents was close enough to this question to answer from."
NOT_COVERED = "The closest passages do not answer this question."
UNSUPPORTED = (
    "An answer was drafted, but it could not be backed by exact quotes from the documents, "
    "so it has been left out."
)
DECLINED = "The model declined to answer this question."
INCOMPLETE = "An answer could not be completed. Try asking again."


class UnknownModel(ValueError):
    pass


@dataclass(frozen=True)
class Tuning:
    """The answering choices in force for one question (see the Settings screen)."""

    model: str
    threshold: float  # "I don't know" below this cosine similarity
    top_k: int  # passages the model reads


@dataclass
class _Run:
    """What is measured while one question is answered."""

    question: str
    channel: Channel
    reader: Reader
    top_k: int
    visitor_id: uuid.UUID | None = None
    ms: dict[Stage, float] = field(default_factory=lambda: dict.fromkeys(STAGES, 0.0))
    cost: dict[Stage, float] = field(default_factory=lambda: dict.fromkeys(STAGES, 0.0))
    embed_tokens: int = 0
    model: str | None = None
    usage: Usage = Usage()
    hits: list[Hit] = field(default_factory=list)
    best_similarity: float | None = None
    draft_status: DraftStatus | None = None
    quotes: tuple[QuoteCheck, ...] = ()

    @contextmanager
    def timed(self, stage: Stage) -> Iterator[None]:
        started = time.perf_counter()
        try:
            yield
        finally:
            self.ms[stage] += (time.perf_counter() - started) * 1000

    def milliseconds(self) -> dict[Stage, int]:
        """Whole milliseconds, rounded up: 0 is kept for a stage that did not run."""
        return {stage: math.ceil(ms) for stage, ms in self.ms.items()}

    def summary(self) -> TraceSummary:
        return TraceSummary(
            cost_usd=sum(self.cost.values()),
            latency_ms=StageLatency(**self.milliseconds()),
        )


@dataclass(frozen=True)
class Outcome:
    """The reply, and what was behind it, which the eval needs."""

    result: Answer | Refusal
    trace_id: uuid.UUID
    hits: list[Hit]  # closest first; the model saw the first `search_top_k`
    best_similarity: float | None
    model: str | None  # the model that drafted an answer, or null when none was asked
    draft_status: DraftStatus | None
    quotes: tuple[QuoteCheck, ...]  # every quote the model offered, kept or not


class AnswerPipeline:
    def __init__(
        self, engine: Engine, embedder: Embedder, answerer: Answerer, settings: Settings
    ) -> None:
        self.engine = engine
        self.embedder = embedder
        self.answerer = answerer
        self.settings = settings

    def default_tuning(self) -> Tuning:
        """What the configuration says, for when nothing has been saved."""
        settings = self.settings
        return Tuning(
            settings.answer_model,
            settings.threshold_for(self.embedder.model),
            settings.search_top_k,
        )

    def ask(
        self,
        question: str,
        *,
        channel: Channel,
        reader: Reader,
        model: str | None = None,
        depth: int = 0,
        tuning: Tuning | None = None,
        visitor_id: uuid.UUID | None = None,
    ) -> Outcome:
        """`reader` is whose access the search runs with. `depth` retrieves further than the
        model reads, to see where a passage ranked. `visitor_id` goes on the trace."""
        settings = self.settings
        tuning = tuning or self.default_tuning()
        model = model or tuning.model
        if model not in {settings.answer_model, *settings.answer_models}:
            offered = ", ".join(settings.answer_models)
            raise UnknownModel(f"Unknown model '{model}'. Choose one of: {offered}.")

        run = _Run(
            question=question.strip(),
            channel=channel,
            reader=reader,
            top_k=tuning.top_k,
            visitor_id=visitor_id,
        )
        try:
            result = self._reply(run, model, tuning, max(depth, tuning.top_k))
        except Exception:
            # A question that failed is traced too: it may already have cost something.
            try:
                self._record(run, "error")
            except Exception:
                logger.exception("Could not write the trace of a failed question")
            raise
        trace_id = self._record(run, result.status)
        return Outcome(
            result,
            trace_id,
            run.hits,
            run.best_similarity,
            run.model,
            run.draft_status,
            run.quotes,
        )

    def _reply(self, run: _Run, model: str, tuning: Tuning, depth: int) -> Answer | Refusal:
        settings = self.settings
        with run.timed("embed"):
            embedded = self.embedder.embed_query(run.question)
        run.embed_tokens = embedded.tokens
        run.cost["embed"] = cost_usd(
            settings, self.embedder.model, Usage(input_tokens=embedded.tokens)
        )

        with run.timed("retrieve"), Session(self.engine) as session:
            found = search_embedded(
                session,
                embedded,
                run.question,
                reader=run.reader,
                model=self.embedder.model,
                limit=depth,
                candidates=max(settings.search_candidates, depth),
                rrf_k=settings.rrf_k,
            )
        run.hits, run.best_similarity = found.hits, found.best_similarity

        if not found.hits:
            return self._unknown(run, NOTHING_FOUND)
        if found.best_similarity is None or found.best_similarity < tuning.threshold:
            return self._unknown(run, TOO_FAR)

        passages = found.hits[: tuning.top_k]
        with run.timed("generate"):
            draft = self.answerer.answer(run.question, passages, model=model)
        run.model, run.usage, run.draft_status = draft.model, draft.usage, draft.status
        run.cost["generate"] = cost_usd(settings, draft.model, draft.usage, requested=model)

        if draft.status == "not_covered":
            return self._unknown(run, draft.reason or NOT_COVERED)
        if draft.status == "declined":
            return self._unknown(run, DECLINED)
        if draft.status == "incomplete":
            return self._unknown(run, INCOMPLETE)

        with run.timed("check"):
            checked = check_sentences(
                draft.sentences,
                {hit.chunk_id: hit.text for hit in passages},
                min_words=settings.quote_min_words,
            )
        run.quotes = checked.quotes
        if not checked.sentences:
            return self._unknown(run, UNSUPPORTED)

        by_id = {hit.chunk_id: hit for hit in passages}
        citations = [
            Citation(
                marker=c.marker,
                **_passage(by_id[c.chunk_id], c.start, c.end).model_dump(),
            )
            for c in checked.citations
        ]
        return Answer(
            status="answered",
            question=Question(text=run.question),
            sentences=[Sentence(text=s.text, markers=list(s.markers)) for s in checked.sentences],
            citations=citations,
            trace=run.summary(),
        )

    def _unknown(self, run: _Run, reason: str) -> Refusal:
        with run.timed("check"):
            closest = []
            for hit in run.hits[: self.settings.refusal_passages]:
                (start, end), _ = best_sentence(run.question, hit.text)
                closest.append(_passage(hit, start, end))
        return Refusal(
            status="unknown",
            question=Question(text=run.question),
            reason=reason,
            closest=closest,
            trace=run.summary(),
        )

    def _record(self, run: _Run, outcome: str) -> uuid.UUID:
        cited = {q.chunk_id for q in run.quotes if q.verified} if outcome == "answered" else set()
        read = run.hits[: run.top_k]
        trace = Trace(
            question=run.question,
            channel=run.channel,
            person_id=run.reader.person_id,
            visitor_id=run.visitor_id,
            outcome=outcome,
            model=run.model,
            embedding_model=self.embedder.model,
            embed_tokens=run.embed_tokens,
            input_tokens=run.usage.input_tokens,
            output_tokens=run.usage.output_tokens,
            cache_write_tokens=run.usage.cache_write_tokens,
            cache_read_tokens=run.usage.cache_read_tokens,
            retrieved_chunks=_retrieved(read, cited),
            **{f"{stage}_ms": ms for stage, ms in run.milliseconds().items()},
            **{f"{stage}_cost_usd": cost for stage, cost in run.cost.items()},
        )
        with Session(self.engine) as session:
            session.add(trace)
            session.commit()
            return trace.id


def _passage(hit: Hit, start: int, end: int) -> Passage:
    """`start` and `end` are Python character offsets in the chunk."""
    return Passage(
        chunk_id=hit.chunk_id,
        document_id=hit.document_id,
        document_title=hit.title,
        page=hit.page,
        heading=hit.heading,
        quote=hit.text[start:end],
        start_offset=utf16_offset(hit.text, start),
        end_offset=utf16_offset(hit.text, end),
    )


def _retrieved(hits: Sequence[Hit], cited: set[uuid.UUID | None]) -> list[dict]:
    """What the trace keeps of each passage the model read. The document id lets the trace be
    shown later without the passages its reader can no longer see."""
    return [
        {
            "chunk_id": str(hit.chunk_id),
            "document_id": str(hit.document_id),
            "document_title": hit.title,
            "page": hit.page,
            "heading": hit.heading,
            "cited": hit.chunk_id in cited,
        }
        for hit in hits
    ]


def build_pipeline(engine: Engine, settings: Settings) -> AnswerPipeline:
    return AnswerPipeline(engine, get_embedder(settings), get_answerer(settings), settings)
