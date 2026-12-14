"""Demo mode (D11): what a public copy refuses, limits and shows, and what its set-up needs."""

import hashlib
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest
from conftest import FIXTURES, using_database
from fastapi.testclient import TestClient
from sqlalchemy import URL, Engine, func, select
from sqlalchemy.orm import Session

from app import api, api_library, cli, corpus, demo
from app.answer import AnswerPipeline
from app.answerer import FakeAnswerer
from app.config import Settings, get_settings
from app.embeddings import FakeEmbedder
from app.ingest import Ingestor, ingest_path
from app.main import app
from app.models import Document, SavedAnswerSettings, Trace

QUESTION = "How many unused days can I carry into the next leave year?"
ME, OTHER = uuid.uuid4(), uuid.uuid4()
PAGE = {"origin": "http://localhost:3000"}  # where the front end is served from
WRITES = [
    ("POST", "/documents", {"files": {"file": ("notes.md", b"# Notes\n\nSome new text.")}}),
    ("POST", "/source/sync", {}),
    (
        "PUT",
        "/settings",
        {"json": {"model": "claude-haiku-5-5", "confidenceThreshold": 0.9, "topK": 1}},
    ),
    ("PUT", "/access/documents/{document}", {"json": {"groupIds": []}}),
]


class Demo:
    """A client of a demo, and what stands behind it, which a test may change."""

    def __init__(self, engine: Engine, settings: Settings) -> None:
        self.engine = engine
        self.settings = settings.model_copy(update={"demo_mode": True})
        self.now = 1000.0
        self.limiter = demo.RateLimiter(clock=lambda: self.now)
        embedder = FakeEmbedder(settings.embedding_dim)
        self.ingestor = Ingestor(engine, embedder, settings)
        list(ingest_path(self.ingestor, FIXTURES / "library"))
        self.pipeline = AnswerPipeline(engine, embedder, FakeAnswerer(), settings)
        self.client: TestClient

    def configure(self, **changes: object) -> None:
        self.settings = self.settings.model_copy(update=changes)

    def ask(
        self,
        question: str = QUESTION,
        visitor: uuid.UUID | str | None = ME,
        **body: str,
    ) -> httpx.Response:
        return self.client.post(
            "/ask", json={"question": question, **body}, headers=headers(visitor)
        )

    def listed(self, visitor: uuid.UUID | None, person: str | None = None, query: str = "") -> list:
        response = self.client.get(f"/traces{query}", headers=headers(visitor, person))
        assert response.status_code == 200, response.text
        return response.json()

    def add_trace(
        self,
        *,
        visitor: uuid.UUID | None = None,
        channel: str = "web",
        cost: float = 0.0,
        age: timedelta = timedelta(0),
    ) -> uuid.UUID:
        with Session(self.engine) as session:
            trace = Trace(
                created_at=datetime.now(UTC) - age,
                question="An earlier question?",
                channel=channel,
                visitor_id=visitor,
                outcome="unknown",
                embedding_model="fake-words-v1",
                generate_cost_usd=cost,
            )
            session.add(trace)
            session.commit()
            return trace.id

    def count(self, table: type) -> int:
        with Session(self.engine) as session:
            return session.scalar(select(func.count()).select_from(table))


def headers(visitor: uuid.UUID | str | None, person: str | None = None) -> dict[str, str]:
    sent = {} if visitor is None else {"X-Visitor-Id": str(visitor)}
    if person:
        sent["X-Demo-Person"] = person
    return sent


@pytest.fixture
def shown(engine: Engine, settings: Settings, database_url: URL) -> Iterator[Demo]:
    shown = Demo(engine, settings)
    overrides = {
        get_settings: lambda: shown.settings,
        api.get_pipeline: lambda: shown.pipeline,
        api_library.get_ingestor: lambda: shown.ingestor,
        demo.get_limiter: lambda: shown.limiter,
    }
    with using_database(database_url):
        app.dependency_overrides.update(overrides)
        try:
            with TestClient(app) as client:
                shown.client = client
                yield shown
        finally:
            app.dependency_overrides.clear()


# Nothing can be changed


@pytest.mark.parametrize(("method", "path", "body"), WRITES)
def test_demo_mode_refuses_every_change(shown: Demo, method: str, path: str, body: dict) -> None:
    before = shown.client.get("/access", headers=headers(None, "mei")).json()
    path = path.format(document=before["documents"][0]["documentId"])

    # As the administrator, from the front end: neither gets it through.
    response = shown.client.request(method, path, headers={**PAGE, **headers(ME, "mei")}, **body)

    assert response.status_code == 403
    assert response.json() == {"detail": demo.READ_ONLY}
    assert response.headers["access-control-allow-origin"] == PAGE["origin"]  # the page reads it
    assert shown.client.get("/access", headers=headers(None, "mei")).json() == before
    assert shown.count(Document) == len(before["documents"])
    assert shown.count(SavedAnswerSettings) == 0


