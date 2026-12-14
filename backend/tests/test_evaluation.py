import json
import uuid
from collections.abc import Iterator
from functools import cache
from pathlib import Path

import pytest
from sqlalchemy import URL, create_engine, text

from app import corpus
from app.chunking import chunk_document
from app.citations import find_quote
from app.config import Settings
from app.evaluation import (
    EVALS,
    EvalError,
    Result,
    eval_database_url,
    latency,
    load_questions,
    make_eval,
    run_eval,
    score,
    sweep,
    write_report,
)
from app.loaders import load_bytes
from app.schemas import StageLatency, TraceSummary

CORPUS = EVALS / "corpus"


# The question set that is committed


def test_the_question_set_has_both_kinds_in_full_and_in_the_smoke_part() -> None:
    items = load_questions()

    assert len(items) >= 50
    assert sum(item.type == "answerable" for item in items) >= 40
    assert sum(item.type == "unanswerable" for item in items) >= 12
    assert {item.type for item in load_questions(subset="smoke")} == {"answerable", "unanswerable"}


def test_every_expected_document_is_in_the_sample_corpus() -> None:
    files = {entry.file for entry in corpus.read_manifest(CORPUS)}

    assert {item.document for item in load_questions() if item.document} <= files


def test_every_expected_snippet_is_whole_in_one_passage(settings: Settings) -> None:
    manifest = {entry.file: entry for entry in corpus.read_manifest(CORPUS)}
    if not all((CORPUS / file).is_file() for file in manifest):
        pytest.skip("the sample corpus is not downloaded: uv run cited fetch")

    @cache
    def passages(file: str) -> list[str]:
        loaded = load_bytes((CORPUS / file).read_bytes(), name=file, source=manifest[file].url)
        spans = chunk_document(
            loaded,
            target_tokens=settings.chunk_target_tokens,
            max_tokens=settings.chunk_max_tokens,
            overlap_tokens=settings.chunk_overlap_tokens,
        )
        return [loaded.text[span.start : span.end] for span in spans]

    missing = [
        item.id
        for item in load_questions()
        if item.document
        and not any(find_quote(item.snippet, passage) for passage in passages(item.document))
    ]

    assert missing == []


ANSWERABLE = """
  - {id: a, type: answerable, question: Why?, document: files/a.html, snippet: so, answer: So.}
"""


@pytest.mark.parametrize(
    "questions",
    [
        "  - {id: a, type: answerable, question: Why?, document: files/a.html, answer: So.}\n",
        "  - {id: a, type: unanswerable, question: Why?, answer: So.}\n",
        "  - {id: a, type: unanswerable, question: Why?, colour: red}\n",
        ANSWERABLE + ANSWERABLE,
    ],
    ids=["no snippet", "answer to the unanswerable", "unknown field", "repeated id"],
)
def test_a_broken_question_set_is_refused(tmp_path: Path, questions: str) -> None:
    path = tmp_path / "questions.yaml"
    path.write_text(f"questions:\n{questions}", encoding="utf-8")

    with pytest.raises(EvalError, match="questions.yaml is not valid"):
        load_questions(path)


# Scores


def result(
    kind: str,
    *,
    rank: int | None = None,
    refused: bool = False,
    verdict: str | None = None,
    verified: bool | None = None,
    cited: bool | None = None,
    similarity: float | None = None,
    total_ms: int = 0,
) -> Result:
    return Result(
        question_id=str(uuid.uuid4()),
        question="?",
        type=kind,
        expected_document=None,
        rank=rank,
        refused=refused,
        verdict=verdict,
        quotes_verified=verified,
        expected_cited=cited,
        best_similarity=similarity,
        trace=TraceSummary(
            cost_usd=0, latency_ms=StageLatency(embed=total_ms, retrieve=0, generate=0, check=0)
        ),
        expected_answer="",
        actual_answer=None,
        quotes=[],
        retrieved=[],
        judge_reason="",
        judge_cost_usd=0,
    )


def test_the_scores_count_what_their_names_say() -> None:
    scores = score(
        [
            result("answerable", rank=1, verdict="correct", verified=True, cited=True),
            result("answerable", rank=8, verdict="partial", verified=False, cited=False),
            result("answerable", refused=True),
            result("unanswerable", refused=True),
            result("unanswerable", verified=True),
        ]
    )

    assert (scores.recall_at5.hits, scores.recall_at5.of) == (1, 3)
    assert scores.mrr == pytest.approx((1 + 1 / 8 + 0) / 3)
    assert (scores.answer_accuracy.hits, scores.answer_accuracy.of) == (1, 3)
    assert (scores.citation_match.hits, scores.citation_match.of) == (2, 3)
    assert (scores.expected_cited.hits, scores.expected_cited.of) == (1, 2)
    assert (scores.refusal_precision.hits, scores.refusal_precision.of) == (1, 2)
    assert (scores.refusal_recall.hits, scores.refusal_recall.of) == (1, 2)


