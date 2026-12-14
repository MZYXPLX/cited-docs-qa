"""The scoreboard (rule 5): run the fixed questions and report how well they went.

The eval has its own database, next to the one in DATABASE_URL, holding the sample corpus and
nothing else, so that what has been added to the library does not change the scores. Stand-in
runs get another one, so that they never replace real embeddings.
"""

import logging
import math
import os
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

import yaml
from alembic import command
from alembic.config import Config
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from sqlalchemy import URL, Engine, create_engine, delete, make_url, select, text
from sqlalchemy.orm import Session

from app import corpus
from app.access import service_reader
from app.answer import AnswerPipeline, Outcome
from app.answerer import get_answerer
from app.citations import find_quote
from app.claude import make_client
from app.config import Settings
from app.embeddings import get_embedder
from app.ingest import Ingestor, ingest_path
from app.judge import Case, ClaudeJudge, FakeJudge, Judge, Verdict
from app.models import Chunk, Document
from app.pricing import cost_usd
from app.schemas import ApiModel, QuestionText, Share, TraceSummary
from app.search import Hit

logger = logging.getLogger(__name__)

BACKEND = Path(__file__).resolve().parents[1]
EVALS = BACKEND.parent / "evals"
QUESTIONS = EVALS / "questions.yaml"
REPORTS = EVALS / "reports"
RECALL_AT = 5
SWEEP = [round(step * 0.05, 2) for step in range(15)]  # 0 to 0.70

QuestionType = Literal["answerable", "unanswerable"]
Subset = Literal["full", "smoke"]


class EvalError(Exception):
    """The eval could not run. The message says what to do."""


# The question set


