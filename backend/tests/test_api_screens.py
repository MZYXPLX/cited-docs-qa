"""The routes behind the screens, with the stand-in embedder and answerer."""

import uuid
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest
from conftest import FIXTURES, make_pdf, using_database
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import URL, Engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app import answer_settings, api, api_library, corpus, evaluation
from app.answer import AnswerPipeline
from app.answerer import FakeAnswerer
from app.config import Settings, get_settings
from app.crawl import PoliteClient
from app.db import get_session
from app.embeddings import EmbeddingError, FakeEmbedder
from app.ingest import Ingestor, ingest_path
from app.loaders import load_bytes
from app.main import app
from app.models import Trace
from app.schemas import StageLatency, TraceSummary
from app.sync import Syncer, SyncJob

QUESTION = "How many unused days can I carry into the next leave year?"
NOTES = b"# Gate codes\n\nThe gate code for the north depot changes every month."
SITEMAP = "https://help.example.test/sitemap.xml"
# Without a header, the screens ask as the default demo person, who is not the administrator.
ADMIN = {"X-Demo-Person": "mei"}


class Screens:
    """A client, and what stands behind it, which a test may change."""

    def __init__(self, engine: Engine, settings: Settings) -> None:
        self.engine = engine
        self.settings = settings
        self.embedder = FakeEmbedder(settings.embedding_dim)
        self.ingestor = Ingestor(
            engine, self.embedder, settings, describe=api_library._describe_failure
        )
        self.pipeline = AnswerPipeline(engine, self.embedder, FakeAnswerer(), settings)
        self.syncer = Syncer()
        self.pages: dict[str, str] = {}
        self.client: TestClient

    def configure(self, **changes: object) -> None:
        self.settings = self.settings.model_copy(update=changes)

    def library(self) -> None:
        list(ingest_path(self.ingestor, FIXTURES / "library"))

    def crawler(self) -> PoliteClient:
        def serve(request: httpx.Request) -> httpx.Response:
            body = self.pages.get(str(request.url))
            if body is None:
                return httpx.Response(404)
            kind = "application/xml" if request.url.path.endswith(".xml") else "text/html"
            return httpx.Response(200, text=body, headers={"content-type": kind})

        client = httpx.Client(transport=httpx.MockTransport(serve))
        return PoliteClient(self.settings, client=client, sleep=lambda _: None)

    def upload(self, name: str, data: bytes) -> httpx.Response:
        return self.client.post("/documents", files={"file": (name, data)})

    def documents(self) -> dict[str, dict]:
        listed = self.client.get("/documents")
        assert listed.status_code == 200, listed.text
        return {document["source"]: document for document in listed.json()}

    def ask(self, question: str) -> dict:
        response = self.client.post("/ask", json={"question": question})
        assert response.status_code == 200, response.text
        return response.json()


@pytest.fixture
def screens(engine: Engine, settings: Settings, database_url: URL) -> Iterator[Screens]:
    screens = Screens(engine, settings)
    overrides: dict[Callable, Callable] = {
        get_settings: lambda: screens.settings,
        api.get_pipeline: lambda: screens.pipeline,
        api_library.get_ingestor: lambda: screens.ingestor,
        api_library.get_syncer: lambda: screens.syncer,
        api_library.get_crawler: screens.crawler,
    }
    with using_database(database_url):
        app.dependency_overrides.update(overrides)
        try:
            with TestClient(app) as client:
                screens.client = client
                yield screens
        finally:
            app.dependency_overrides.clear()


# The Ask screen


def test_the_ask_screen_is_told_what_it_can_quote(screens: Screens) -> None:
    screens.configure(organisation="Example Ltd", example_questions=("Where is the depot?",))
    screens.library()

    overview = screens.client.get("/overview/ask").json()

    assert overview["organisation"] == "Example Ltd"
    assert overview["exampleQuestions"] == [{"id": "example-1", "text": "Where is the depot?"}]
    assert set(overview["documents"][0]) == {"documentId", "title", "kind", "source"}
    assert "staff-handbook.md" in {d["source"] for d in overview["documents"]}


