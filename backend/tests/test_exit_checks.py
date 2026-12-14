"""The M4 exit checks, through the API with the stand-in embedder and answerer.

A restricted person gets "I don't know" for a document they cannot see, and nothing of it
reaches the reply or the trace. Editing a source document changes the answer after a sync.
CI runs this file as its own step.
"""

import json
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from conftest import using_database
from fastapi.testclient import TestClient
from sqlalchemy import URL, Engine
from sqlalchemy.orm import Session

from app import api, api_library
from app.answer import AnswerPipeline
from app.answerer import FakeAnswerer
from app.config import Settings, get_settings
from app.embeddings import FakeEmbedder
from app.ingest import Ingestor, ingest_path
from app.main import app
from app.models import Trace

BICYCLES = "# Bicycles\n\nBicycles are kept in the shed beside gate two.\n"
SALARY_BANDS = (
    "# Salary bands\n\n"
    "The annual salary review for depot managers takes place every March. "
    "Each band rises by four per cent.\n"
)
SALARY_QUESTION = "When is the annual salary review for depot managers?"


@dataclass
class Web:
    client: TestClient
    ingestor: Ingestor

    def ask(self, question: str, person: str) -> dict:
        response = self.client.post(
            "/ask", json={"question": question}, headers={"X-Demo-Person": person}
        )
        assert response.status_code == 200, response.text
        return response.json()


@pytest.fixture
def web(engine: Engine, settings: Settings, database_url: URL) -> Iterator[Web]:
    embedder = FakeEmbedder(settings.embedding_dim)
    ingestor = Ingestor(engine, embedder, settings)
    pipeline = AnswerPipeline(engine, embedder, FakeAnswerer(), settings)
    with using_database(database_url):
        app.dependency_overrides.update(
            {
                get_settings: lambda: settings,
                api.get_pipeline: lambda: pipeline,
                api_library.get_ingestor: lambda: ingestor,
            }
        )
        try:
            with TestClient(app) as client:
                yield Web(client, ingestor)
        finally:
            app.dependency_overrides.clear()


def said(answer: dict) -> str:
    return " ".join(sentence["text"] for sentence in answer["sentences"])


def test_a_restricted_person_gets_i_dont_know_for_a_document_they_cannot_see(
    web: Web, engine: Engine, tmp_path: Path
) -> None:
    (tmp_path / "bicycles.md").write_text(BICYCLES, encoding="utf-8")
    (tmp_path / "salary-bands.md").write_text(SALARY_BANDS, encoding="utf-8")
    list(ingest_path(web.ingestor, tmp_path / "bicycles.md"))  # joins Everyone
    list(ingest_path(web.ingestor, tmp_path / "salary-bands.md", groups=["managers"]))

    # Elena is a depot manager, so the document answers her.
    manager = web.ask(SALARY_QUESTION, "elena")
    assert manager["status"] == "answered"
    assert "every March" in said(manager)
    [citation] = manager["citations"]
    hidden = (citation["documentId"], citation["chunkId"])

    # Sam is a driver: the same question finds nothing he may read that answers it.
    driver = web.ask(SALARY_QUESTION, "sam")
    assert driver["status"] == "unknown"
    assert {passage["documentTitle"] for passage in driver["closest"]} <= {"Bicycles"}

    [listed] = web.client.get("/traces", headers={"X-Demo-Person": "sam"}).json()
    detail = web.client.get(f"/traces/{listed['traceId']}", headers={"X-Demo-Person": "sam"})
    assert detail.status_code == 200
    with Session(engine) as session:
        stored = session.get(Trace, listed["traceId"])
        assert stored is not None and stored.person_id == "sam"
        kept = json.dumps(stored.retrieved_chunks)
    for text in (json.dumps(driver), detail.text, kept):
        for secret in ("Salary bands", "every March", "four per cent", *hidden):
            assert secret not in text


def test_editing_a_source_document_changes_the_answer_after_a_sync(
    web: Web, tmp_path: Path
) -> None:
    hours = tmp_path / "depot-hours.md"
    hours.write_text(
        "# Depot hours\n\nThe north depot gate opens at six in the morning.\n", encoding="utf-8"
    )
    question = "When does the north depot gate open?"
    assert [outcome.status for outcome in ingest_path(web.ingestor, tmp_path)] == ["added"]

    before = web.ask(question, "sam")
    assert before["status"] == "answered"
    assert "six in the morning" in said(before)
    first = web.client.get("/documents").json()[0]

    hours.write_text(
        "# Depot hours\n\nThe north depot gate opens at eight in the morning.\n", encoding="utf-8"
    )
    assert [outcome.status for outcome in ingest_path(web.ingestor, tmp_path)] == ["updated"]

    after = web.ask(question, "sam")
    assert after["status"] == "answered"
    assert "eight in the morning" in said(after) and "six" not in said(after)
    # The passage the first answer cited has gone, so its link finds nothing.
    assert web.client.get(f"/passages/{before['citations'][0]['chunkId']}").status_code == 404
    assert web.client.get(f"/passages/{after['citations'][0]['chunkId']}").status_code == 200
    now = web.client.get("/documents").json()[0]
    assert now["documentId"] == first["documentId"]
    assert now["updatedAt"] > first["updatedAt"]
