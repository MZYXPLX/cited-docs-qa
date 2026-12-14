"""The answer pipeline with the stand-in embedder and answerer, against the test database."""

from collections.abc import Sequence

import pytest
from conftest import FIXTURES, SERVICE
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.answer import (
    DECLINED,
    INCOMPLETE,
    NOT_COVERED,
    NOTHING_FOUND,
    TOO_FAR,
    UNSUPPORTED,
    AnswerPipeline,
    UnknownModel,
)
from app.answerer import Answerer, Draft, DraftStatus, FakeAnswerer
from app.citations import DraftCitation, DraftSentence
from app.claude import ClaudeError
from app.config import Settings
from app.embeddings import FakeEmbedder
from app.ingest import Ingestor, ingest_path
from app.models import Trace
from app.pricing import Usage, cost_usd
from app.search import Hit

QUESTION = "How many unused days can I carry into the next leave year?"


class Recorder:
    """An answerer that returns the draft it was given, and notes what it was asked."""

    def __init__(self, draft: Draft | Exception) -> None:
        self.draft = draft
        self.asked: list[tuple[str, list[Hit], str]] = []

    def answer(self, question: str, passages: Sequence[Hit], *, model: str) -> Draft:
        self.asked.append((question, list(passages), model))
        if isinstance(self.draft, Exception):
            raise self.draft
        return self.draft


def pipeline_with(engine: Engine, settings: Settings, answerer: Answerer) -> AnswerPipeline:
    embedder = FakeEmbedder(settings.embedding_dim)
    list(ingest_path(Ingestor(engine, embedder, settings), FIXTURES / "library"))
    return AnswerPipeline(engine, embedder, answerer, settings)


def traces(engine: Engine) -> list[Trace]:
    with Session(engine) as session:
        return list(session.scalars(select(Trace).order_by(Trace.created_at)))


def test_a_supported_answer_quotes_its_passages(engine: Engine, settings: Settings) -> None:
    pipeline = pipeline_with(engine, settings, FakeAnswerer())

    outcome = pipeline.ask(f"  {QUESTION}  ", channel="cli", reader=SERVICE)

    reply = outcome.result
    assert reply.status == "answered"
    assert reply.question.text == QUESTION
    assert reply.sentences[0].markers == [1]
    citation = reply.citations[0]
    assert citation.marker == 1
    assert citation.document_title == "Corvale Freight staff handbook"
    assert citation.heading == "Holiday > Carrying days over"
    assert citation.quote == "You may carry up to five unused days into the next leave year."
    chunk = next(h.text for h in outcome.hits if h.chunk_id == citation.chunk_id)
    assert chunk[citation.start_offset : citation.end_offset] == citation.quote

    [trace] = traces(engine)
    assert trace.id == outcome.trace_id
    assert (trace.question, trace.channel, trace.outcome) == (QUESTION, "cli", "answered")
    assert trace.model == "fake-answerer-v1"
    assert trace.embedding_model == "fake-words-v1"
    assert trace.embed_tokens > 0 and trace.input_tokens > 0 and trace.output_tokens > 0
    assert trace.embed_ms > 0 and trace.retrieve_ms > 0 and trace.generate_ms > 0
    assert trace.check_ms > 0
    cited = [c for c in trace.retrieved_chunks if c["cited"]]
    assert str(citation.chunk_id) in {c["chunk_id"] for c in cited}
    assert len(trace.retrieved_chunks) == len(outcome.hits[: settings.search_top_k])


def test_a_far_question_is_refused_without_asking_the_model(
    engine: Engine, settings: Settings
) -> None:
    answerer = Recorder(RuntimeError("must not be asked"))
    pipeline = pipeline_with(engine, settings, answerer)

    outcome = pipeline.ask(
        "Which volcano erupted on Jupiter's moon?", channel="web", reader=SERVICE
    )

    reply = outcome.result
    assert answerer.asked == []
    assert reply.status == "unknown"
    assert reply.reason == TOO_FAR
    assert 2 <= len(reply.closest) <= 3
    for passage in reply.closest:
        chunk = next(h.text for h in outcome.hits if h.chunk_id == passage.chunk_id)
        assert chunk[passage.start_offset : passage.end_offset] == passage.quote
    assert outcome.model is None
    [trace] = traces(engine)
    assert (trace.outcome, trace.model, trace.output_tokens) == ("unknown", None, 0)
    assert trace.generate_ms == 0


def test_the_threshold_is_the_settings(engine: Engine, settings: Settings) -> None:
    strict = settings.model_copy(update={"fake_answer_threshold": 0.99})

    outcome = pipeline_with(engine, strict, FakeAnswerer()).ask(
        QUESTION, channel="web", reader=SERVICE
    )

    assert outcome.result.status == "unknown"
    assert outcome.best_similarity < 0.99