def test_the_sweep_shows_what_each_threshold_would_have_done() -> None:
    rows = sweep(
        [
            result("answerable", similarity=0.6),
            result("answerable", similarity=0.3),
            result("answerable"),  # nothing was found, which no threshold lets through
            result("unanswerable", similarity=0.2),
            result("unanswerable", similarity=0.5),
        ]
    )

    row = next(row for row in rows if row.threshold == 0.25)

    assert (row.answerable_let_through.hits, row.answerable_let_through.of) == (2, 3)
    assert (row.unanswerable_stopped.hits, row.unanswerable_stopped.of) == (1, 2)


def test_latency_percentiles_are_the_nearest_rank() -> None:
    times = latency([result("answerable", total_ms=ms) for ms in (40, 10, 30, 20)])

    assert (times.p50_ms, times.p95_ms, times.mean_ms) == (20, 40, 25)


def test_the_eval_keeps_to_its_own_databases() -> None:
    url = "postgresql+psycopg://someone:secret@localhost:5433/cited"

    assert eval_database_url(url, fake=False).database == "cited_eval"
    assert eval_database_url(url, fake=True).database == "cited_eval_fake"


# A whole run with the stand-ins


def page(title: str, sentence: str) -> str:
    return (
        f"<!doctype html><html><head><title>{title}</title></head>"
        f"<body><main><h1>{title}</h1><p>{sentence}</p></main></body></html>"
    )


@pytest.fixture
def small_corpus(tmp_path: Path) -> Path:
    pages = {
        "leave": ("Annual leave", "Full time staff get 25 days of annual leave each year."),
        "badges": ("Visitor badges", "Visitors collect a badge from the front desk on arrival."),
    }
    (tmp_path / "files").mkdir()
    manifest = ""
    for name, (title, sentence) in pages.items():
        (tmp_path / "files" / f"{name}.html").write_text(page(title, sentence), encoding="utf-8")
        manifest += (
            f'[[document]]\nfile = "files/{name}.html"\nurl = "https://example.org/{name}"\n'
            f'kind = "html"\ntitle = "{title}"\nlicence = "test"\nattribution = "test"\n\n'
        )
    (tmp_path / "sources.toml").write_text(manifest, encoding="utf-8")
    (tmp_path / "questions.yaml").write_text(
        """
questions:
  - id: leave-days
    type: answerable
    question: How many days of annual leave do full time staff get each year?
    document: files/leave.html
    snippet: 25 days of annual leave each year
    answer: Full time staff get 25 days a year.
  - id: parking
    type: unanswerable
    question: Where can I park my bicycle overnight?
""",
        encoding="utf-8",
    )
    return tmp_path


@pytest.fixture
def eval_settings(settings: Settings, database_url: URL) -> Iterator[Settings]:
    """Settings whose eval database hangs off the test database, and is dropped afterwards."""
    url = database_url.render_as_string(hide_password=False)
    yield settings.model_copy(update={"database_url": url})
    server = create_engine(url, isolation_level="AUTOCOMMIT")
    name = eval_database_url(url, fake=True).database
    with server.connect() as connection:
        connection.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
    server.dispose()


def test_a_run_with_stand_ins_scores_and_writes_both_reports(
    eval_settings: Settings, small_corpus: Path, tmp_path: Path
) -> None:
    items = load_questions(small_corpus / "questions.yaml")
    pipeline, judge = make_eval(eval_settings, fake=True, corpus_directory=small_corpus)
    said: list[str] = []
    try:
        report = run_eval(
            pipeline,
            judge,
            items,
            corpus_directory=small_corpus,
            subset="full",
            fake=True,
            note="a test",
            progress=said.append,
        )
    finally:
        pipeline.engine.dispose()
    json_path, markdown_path = write_report(report, tmp_path / "reports")

    assert report.complete and report.problems == [] and len(said) == 2
    assert [r.refused for r in report.results] == [False, True]
    assert (report.scores.recall_at5.hits, report.scores.answer_accuracy.hits) == (1, 1)
    assert (report.scores.citation_match.hits, report.scores.expected_cited.hits) == (1, 1)
    assert (report.scores.refusal_precision.hits, report.scores.refusal_recall.hits) == (1, 1)
    assert report.cost_usd == 0

    written = json.loads(json_path.read_text(encoding="utf-8"))
    assert written["mode"] == "fake"
    assert written["scores"]["recallAt5"] == {"hits": 1, "of": 1}
    assert written["results"][0]["questionId"] == "leave-days"
    summary = markdown_path.read_text(encoding="utf-8")
    assert "**Stand-in run.**" in summary
    assert "| Refusal recall | 100% (1 of 1) |" in summary
    assert markdown_path.name.startswith("fake-full-")