def test_example_questions_come_from_the_eval_set_when_their_documents_are_there(
    screens: Screens,
) -> None:
    assert screens.client.get("/overview/ask").json()["exampleQuestions"] == []

    items = evaluation.load_questions(subset="smoke")
    first = next(item for item in items if item.type == "answerable")
    other = next(item for item in items if item.type == "unanswerable")
    urls = {e.file: e.url for e in corpus.read_manifest(corpus.DEFAULT_DIRECTORY)}
    loaded = load_bytes(NOTES, name="notes.md", source=urls[first.document])
    screens.ingestor.ingest(loaded)

    examples = screens.client.get("/overview/ask").json()["exampleQuestions"]

    assert [example["id"] for example in examples] == [first.id, other.id]


# The Documents screen


def test_the_library_lists_each_document_with_how_it_got_on(screens: Screens) -> None:
    screens.library()
    screens.ingestor.record_failure(
        source="/srv/files/broken.pdf", title="Broken", kind="pdf", reason="It is damaged."
    )

    documents = screens.documents()

    handbook = documents["staff-handbook.md"]
    assert set(handbook) == {
        "documentId",
        "title",
        "kind",
        "source",
        "extent",
        "chunkCount",
        "sizeBytes",
        "addedAt",
        "lastSyncedAt",
        "updatedAt",
        "status",
    }
    assert handbook["status"] == {"state": "ready"}
    assert handbook["updatedAt"] == handbook["lastSyncedAt"]  # read once, so changed then
    assert handbook["extent"]["unit"] == "section"
    assert handbook["chunkCount"] > 0 and handbook["sizeBytes"] > 0
    broken = documents["broken.pdf"]  # only the file's name, not its folder
    assert broken["status"] == {"state": "failed", "reason": "It is damaged."}
    assert (broken["extent"], broken["chunkCount"], broken["lastSyncedAt"]) == (None, None, None)


def test_the_first_passages_of_a_document_are_in_reading_order(screens: Screens) -> None:
    screens.library()
    document = screens.documents()["staff-handbook.md"]

    chunks = screens.client.get(f"/documents/{document['documentId']}/chunks").json()

    assert 0 < len(chunks) <= 3
    assert set(chunks[0]) == {"chunkId", "page", "heading", "text"}
    one = screens.client.get(f"/documents/{document['documentId']}/chunks?limit=1").json()
    assert one == chunks[:1]
    assert screens.client.get(f"/documents/{uuid.uuid4()}/chunks").status_code == 404


@pytest.mark.parametrize(
    ("name", "data", "kind", "unit"),
    [
        ("gate-codes.md", NOTES, "markdown", "section"),
        ("gates.html", b"<main><h1>Gates</h1><p>Lock every gate.</p></main>", "html", "section"),
        ("gates.pdf", make_pdf([["Lock every gate."], ["Sign the log."]]), "pdf", "page"),
    ],
)
def test_an_uploaded_file_is_indexed_and_can_be_quoted(
    screens: Screens, name: str, data: bytes, kind: str, unit: str
) -> None:
    response = screens.upload(name, data)

    assert response.status_code == 202, response.text
    assert response.json()["status"] == "processing"
    document = screens.documents()[name]
    assert document["documentId"] == response.json()["documentId"]
    assert (document["kind"], document["status"]) == (kind, {"state": "ready"})
    assert document["extent"]["unit"] == unit and document["chunkCount"] > 0


def test_the_same_file_again_is_already_there_and_a_changed_one_replaces_it(
    screens: Screens,
) -> None:
    first = screens.upload("gate-codes.md", NOTES).json()

    again = screens.upload("gate-codes.md", NOTES).json()
    changed = screens.upload("gate-codes.md", NOTES + b" Ask the shift lead.").json()

    assert again == {"documentId": first["documentId"], "status": "ready"}
    assert changed == {"documentId": first["documentId"], "status": "processing"}
    assert len(screens.documents()) == 1