def test_an_empty_library_says_so(engine: Engine, settings: Settings) -> None:
    answerer = Recorder(RuntimeError("must not be asked"))
    pipeline = AnswerPipeline(engine, FakeEmbedder(settings.embedding_dim), answerer, settings)

    outcome = pipeline.ask(QUESTION, channel="web", reader=SERVICE)

    assert outcome.result.status == "unknown"
    assert outcome.result.reason == NOTHING_FOUND
    assert outcome.result.closest == []


def test_an_invented_quote_is_dropped_with_its_sentence(engine: Engine, settings: Settings) -> None:
    pipeline = pipeline_with(engine, settings, FakeAnswerer(invent="some"))

    outcome = pipeline.ask(QUESTION, channel="web", reader=SERVICE)

    reply = outcome.result
    assert reply.status == "answered"
    assert "as much of this as they like" not in " ".join(s.text for s in reply.sentences)
    assert all("they like" not in c.quote for c in reply.citations)
    assert [q.verified for q in outcome.quotes].count(False) == 1


def test_an_answer_with_nothing_but_invented_quotes_becomes_i_dont_know(
    engine: Engine, settings: Settings
) -> None:
    pipeline = pipeline_with(engine, settings, FakeAnswerer(invent="all"))

    outcome = pipeline.ask(QUESTION, channel="web", reader=SERVICE)

    assert outcome.result.status == "unknown"
    assert outcome.result.reason == UNSUPPORTED
    assert outcome.result.closest
    assert [c["cited"] for c in traces(engine)[0].retrieved_chunks].count(True) == 0


@pytest.mark.parametrize(
    ("status", "said", "reason"),
    [
        ("not_covered", "Only holiday is covered.", "Only holiday is covered."),
        ("not_covered", "", NOT_COVERED),
        ("declined", "", DECLINED),
        ("incomplete", "", INCOMPLETE),
        ("answered", "", UNSUPPORTED),  # with no sentences
    ],
)
def test_every_way_of_not_answering_is_i_dont_know(
    engine: Engine, settings: Settings, status: DraftStatus, said: str, reason: str
) -> None:
    draft = Draft(status, "claude-haiku-5-5", Usage(), reason=said)

    outcome = pipeline_with(engine, settings, Recorder(draft)).ask(
        QUESTION, channel="web", reader=SERVICE
    )

    assert outcome.result.status == "unknown"
    assert outcome.result.reason == reason


def test_cost_is_worked_out_from_the_prices_in_the_settings(
    engine: Engine, settings: Settings
) -> None:
    usage = Usage(
        input_tokens=1000, output_tokens=200, cache_write_tokens=600, cache_read_tokens=4000
    )
    draft = Draft(
        "answered",
        "claude-sonnet-5-5",
        usage,
        (DraftSentence("Five days.", (DraftCitation(None, "up to five"),)),),
    )

    outcome = pipeline_with(engine, settings, Recorder(draft)).ask(
        QUESTION, channel="web", reader=SERVICE, model="claude-sonnet-5-5"
    )

    expected = (1000 * 2 + 200 * 10 + 600 * 2.5 + 4000 * 0.10) / 1_000_000
    assert cost_usd(settings, "claude-sonnet-5-5", usage) == pytest.approx(expected)
    assert outcome.result.trace.cost_usd == pytest.approx(expected)  # the fake embedder is free
    [trace] = traces(engine)
    assert trace.generate_cost_usd == pytest.approx(expected)
    assert (trace.cache_write_tokens, trace.cache_read_tokens) == (600, 4000)


def test_a_model_may_be_chosen_from_those_offered(engine: Engine, settings: Settings) -> None:
    answerer = Recorder(Draft("declined", "claude-sonnet-5-5", Usage()))
    pipeline = pipeline_with(engine, settings, answerer)

    pipeline.ask(QUESTION, channel="web", reader=SERVICE)
    pipeline.ask(QUESTION, channel="web", reader=SERVICE, model="claude-sonnet-5-5")

    assert [model for _, _, model in answerer.asked] == [
        "claude-haiku-5-5",
        "claude-sonnet-5-5",
    ]
    with pytest.raises(UnknownModel):
        pipeline.ask(QUESTION, channel="web", reader=SERVICE, model="some-other-model")
    assert len(traces(engine)) == 2  # a refused request is not a question


def test_a_question_that_fails_is_still_traced(engine: Engine, settings: Settings) -> None:
    pipeline = pipeline_with(engine, settings, Recorder(ClaudeError("Could not reach Claude.")))

    with pytest.raises(ClaudeError):
        pipeline.ask(QUESTION, channel="slack", reader=SERVICE)

    [trace] = traces(engine)
    assert (trace.outcome, trace.channel) == ("error", "slack")
    assert trace.embed_tokens > 0
    assert trace.retrieved_chunks