class Item(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    type: QuestionType
    question: QuestionText
    document: str | None = None  # the file in the corpus that answers it
    snippet: str | None = None  # words of the passage that answers it, exactly
    answer: str | None = None  # the expected answer, for the judge
    note: str = ""  # for an unanswerable question: what is close to it, and why that is not it
    smoke: bool = False  # part of the small set that CI runs

    @model_validator(mode="after")
    def check_expectations(self) -> "Item":
        expected = (self.document, self.snippet, self.answer)
        if self.type == "answerable" and not all(expected):
            raise ValueError(f"{self.id}: an answerable question needs document, snippet, answer")
        if self.type == "unanswerable" and any(expected):
            raise ValueError(f"{self.id}: an unanswerable question has no document or answer")
        return self


class QuestionSet(BaseModel):
    model_config = ConfigDict(extra="forbid")

    questions: list[Item] = Field(min_length=1)

    @model_validator(mode="after")
    def check_ids(self) -> "QuestionSet":
        ids = [item.id for item in self.questions]
        if repeated := sorted({i for i in ids if ids.count(i) > 1}):
            raise ValueError(f"repeated question ids: {', '.join(repeated)}")
        return self


def load_questions(path: Path = QUESTIONS, subset: Subset = "full") -> list[Item]:
    try:
        with path.open("r", encoding="utf-8") as handle:
            items = QuestionSet.model_validate(yaml.safe_load(handle)).questions
    except (yaml.YAMLError, ValidationError) as error:
        raise EvalError(f"{path.name} is not valid: {error}") from error
    return [item for item in items if item.smoke] if subset == "smoke" else items


# The report. The fields the front end's Evaluation screen reads keep its names.


class Scores(ApiModel):
    recall_at5: Share
    mrr: float
    answer_accuracy: Share
    citation_match: Share  # answers whose every quote was found word for word
    expected_cited: Share  # answers to answerable questions that quote the expected passage
    refusal_precision: Share
    refusal_recall: Share


class Quote(ApiModel):
    chunk_id: str | None
    document_title: str | None
    quote: str
    verified: bool


class Retrieved(ApiModel):
    rank: int
    chunk_id: str
    document_title: str
    page: int | None
    heading: str | None
    cited: bool
    text: str
    expected: bool


class Result(ApiModel):
    question_id: str
    question: str
    type: QuestionType
    expected_document: str | None
    rank: int | None
    refused: bool
    verdict: Verdict | None
    quotes_verified: bool | None
    expected_cited: bool | None
    best_similarity: float | None
    trace: TraceSummary
    expected_answer: str
    actual_answer: str | None
    quotes: list[Quote]
    retrieved: list[Retrieved]
    judge_reason: str
    judge_cost_usd: float


class Latency(ApiModel):
    p50_ms: int
    p95_ms: int
    mean_ms: int


class SweepRow(ApiModel):
    threshold: float
    answerable_let_through: Share
    unanswerable_stopped: Share


class Report(ApiModel):
    run_id: str
    started_at: datetime
    commit: str
    model: str
    change: str
    question_count: int
    cost_usd: float
    scores: Scores
    mode: Literal["real", "fake"]
    subset: Subset
    complete: bool  # False when the run stopped at the cost limit
    judge_model: str
    embedding_model: str
    threshold: float
    top_k: int
    latency: Latency
    threshold_sweep: list[SweepRow]
    problems: list[str]
    results: list[Result]


# The eval's own database


def eval_database_url(database_url: str, *, fake: bool) -> URL:
    url = make_url(database_url)
    return url.set(database=f"{url.database}_eval{'_fake' if fake else ''}")


def prepare_database(database_url: str, *, fake: bool) -> Engine:
    """Create the eval database if it is not there, and migrate it."""
    url = eval_database_url(database_url, fake=fake)
    server = create_engine(database_url, isolation_level="AUTOCOMMIT")
    try:
        with server.connect() as connection:
            exists = connection.scalar(
                text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": url.database}
            )
            if not exists:
                connection.execute(text(f'CREATE DATABASE "{url.database}"'))
    finally:
        server.dispose()

    config = Config()
    config.set_main_option("script_location", str(BACKEND / "migrations"))
    config.attributes["database_url"] = url.render_as_string(hide_password=False)
    command.upgrade(config, "head")
    return create_engine(url, pool_pre_ping=True)


def index_corpus(pipeline: AnswerPipeline, directory: Path) -> None:
    """Make the database hold exactly the corpus. Unchanged documents are not embedded again."""
    sources = [entry.url for entry in corpus.read_manifest(directory)]
    with Session(pipeline.engine) as session:
        session.execute(delete(Document).where(Document.source.not_in(sources)))
        session.commit()
    ingestor = Ingestor(pipeline.engine, pipeline.embedder, pipeline.settings)
    failed = [o for o in ingest_path(ingestor, directory) if o.status == "failed"]
    if failed:
        lines = "".join(f"\n  {o.source}: {o.reason}" for o in failed)
        raise EvalError(f"The corpus is not complete. Run: uv run cited fetch{lines}")


def make_eval(
    settings: Settings, *, fake: bool, corpus_directory: Path
) -> tuple[AnswerPipeline, Judge]:
    """The pipeline and judge for a run, over an up-to-date eval database."""
    if fake:
        settings = settings.model_copy(update={"embedder": "fake", "answerer": "fake"})
    # Build the parts that need keys first, so that a missing one stops the run before any work.
    embedder = get_embedder(settings)
    answerer = get_answerer(settings)
    judge = FakeJudge() if fake else ClaudeJudge(make_client(settings), settings)
    engine = prepare_database(settings.database_url, fake=fake)
    pipeline = AnswerPipeline(engine, embedder, answerer, settings)
    index_corpus(pipeline, corpus_directory)
    return pipeline, judge


# Running


def _holds(passage: str, snippet: str) -> bool:
    return find_quote(snippet, passage) is not None


def check_snippets(engine: Engine, items: Sequence[Item], sources: dict[str, str]) -> list[str]:
    """Questions whose expected passage is in no chunk, so that no search could find it."""
    problems = []
    with Session(engine) as session:
        for item in items:
            if item.type != "answerable":
                continue
            source = sources.get(item.document)
            if source is None:
                problems.append(f"{item.id}: {item.document} is not in the corpus")
                continue
            texts = session.scalars(
                select(Chunk.text).join(Chunk.document).where(Document.source == source)
            )
            if not any(_holds(passage, item.snippet) for passage in texts):
                problems.append(f"{item.id}: no passage of {item.document} holds the snippet")
    return problems


@dataclass
class _Run:
    results: list[Result] = field(default_factory=list)
    cost_usd: float = 0


def _result(
    item: Item, outcome: Outcome, source: str | None, title: str | None, judge: Judge, s: Settings
) -> Result:
    def expected(hit: Hit) -> bool:
        return source is not None and hit.source == source and _holds(hit.text, item.snippet)

    reply = outcome.result
    refused = reply.status == "unknown"
    ranked = list(enumerate(outcome.hits, start=1))
    rank = next((position for position, hit in ranked if expected(hit)), None)
    read = outcome.hits[: s.search_top_k]
    by_id = {hit.chunk_id: hit for hit in read}
    cited = set() if refused else {c.chunk_id for c in reply.citations}
    actual = None if refused else " ".join(sentence.text for sentence in reply.sentences)

    verdict, reason, judge_cost = None, "", 0.0
    if item.type == "answerable" and actual is not None:
        passage = next((hit.text for _, hit in ranked if expected(hit)), item.snippet)
        judgement = judge.judge(Case(item.question, item.answer, passage, actual))
        verdict, reason = judgement.verdict, judgement.reason
        judge_cost = cost_usd(s, judgement.model, judgement.usage, requested=judge.model)
    elif refused:
        reason = reply.reason

    # The five closest, and the expected passage as well if it ranked below them.
    shown = list(read)
    shown += [hit for position, hit in ranked if position == rank and position > len(read)]
    position_of = {hit.chunk_id: position for position, hit in ranked}
    return Result(
        question_id=item.id,
        question=item.question,
        type=item.type,
        expected_document=title,
        rank=rank,
        refused=refused,
        verdict=verdict,
        quotes_verified=None if refused else all(q.verified for q in outcome.quotes),
        expected_cited=(
            None
            if item.type != "answerable" or refused
            else any(expected(by_id[chunk_id]) for chunk_id in cited)
        ),
        best_similarity=outcome.best_similarity,
        trace=reply.trace,
        expected_answer=item.answer or "No document answers this, so the reply should say so.",
        actual_answer=actual,
        quotes=[
            Quote(
                chunk_id=str(q.chunk_id) if q.chunk_id else None,
                document_title=by_id[q.chunk_id].title if q.chunk_id in by_id else None,
                quote=q.quote,
                verified=q.verified,
            )
            for q in outcome.quotes
        ],
        retrieved=[
            Retrieved(
                rank=position_of[hit.chunk_id],
                chunk_id=str(hit.chunk_id),
                document_title=hit.title,
                page=hit.page,
                heading=hit.heading,
                cited=hit.chunk_id in cited,
                text=hit.text,
                expected=expected(hit),
            )
            for hit in shown
        ],
        judge_reason=reason,
        judge_cost_usd=judge_cost,
    )


def run_eval(
    pipeline: AnswerPipeline,
    judge: Judge,
    items: Sequence[Item],
    *,
    corpus_directory: Path,
    subset: Subset,
    fake: bool,
    model: str | None = None,
    note: str = "",
    progress: Callable[[str], None] = lambda _: None,
) -> Report:
    settings = pipeline.settings
    started = datetime.now(UTC)
    manifest = corpus.read_manifest(corpus_directory)
    sources = {entry.file: entry.url for entry in manifest}
    titles = {entry.file: entry.title for entry in manifest}
    problems = check_snippets(pipeline.engine, items, sources)
    # Every question is asked as the service person, who reads every document with a group.
    with Session(pipeline.engine) as session:
        reader = service_reader(session, settings)

    run = _Run()
    for number, item in enumerate(items, start=1):
        if run.cost_usd >= settings.eval_max_cost_usd:
            problems.append(
                f"Stopped after {number - 1} of {len(items)} questions: the run reached "
                f"EVAL_MAX_COST_USD ({settings.eval_max_cost_usd})."
            )
            break
        outcome = pipeline.ask(
            item.question,
            channel="eval",
            reader=reader,
            model=model,
            depth=settings.search_candidates,
        )
        result = _result(
            item,
            outcome,
            sources.get(item.document),
            titles.get(item.document),
            judge,
            settings,
        )
        run.results.append(result)
        run.cost_usd += result.trace.cost_usd + result.judge_cost_usd
        said = "I don't know" if result.refused else result.verdict or "answered"
        progress(f"{number:>3}/{len(items)}  {item.id:<28} {said}")

    model = model or settings.answer_model
    return Report(
        run_id=started.strftime("%Y%m%dT%H%M%SZ"),
        started_at=started,
        commit=current_commit(),
        model="fake-answerer-v1" if fake else model,
        change=note,
        question_count=len(run.results),
        cost_usd=run.cost_usd,
        scores=score(run.results),
        mode="fake" if fake else "real",
        subset=subset,
        complete=len(run.results) == len(items),
        judge_model=judge.model,
        embedding_model=pipeline.embedder.model,
        threshold=settings.threshold_for(pipeline.embedder.model),
        top_k=settings.search_top_k,
        latency=latency(run.results),
        threshold_sweep=sweep(run.results),
        problems=problems,
        results=run.results,
    )


# Scores


def _share(results: Sequence[Result], test: Callable[[Result], object]) -> Share:
    return Share(hits=sum(bool(test(r)) for r in results), of=len(results))


def score(results: Sequence[Result]) -> Scores:
    answerable = [r for r in results if r.type == "answerable"]
    unanswerable = [r for r in results if r.type == "unanswerable"]
    answered = [r for r in results if not r.refused]
    refused = [r for r in results if r.refused]
    reciprocal = [1 / r.rank if r.rank else 0 for r in answerable]
    return Scores(
        recall_at5=_share(answerable, lambda r: r.rank and r.rank <= RECALL_AT),
        mrr=sum(reciprocal) / len(reciprocal) if reciprocal else 0,
        answer_accuracy=_share(answerable, lambda r: r.verdict == "correct"),
        citation_match=_share(answered, lambda r: r.quotes_verified),
        expected_cited=_share([r for r in answerable if not r.refused], lambda r: r.expected_cited),
        refusal_precision=_share(refused, lambda r: r.type == "unanswerable"),
        refusal_recall=_share(unanswerable, lambda r: r.refused),
    )


def latency(results: Sequence[Result]) -> Latency:
    """Whole questions, without the judge. Percentiles are the nearest rank."""
    totals = sorted(sum(r.trace.latency_ms.model_dump().values()) for r in results)
    if not totals:
        return Latency(p50_ms=0, p95_ms=0, mean_ms=0)

    def at(share: float) -> int:
        return totals[max(math.ceil(share * len(totals)) - 1, 0)]

    return Latency(p50_ms=at(0.5), p95_ms=at(0.95), mean_ms=round(sum(totals) / len(totals)))


def sweep(results: Sequence[Result]) -> list[SweepRow]:
    """What each threshold would have done before Claude was asked."""
    answerable = [r for r in results if r.type == "answerable"]
    unanswerable = [r for r in results if r.type == "unanswerable"]

    def row(threshold: float) -> SweepRow:
        def passes(result: Result) -> bool:
            return result.best_similarity is not None and result.best_similarity >= threshold

        return SweepRow(
            threshold=threshold,
            answerable_let_through=_share(answerable, passes),
            unanswerable_stopped=_share(unanswerable, lambda r: not passes(r)),
        )

    return [row(threshold) for threshold in SWEEP]


def current_commit() -> str:
    """The short commit id, read from the repository's files rather than by running git."""
    if sha := os.environ.get("GITHUB_SHA"):
        return sha[:7]
    git = BACKEND.parent / ".git"
    try:
        head = (git / "HEAD").read_text(encoding="utf-8").strip()
        if not head.startswith("ref: "):
            return head[:7]
        name = head.removeprefix("ref: ")
        if (git / name).is_file():
            return (git / name).read_text(encoding="utf-8").strip()[:7]
        for line in (git / "packed-refs").read_text(encoding="utf-8").splitlines():
            if line.endswith(f" {name}"):
                return line[:7]
    except OSError:
        pass
    return "unknown"


# Writing


def _percent(share: Share) -> str:
    if not share.of:
        return "n/a"
    return f"{share.hits / share.of:.0%} ({share.hits} of {share.of})"


def _score_rows(s: Scores) -> list[str]:
    """The rows of a Markdown table of the scores."""
    return [
        f"| Retrieval recall@5 | {_percent(s.recall_at5)} |",
        f"| Retrieval MRR | {s.mrr:.3f} |",
        f"| Answer accuracy (judge) | {_percent(s.answer_accuracy)} |",
        f"| Answers with every quote word for word | {_percent(s.citation_match)} |",
        f"| Answers that quote the expected passage | {_percent(s.expected_cited)} |",
        f"| Refusal precision | {_percent(s.refusal_precision)} |",
        f"| Refusal recall | {_percent(s.refusal_recall)} |",
    ]


def markdown(report: Report) -> str:
    lines = [
        f"# Eval run {report.run_id}",
        "",
    ]
    if report.mode == "fake":
        lines += [
            "**Stand-in run.** The embedder, answerer and judge are fakes that only match "
            "words. These numbers show that the harness works and nothing about quality.",
            "",
        ]
    lines += [
        f"Questions: {report.question_count} ({report.subset}). Answer model: {report.model}. "
        f"Embeddings: {report.embedding_model}. Judge: {report.judge_model}. Commit: "
        f"{report.commit}. Threshold: {report.threshold}. Passages read: {report.top_k}.",
    ]
    if report.change:
        lines += ["", f"What changed: {report.change}"]
    if not report.complete:
        lines += ["", "**This run did not finish.** The scores cover only the questions asked."]
    lines += [
        "",
        "## Scores",
        "",
        "| Score | Result |",
        "|---|---|",
        *_score_rows(report.scores),
        "",
        f"Cost, answering and judging: ${report.cost_usd:.4f}. Time per question, without the "
        f"judge: median {report.latency.p50_ms} ms, 95th percentile {report.latency.p95_ms} ms, "
        f"mean {report.latency.mean_ms} ms.",
    ]
    if report.problems:
        lines += ["", "## Problems", "", *(f"- {problem}" for problem in report.problems)]

    lines += [
        "",
        "## Threshold",
        "",
        "What each value of the threshold would have done before Claude was asked. \"I don't "
        'know" below it costs nothing, so it should stop as many unanswerable questions as it '
        "can while letting every answerable one through.",
        "",
        "| Threshold | Answerable let through | Unanswerable stopped |",
        "|---|---|---|",
        *(
            f"| {row.threshold:.2f} | {_percent(row.answerable_let_through)} "
            f"| {_percent(row.unanswerable_stopped)} |"
            for row in report.threshold_sweep
        ),
        "",
        "## Questions",
        "",
        "| Question | Type | Rank | Closest | Reply | Quotes |",
        "|---|---|---|---|---|---|",
    ]
    for r in report.results:
        reply = "I don't know" if r.refused else r.verdict or "answered"
        quotes = (
            "" if r.quotes_verified is None else "all found" if r.quotes_verified else "not all"
        )
        closest = "" if r.best_similarity is None else f"{r.best_similarity:.2f}"
        lines.append(
            f"| {r.question_id} | {r.type} | {r.rank or ''} | {closest} | {reply} | {quotes} |"
        )
    return "\n".join(lines) + "\n"


def write_report(report: Report, directory: Path) -> tuple[Path, Path]:
    directory.mkdir(parents=True, exist_ok=True)
    stem = f"{report.mode}-{report.subset}-{report.run_id}"
    json_path, markdown_path = directory / f"{stem}.json", directory / f"{stem}.md"
    json_path.write_text(
        report.model_dump_json(by_alias=True, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    markdown_path.write_text(markdown(report), encoding="utf-8", newline="\n")
    return json_path, markdown_path


def read_reports(directory: Path) -> list[tuple[Path, Report]]:
    """The reports in a folder with their files, newest first. A file that is not a whole
    report is skipped."""
    reports = []
    for path in directory.glob("*.json"):
        try:
            reports.append((path, Report.model_validate_json(path.read_bytes())))
        except (OSError, ValueError) as error:
            logger.warning("Skipping the report %s: %s", path.name, type(error).__name__)
    return sorted(reports, key=lambda found: found[1].started_at, reverse=True)


# The results in the README

README = BACKEND.parent / "README.md"
RESULTS_START = "<!-- eval results: start -->"
RESULTS_END = "<!-- eval results: end -->"
NO_RESULTS = (
    "No full run of the question set with real models has been recorded yet, so there are no "
    "scores to show."
)


def results_block(report: Report | None, link: str | None = None) -> str:
    """What the README says about `report`, or that there is none."""
    if report is None:
        return NO_RESULTS
    started = report.started_at
    answering = sum(r.trace.cost_usd for r in report.results) / len(report.results)
    lines = [
        f"From run `{report.run_id}` of {started.day} {started:%B %Y}, commit "
        f"`{report.commit}`: all {report.question_count} questions, answers by "
        f"`{report.model}`, embeddings by `{report.embedding_model}`, judged by "
        f"`{report.judge_model}`, threshold {report.threshold}, {report.top_k} passages read.",
        "",
        "| Measure | Result |",
        "|---|---|",
        *_score_rows(report.scores),
        f"| Time per question, median | {report.latency.p50_ms} ms |",
        f"| Time per question, 95th percentile | {report.latency.p95_ms} ms |",
        f"| Cost per question | ${answering:.4f} |",
        f"| Cost of the whole run, with judging | ${report.cost_usd:.2f} |",
    ]
    if link:
        lines += ["", f"[The full report]({link}) lists every question."]
    return "\n".join(lines)


def replace_results(text: str, block: str) -> str:
    """`text` with `block` between the two marker comments, keeping its line endings."""
    start, end = text.find(RESULTS_START), text.find(RESULTS_END)
    if text.count(RESULTS_START) != 1 or text.count(RESULTS_END) != 1 or end < start:
        raise EvalError(
            f"The README needs the lines {RESULTS_START} and {RESULTS_END}, once each and in "
            "that order."
        )
    newline = "\r\n" if "\r\n" in text else "\n"
    body = newline.join(["", "", *block.split("\n"), "", ""])
    return text[: start + len(RESULTS_START)] + body + text[end:]


def readme_with_results(readme: Path, reports: Path) -> tuple[str, Report | None]:
    """The README's text with the results of the newest complete run of the whole question set
    with real models. A stand-in run says nothing about quality, and a small or unfinished one
    would misstate it. A report named *.local.* is not kept in git, so it is not shown."""
    path, report = next(
        (
            (path, report)
            for path, report in read_reports(reports)
            if report.mode == "real"
            and report.subset == "full"
            and report.complete
            and ".local." not in path.name
        ),
        (None, None),
    )
    link = None
    if path is not None:
        summary = path.with_suffix(".md").resolve()
        if summary.is_file() and summary.is_relative_to(readme.parent.resolve()):
            link = summary.relative_to(readme.parent.resolve()).as_posix()
    text = readme.read_bytes().decode("utf-8")
    return replace_results(text, results_block(report, link)), report