@pytest.mark.parametrize(
    ("name", "data", "code", "reason"),
    [
        ("notes.docx", b"text", 400, "Only PDF, Markdown and HTML files can be added."),
        ("notes.md", b"", 400, "The file is empty."),
        ("notes.md", b"x" * 1001, 413, "The file is larger than 0.001 MB."),
        ("scan.pdf", make_pdf([[]]), 422, "No text found in this PDF"),
        ("broken.pdf", b"not a pdf at all", 422, "The PDF could not be read"),
    ],
)
def test_a_file_that_cannot_be_added_says_why(
    screens: Screens, name: str, data: bytes, code: int, reason: str
) -> None:
    screens.configure(upload_max_bytes=1000 if code == 413 else 1_000_000)

    response = screens.upload(name, data)

    assert response.status_code == code, response.text
    assert response.json()["detail"].startswith(reason)
    assert screens.documents() == {}


def test_a_folder_in_an_uploaded_name_is_dropped(screens: Screens) -> None:
    assert screens.upload("..\\..\\notes/gate-codes.md", NOTES).status_code == 202

    assert list(screens.documents()) == ["gate-codes.md"]


def test_a_failure_while_indexing_is_listed_without_the_providers_words(
    screens: Screens, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(texts: list[str]) -> None:
        raise EmbeddingError("Voyage replied 401: secret detail")

    monkeypatch.setattr(screens.embedder, "embed_documents", fail)

    screens.upload("gate-codes.md", NOTES)

    status = screens.documents()["gate-codes.md"]["status"]
    assert status["state"] == "failed"
    assert status["reason"].startswith("Search indexing is unavailable")
    assert "secret" not in status["reason"]


def test_an_upload_without_a_key_is_a_503(
    screens: Screens, monkeypatch: pytest.MonkeyPatch
) -> None:
    def no_key() -> None:
        raise EmbeddingError("VOYAGE_API_KEY is not set.")

    del app.dependency_overrides[api_library.get_ingestor]
    monkeypatch.setattr(api_library, "_ingestor", no_key)

    response = screens.upload("gate-codes.md", NOTES)

    assert response.status_code == 503
    assert response.json() == {"detail": "VOYAGE_API_KEY is not set."}


# The help centre


def help_centre(*paths: str) -> dict[str, str]:
    locations = "".join(f"<url><loc>https://help.example.test/{p}</loc></url>" for p in paths)
    pages = {
        f"https://help.example.test/{p}": f"<main><h1>{p}</h1><p>All about {p}.</p></main>"
        for p in paths
    }
    return pages | {SITEMAP: f"<urlset>{locations}</urlset>"}


def test_with_no_help_centre_set_up_there_is_nothing_to_sync(screens: Screens) -> None:
    source = screens.client.get("/source").json()

    assert source == {
        "sitemapUrl": None,
        "pagesFound": 0,
        "lastSyncedAt": None,
        "syncEveryMinutes": None,
    }
    assert screens.client.post("/source/sync").status_code == 400


def test_a_sync_reads_the_help_centre_and_counts_what_is_new(screens: Screens) -> None:
    screens.configure(help_centre_sitemap_url=SITEMAP)
    screens.pages = help_centre("leave", "parking")
    before = screens.client.get("/source").json()
    assert (before["pagesFound"], before["lastSyncedAt"]) == (0, None)

    started = screens.client.post("/source/sync")
    done = screens.client.get("/source/sync").json()

    assert started.status_code == 202, started.text
    assert (done["state"], done["newPages"], done["failedPages"]) == ("done", 2, 0)
    assert done["source"]["pagesFound"] == 2 and done["source"]["lastSyncedAt"]
    kinds = {d["kind"] for d in screens.documents().values()}
    assert kinds == {"help-page"}

    screens.client.post("/source/sync")
    assert screens.client.get("/source/sync").json()["newPages"] == 0


def test_a_sitemap_that_cannot_be_read_fails_the_sync(screens: Screens) -> None:
    screens.configure(help_centre_sitemap_url=SITEMAP)

    screens.client.post("/source/sync")
    status = screens.client.get("/source/sync").json()

    assert status["state"] == "failed"
    assert "404" in status["reason"]


def test_only_one_sync_runs_at_a_time(screens: Screens) -> None:
    screens.configure(help_centre_sitemap_url=SITEMAP)
    screens.pages = help_centre("leave")
    screens.syncer.job = SyncJob("running")

    status = screens.client.post("/source/sync").json()

    assert status["state"] == "running"
    assert screens.documents() == {}


# The Traces screen


def add_trace(
    engine: Engine,
    at: datetime,
    ms: int,
    cost: float,
    *,
    channel: str = "web",
    outcome: str = "answered",
    person: str | None = "sam",  # whom the screens ask as by default
) -> None:
    with Session(engine) as session:
        session.add(
            Trace(
                created_at=at,
                question="?",
                channel=channel,
                person_id=person,
                outcome=outcome,
                embedding_model="fake-words-v1",
                generate_ms=ms,
                generate_cost_usd=cost,
                retrieved_chunks=[],
            )
        )
        session.commit()


def test_the_summary_counts_every_channel_but_eval(screens: Screens) -> None:
    now = datetime.now(UTC)
    add_trace(screens.engine, now, 100, 0.001)
    add_trace(screens.engine, now, 300, 0.002, channel="cli")
    add_trace(screens.engine, now, 9000, 0.003, outcome="error")  # no reply to time
    add_trace(screens.engine, now, 5000, 1.0, channel="eval")
    add_trace(screens.engine, now - timedelta(days=10), 700, 0.004)

    week = screens.client.get("/traces/summary?period=7d").json()

    assert week["questions"] == 3
    assert (week["p50Ms"], week["p95Ms"]) == (100, 300)
    assert week["totalCostUsd"] == pytest.approx(0.006)
    assert week["averageCostUsd"] == pytest.approx(0.002)
    assert week["bucket"] == "day" and len(week["latency"]) == 7
    assert week["latency"][-1]["questions"] == 3
    assert week["latency"][0] == {
        "start": week["latency"][0]["start"],
        "questions": 0,
        "p50Ms": None,
        "p95Ms": None,
    }
    assert screens.client.get("/traces/summary?period=30d").json()["questions"] == 4
    assert len(screens.client.get("/traces?period=30d").json()) == 4


def test_today_is_counted_by_the_hour_in_the_readers_time_zone(screens: Screens) -> None:
    empty = screens.client.get("/traces/summary?period=today&tz=Asia/Kolkata").json()
    assert empty["questions"] == 0 and empty["averageCostUsd"] is None
    assert empty["bucket"] == "hour" and len(empty["latency"]) == 1
    # India is five and a half hours ahead, so its hours start at half past in UTC.
    assert empty["latency"][0]["start"][14:16] == "30"

    add_trace(screens.engine, datetime.now(UTC), 100, 0.0)
    today = screens.client.get("/traces/summary?period=today&tz=Asia/Kolkata").json()

    assert today["questions"] == 1 and today["latency"][-1]["questions"] == 1
    assert screens.client.get("/traces/summary?period=today&tz=Mars/Base").status_code == 400
    assert screens.client.get("/traces/summary?period=today&tz=../etc").status_code == 400
    assert screens.client.get("/traces/summary").status_code == 422


def test_a_question_that_failed_is_listed_as_an_error(screens: Screens) -> None:
    add_trace(screens.engine, datetime.now(UTC), 0, 0.0, channel="cli", outcome="error")

    [trace] = screens.client.get("/traces").json()

    assert (trace["channel"], trace["outcome"]) == ("cli", "error")


# The Evaluation screen


def report(run_id: str, started: datetime, mode: str = "real") -> evaluation.Report:
    trace = TraceSummary(
        cost_usd=0.001, latency_ms=StageLatency(embed=1, retrieve=2, generate=3, check=4)
    )
    result = evaluation.Result(
        question_id="q1",
        question="Who holds the keys?",
        type="answerable",
        expected_document="Handbook",
        rank=1,
        refused=False,
        verdict="correct",
        quotes_verified=True,
        expected_cited=True,
        best_similarity=0.5,
        trace=trace,
        expected_answer="The shift lead.",
        actual_answer="The shift lead holds them.",
        quotes=[
            evaluation.Quote(chunk_id=None, document_title=None, quote="shift lead", verified=True)
        ],
        retrieved=[
            evaluation.Retrieved(
                rank=1,
                chunk_id=str(uuid.uuid4()),
                document_title="Handbook",
                page=2,
                heading=None,
                cited=True,
                text="The shift lead holds the keys.",
                expected=True,
            )
        ],
        judge_reason="Matches.",
        judge_cost_usd=0.0,
    )
    return evaluation.Report(
        run_id=run_id,
        started_at=started,
        commit="abc1234",
        model="claude-haiku-5-5",
        change="first run",
        question_count=1,
        cost_usd=0.001,
        scores=evaluation.score([result]),
        mode=mode,
        subset="full",
        complete=True,
        judge_model="claude-sonnet-5-5",
        embedding_model="voyage-4",
        threshold=0.35,
        top_k=5,
        latency=evaluation.latency([result]),
        threshold_sweep=[],
        problems=[],
        results=[result],
    )


def test_eval_runs_are_read_from_the_stored_reports(screens: Screens, tmp_path: Path) -> None:
    screens.configure(eval_reports_dir=tmp_path)
    now = datetime.now(UTC)
    for item in (report("old", now - timedelta(days=1)), report("new", now, mode="fake")):
        path = tmp_path / f"{item.run_id}.json"
        path.write_text(item.model_dump_json(by_alias=True), encoding="utf-8")
    (tmp_path / "torn.json").write_text("{", encoding="utf-8")

    runs = screens.client.get("/eval/runs").json()

    assert [(run["runId"], run["mode"]) for run in runs] == [("new", "fake"), ("old", "real")]
    assert runs[0]["scores"]["recallAt5"] == {"hits": 1, "of": 1}
    assert "results" not in runs[0]

    detail = screens.client.get("/eval/runs/old").json()
    assert detail["results"][0]["questionId"] == "q1"
    assert "retrieved" not in detail["results"][0]

    question = screens.client.get("/eval/runs/old/questions/q1").json()
    assert question["expectedAnswer"] == "The shift lead."
    assert question["retrieved"][0]["expected"] is True
    assert question["quotes"][0]["verified"] is True

    assert screens.client.get("/eval/runs/none").status_code == 404
    assert screens.client.get("/eval/runs/old/questions/none").status_code == 404


def test_no_reports_folder_means_no_runs(screens: Screens, tmp_path: Path) -> None:
    screens.configure(eval_reports_dir=tmp_path / "missing")

    assert screens.client.get("/eval/runs").json() == []


# The Settings screen


def test_saved_answer_settings_apply_to_the_next_question(screens: Screens) -> None:
    screens.library()
    overview = screens.client.get("/settings").json()
    assert overview["settings"] == {
        "model": "claude-haiku-5-5",
        "confidenceThreshold": screens.settings.fake_answer_threshold,
        "topK": 5,
    }
    assert [m["modelId"] for m in overview["models"]] == list(screens.settings.answer_models)
    assert overview["models"][0]["note"].startswith("The default.")
    assert screens.ask(QUESTION)["status"] == "answered"

    wanted = {"model": "claude-sonnet-5-5", "confidenceThreshold": 1.0, "topK": 3}
    refused = screens.client.put("/settings", json=wanted)
    saved = screens.client.put("/settings", json=wanted, headers=ADMIN)

    assert refused.status_code == 403
    assert refused.json()["detail"].startswith("Only an administrator can change this.")
    assert saved.status_code == 200, saved.text
    assert saved.json() == wanted
    assert screens.client.get("/settings").json()["settings"] == wanted
    assert screens.ask(QUESTION)["status"] == "unknown"  # nothing is that close
    newest = screens.client.get("/traces").json()[0]
    assert len(screens.client.get(f"/traces/{newest['traceId']}").json()["retrieved"]) == 3


@pytest.mark.parametrize(
    ("change", "code"),
    [({"model": "gpt-nothing"}, 400), ({"confidenceThreshold": 1.5}, 422), ({"topK": 0}, 422)],
)
def test_answer_settings_out_of_range_are_refused(
    screens: Screens, change: dict, code: int
) -> None:
    wanted = {"model": "claude-haiku-5-5", "confidenceThreshold": 0.5, "topK": 5} | change

    assert screens.client.put("/settings", json=wanted, headers=ADMIN).status_code == code
    assert screens.client.get("/settings").json()["settings"]["topK"] == 5


def test_a_threshold_saved_for_another_embedding_model_is_not_used(screens: Screens) -> None:
    wanted = {"model": "claude-haiku-5-5", "confidenceThreshold": 0.9, "topK": 8}
    screens.client.put("/settings", json=wanted, headers=ADMIN)

    with Session(screens.engine) as session:
        tuning = answer_settings.current(session, screens.settings, "voyage-4")

    assert (tuning.threshold, tuning.top_k) == (screens.settings.answer_threshold, 8)


def test_connections_say_which_keys_are_set_and_nothing_about_them(screens: Screens) -> None:
    screens.configure(
        anthropic_api_key=None,
        voyage_api_key=SecretStr("pa-do-not-show"),
        slack_bot_token=None,
        slack_app_token=None,
    )

    response = screens.client.get("/connections")

    assert response.json()["slack"] == {"connected": False}
    assert {k["variable"]: k["isSet"] for k in response.json()["keys"]} == {
        "ANTHROPIC_API_KEY": False,
        "VOYAGE_API_KEY": True,
        "SLACK_BOT_TOKEN": False,
        "SLACK_APP_TOKEN": False,
    }
    assert "do-not-show" not in response.text


@pytest.mark.parametrize(
    ("bot", "app", "connected"),
    [("xoxb-x", "xapp-x", True), ("xoxb-x", None, False), (None, "xapp-x", False)],
)
def test_slack_is_connected_once_both_tokens_are_set(
    screens: Screens, bot: str | None, app: str | None, connected: bool
) -> None:
    screens.configure(
        slack_bot_token=bot and SecretStr(bot), slack_app_token=app and SecretStr(app)
    )

    assert screens.client.get("/connections").json()["slack"] == {"connected": connected}


# The whole application


def test_only_the_front_ends_origin_may_read_or_change(screens: Screens) -> None:
    ours, theirs = "http://localhost:3000", "https://elsewhere.example"
    wanted = {"model": "claude-haiku-5-5", "confidenceThreshold": 0.5, "topK": 5}

    read = screens.client.get("/settings", headers={"origin": ours})
    preflight = screens.client.options(
        "/settings",
        headers={"origin": theirs, "access-control-request-method": "PUT"},
    )
    upload = screens.client.post(
        "/documents", files={"file": ("a.md", NOTES)}, headers={"origin": theirs}
    )

    assert read.headers["access-control-allow-origin"] == ours
    assert "access-control-allow-origin" not in preflight.headers
    assert upload.status_code == 403
    assert screens.documents() == {}
    saved = screens.client.put("/settings", json=wanted, headers={"origin": ours} | ADMIN)
    assert saved.status_code == 200
    own = screens.client.put(
        "/settings", json=wanted, headers={"origin": "http://testserver"} | ADMIN
    )
    assert own.status_code == 200  # the API's own documentation page


def test_an_unreachable_database_is_a_503_that_says_so(screens: Screens) -> None:
    def unreachable() -> None:
        raise OperationalError("SELECT 1", {}, ConnectionError("refused"))

    app.dependency_overrides[get_session] = unreachable

    response = screens.client.get("/documents", headers={"origin": "http://localhost:3000"})

    assert response.status_code == 503
    assert response.json() == {"detail": "The database is not reachable."}
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"


def test_the_schema_has_an_operation_for_each_thing_the_screens_do() -> None:
    operations = {
        operation["operationId"]
        for path in app.openapi()["paths"].values()
        for operation in path.values()
    }

    assert {
        "getAskOverview",
        "ask",
        "getSourcePassage",
        "listDocuments",
        "getFirstChunks",
        "uploadDocuments",
        "getSource",
        "syncSource",
        "getSyncStatus",
        "listEvalRuns",
        "getEvalRun",
        "getEvalQuestion",
        "getTraceSummary",
        "listTraces",
        "getTrace",
        "getAnswerSettings",
        "saveAnswerSettings",
        "getAccess",
        "getSearchableDocuments",
        "getConnections",
    } <= operations