def test_about_says_what_kind_of_copy_this_is(shown: Demo) -> None:
    repository = "https://github.com/MZYXPLX/cited-docs-qa"
    assert shown.client.get("/about").json() == {
        "demoMode": True,
        "writesEnabled": False,
        "repositoryUrl": repository,
    }

    shown.configure(demo_mode=False, repository_url="https://example.test/code")

    assert shown.client.get("/about").json() == {
        "demoMode": False,
        "writesEnabled": True,
        "repositoryUrl": "https://example.test/code",
    }


def test_the_front_end_may_send_the_visitor_header(shown: Demo) -> None:
    preflight = {
        **PAGE,
        "access-control-request-method": "POST",
        "access-control-request-headers": "content-type,x-demo-person,x-visitor-id",
    }

    assert shown.client.options("/ask", headers=preflight).status_code == 200


# Limits on questions


def test_a_long_question_is_refused_and_not_counted(shown: Demo) -> None:
    shown.configure(demo_question_max_chars=20, demo_visitor_questions=1)

    response = shown.ask()

    assert response.status_code == 429
    assert "up to 20 characters" in response.json()["detail"]
    assert shown.count(Trace) == 0
    assert shown.ask("Unused leave days?").status_code == 200


def test_a_visitor_may_ask_only_so_many_at_a_time(shown: Demo) -> None:
    shown.configure(demo_visitor_questions=2)
    assert [shown.ask().status_code for _ in range(2)] == [200, 200]

    refused = shown.ask()

    assert refused.status_code == 429
    assert "Try again in about 10 minutes." in refused.json()["detail"]
    assert refused.headers["retry-after"] == "600"
    assert shown.count(Trace) == 2  # a refused question costs nothing
    assert shown.ask(visitor=OTHER).status_code == 200
    shown.now += 601
    assert shown.ask().status_code == 200


def test_new_visitor_ids_do_not_outrun_the_limit(shown: Demo) -> None:
    shown.configure(demo_total_questions=3)

    statuses = [shown.ask(visitor=uuid.uuid4()).status_code for _ in range(4)]

    assert statuses == [200, 200, 200, 429]


def test_requests_without_a_visitor_id_count_as_one_visitor(shown: Demo) -> None:
    shown.configure(demo_visitor_questions=1)

    assert shown.ask(visitor=None).status_code == 200
    assert shown.ask(visitor=None).status_code == 429
    assert shown.ask().status_code == 200


def test_no_questions_once_the_days_budget_is_spent(shown: Demo) -> None:
    shown.configure(demo_daily_spend_usd=0.5)
    shown.add_trace(cost=0.6, age=timedelta(days=1))  # yesterday's does not count
    shown.add_trace(cost=0.3)
    assert shown.ask().status_code == 200

    shown.add_trace(cost=0.2, channel="slack")
    response = shown.ask()

    assert response.status_code == 429
    assert response.json() == {"detail": demo.OVER_BUDGET}
    assert "on your own computer" in demo.OVER_BUDGET


def test_demo_mode_answers_with_one_model(shown: Demo) -> None:
    refused = shown.ask(model="claude-sonnet-5-5")

    assert refused.status_code == 403
    assert refused.json() == {"detail": demo.ONE_MODEL}
    assert shown.ask(model="claude-haiku-5-5").status_code == 200


# Traces


def test_a_visitor_sees_only_the_traces_of_their_own_questions(shown: Demo) -> None:
    assert shown.ask().status_code == 200
    assert shown.ask("Which volcano erupted on Jupiter?", visitor=OTHER).status_code == 200
    eval_trace = shown.add_trace(visitor=ME, channel="eval")

    [mine] = shown.listed(ME)
    [theirs] = shown.listed(OTHER)

    assert mine["question"] == QUESTION
    assert shown.listed(ME, "mei") == [mine]  # the administrator sees no more
    assert shown.listed(ME, "tom") == [mine]  # whoever the page asks as
    assert shown.listed(None, "mei") == []
    assert shown.listed(ME, query="?channel=eval") == []
    for trace_id, status in (
        (mine["traceId"], 200),
        (theirs["traceId"], 404),
        (eval_trace, 404),
    ):
        response = shown.client.get(f"/traces/{trace_id}", headers=headers(ME, "mei"))
        assert response.status_code == status, trace_id

    summary = shown.client.get("/traces/summary?period=30d", headers=headers(ME, "mei"))
    assert summary.json()["questions"] == 1


def test_a_visitor_id_is_recorded_in_demo_mode_alone(shown: Demo) -> None:
    assert shown.ask().status_code == 200
    shown.configure(demo_mode=False)
    assert shown.ask(visitor=OTHER).status_code == 200

    with Session(shown.engine) as session:
        recorded = session.scalars(select(Trace.visitor_id).order_by(Trace.created_at)).all()

    assert recorded == [ME, None]
    assert len(shown.listed(None)) == 2  # by person again, as before


def test_a_visitor_id_that_is_not_an_id_is_refused(shown: Demo) -> None:
    assert shown.ask(visitor="me").status_code == 422


def test_old_traces_are_deleted(shown: Demo) -> None:
    shown.add_trace(age=timedelta(days=31))
    kept = shown.add_trace(age=timedelta(days=29))

    assert demo.prune(shown.engine, 30) == 1

    with Session(shown.engine) as session:
        assert session.scalars(select(Trace.id)).all() == [kept]


@pytest.mark.parametrize(("demo_mode", "left"), [("true", 0), ("false", 1)])
def test_a_demo_deletes_old_traces_as_it_starts(
    engine: Engine,
    settings: Settings,
    database_url: URL,
    monkeypatch: pytest.MonkeyPatch,
    demo_mode: str,
    left: int,
) -> None:
    Demo(engine, settings).add_trace(age=timedelta(days=31))
    monkeypatch.setenv("DEMO_MODE", demo_mode)

    with using_database(database_url), TestClient(app), Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(Trace)) == left


# Setting one up


@pytest.mark.parametrize("scheme", ["postgresql", "postgres", "postgresql+psycopg"])
def test_a_hosts_database_address_gets_the_installed_driver(scheme: str) -> None:
    settings = Settings(_env_file=None, database_url=f"{scheme}://name:word@host:5432/postgres")

    assert settings.database_url == "postgresql+psycopg://name:word@host:5432/postgres"


def test_demo_mode_is_off_unless_set(settings: Settings) -> None:
    assert settings.demo_mode is False


def make_corpus(folder: Path) -> Path:
    """A corpus of two local files, which `fetch` finds in place and downloads nothing for."""
    entries = []
    (folder / "files").mkdir()
    for name, text in (
        ("leave", "# Leave\n\nStaff may carry five unused days into the next year."),
        ("rota", "# Rota\n\nDrivers hand in their rota requests by Friday noon."),
    ):
        data = text.encode()
        (folder / "files" / f"{name}.md").write_bytes(data)
        entries.append(
            f'[[document]]\nfile = "files/{name}.md"\nurl = "https://example.test/{name}"\n'
            f'kind = "markdown"\ntitle = "{name.title()}"\nlicence = "OGL-3.0"\n'
            f'attribution = "Credit."\nsha256 = "{hashlib.sha256(data).hexdigest()}"\n'
        )
    (folder / corpus.MANIFEST).write_text("\n".join(entries), encoding="utf-8")
    return folder


def groups_by_title(engine: Engine) -> dict[str, list[str]]:
    with Session(engine) as session:
        return {d.title: [g.id for g in d.groups] for d in session.scalars(select(Document))}


def test_seed_demo_restricts_some_documents_and_can_run_twice(
    engine: Engine,
    database_url: URL,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setitem(corpus.DEMO_GROUPS, "https://example.test/rota", ("drivers",))
    folder = make_corpus(tmp_path)
    command = ["--embedder", "fake", "seed-demo", "--dir", str(folder)]

    with using_database(database_url):
        assert cli.main(command) == 0
        first = capsys.readouterr().out
        assert cli.main(command) == 0
        second = capsys.readouterr().out

    assert "2 added, 0 updated, 0 unchanged, 0 failed" in first
    assert "0 added, 0 updated, 2 unchanged, 0 failed" in second
    assert "Not for everyone:\n  Rota: Drivers\n" in second
    assert groups_by_title(engine) == {"Leave": ["everyone"], "Rota": ["drivers"]}


def test_seed_demo_indexes_nothing_when_a_document_cannot_be_fetched(
    engine: Engine, database_url: URL, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cli, "_fetch", lambda *_: 1)

    with using_database(database_url):
        assert cli.main(["--embedder", "fake", "seed-demo", "--dir", str(tmp_path)]) == 2

    assert groups_by_title(engine) == {}


def test_the_demo_restricts_documents_that_the_corpus_has() -> None:
    listed = {source.url for source in corpus.read_manifest(corpus.DEFAULT_DIRECTORY)}

    assert corpus.DEMO_GROUPS
    assert set(corpus.DEMO_GROUPS) <= listed
