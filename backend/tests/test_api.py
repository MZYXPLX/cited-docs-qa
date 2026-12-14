"""The HTTP routes, with the stand-in embedder and answerer."""

import uuid
from collections.abc import Iterator

import pytest
from conftest import FIXTURES, SERVICE, using_database
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import URL, Engine

from app import api
from app.answer import AnswerPipeline
from app.answerer import FakeAnswerer
from app.claude import ClaudeError
from app.config import Settings
from app.embeddings import EmbeddingError, FakeEmbedder
from app.ingest import Ingestor, ingest_path
from app.main import app

QUESTION = "How many unused days can I carry into the next leave year?"


@pytest.fixture
def pipeline(engine: Engine, settings: Settings) -> AnswerPipeline:
    embedder = FakeEmbedder(settings.embedding_dim)
    list(ingest_path(Ingestor(engine, embedder, settings), FIXTURES / "library"))
    return AnswerPipeline(engine, embedder, FakeAnswerer(), settings)


@pytest.fixture
def client(pipeline: AnswerPipeline, database_url: URL) -> Iterator[TestClient]:
    with using_database(database_url):
        app.dependency_overrides[api.get_pipeline] = lambda: pipeline
        try:
            with TestClient(app) as client:
                yield client
        finally:
            app.dependency_overrides.clear()


def ask(client: TestClient, question: str, **extra: str) -> dict:
    response = client.post("/ask", json={"question": question, **extra})
    assert response.status_code == 200, response.text
    return response.json()


def test_ask_returns_the_answer_shape_the_screens_expect(client: TestClient) -> None:
    answer = ask(client, QUESTION)

    assert set(answer) == {"status", "question", "sentences", "citations", "trace"}
    assert answer["status"] == "answered"
    assert answer["question"] == {"text": QUESTION}
    assert set(answer["sentences"][0]) == {"text", "markers"}
    assert set(answer["citations"][0]) == {
        "marker",
        "chunkId",
        "documentId",
        "documentTitle",
        "page",
        "heading",
        "quote",
        "startOffset",
        "endOffset",
    }
    assert set(answer["trace"]) == {"costUsd", "latencyMs"}
    assert set(answer["trace"]["latencyMs"]) == {"embed", "retrieve", "generate", "check"}


def test_ask_says_it_does_not_know(client: TestClient) -> None:
    reply = ask(client, "Which volcano erupted on Jupiter's moon?")

    assert set(reply) == {"status", "question", "reason", "closest", "trace"}
    assert reply["status"] == "unknown"
    assert "marker" not in reply["closest"][0]


def test_ask_refuses_a_blank_question_and_an_unknown_model(client: TestClient) -> None:
    assert client.post("/ask", json={"question": "   "}).status_code == 422
    assert client.post("/ask", json={}).status_code == 422

    response = client.post("/ask", json={"question": QUESTION, "model": "gpt-nothing"})

    assert response.status_code == 400
    assert "claude-haiku-5-5" in response.json()["detail"]


@pytest.mark.parametrize(
    ("error", "shown"),
    [
        (EmbeddingError("Voyage replied 401: secret detail"), "Search is unavailable"),
        (ClaudeError("Could not reach Claude."), "Could not reach Claude."),
    ],
)
def test_a_provider_failure_is_a_503_without_its_internals(
    client: TestClient,
    pipeline: AnswerPipeline,
    monkeypatch: pytest.MonkeyPatch,
    error: Exception,
    shown: str,
) -> None:
    def fail(*args: object, **kwargs: object) -> None:
        raise error

    monkeypatch.setattr(pipeline, "ask", fail)

    response = client.post("/ask", json={"question": QUESTION})

    assert response.status_code == 503
    assert response.json()["detail"].startswith(shown)
    assert "secret" not in response.text


def test_a_missing_key_is_a_503(monkeypatch: pytest.MonkeyPatch) -> None:
    def no_key() -> None:
        raise ClaudeError("ANTHROPIC_API_KEY is not set. Add it to backend/.env.")

    monkeypatch.setattr(api, "_pipeline", no_key)

    with pytest.raises(HTTPException) as raised:
        api.get_pipeline()

    assert raised.value.status_code == 503


def test_a_cited_passage_can_be_read_in_context(client: TestClient) -> None:
    citation = ask(client, QUESTION)["citations"][0]

    passage = client.get(f"/passages/{citation['chunkId']}").json()

    assert passage["documentTitle"] == "Corvale Freight staff handbook"
    assert passage["documentKind"] == "markdown"
    assert passage["source"] == "staff-handbook.md"  # never the path on this machine
    assert passage["text"][citation["startOffset"] : citation["endOffset"]] == citation["quote"]
    assert passage["before"].endswith("rota tool.")
    assert passage["after"].startswith("Expenses")


def test_an_unknown_passage_is_a_404(client: TestClient) -> None:
    assert client.get(f"/passages/{uuid.uuid4()}").status_code == 404
    assert client.get("/passages/not-an-id").status_code == 422


def test_the_text_around_a_passage_is_cut_between_words() -> None:
    content = "alpha bravo charlie delta echo foxtrot golf"
    start = content.index("delta")
    end = start + len("delta")

    assert api.surrounding(content, start, end, 10) == ("charlie", "echo")
    assert api.surrounding(content, start, end, 1000) == (
        "alpha bravo charlie",
        "echo foxtrot golf",
    )
    assert api.surrounding(content, start, end, 0) == ("", "")


def test_traces_are_listed_newest_first_and_read_one_by_one(
    client: TestClient, pipeline: AnswerPipeline
) -> None:
    ask(client, QUESTION)
    ask(client, "Which volcano erupted on Jupiter's moon?")
    pipeline.ask(QUESTION, channel="eval", reader=SERVICE)

    listed = client.get("/traces").json()

    assert [(t["outcome"], t["channel"]) for t in listed] == [
        ("unknown", "web"),
        ("answered", "web"),
    ]
    assert set(listed[0]) == {
        "traceId",
        "askedAt",
        "question",
        "channel",
        "outcome",
        "costUsd",
        "latencyMs",
    }
    # The eval's traces are the service person's, which only the administrator sees.
    assert client.get("/traces", params={"channel": "eval"}).json() == []
    admin = {"X-Demo-Person": "mei"}
    assert len(client.get("/traces", params={"channel": "eval"}, headers=admin).json()) == 1
    assert len(client.get("/traces", params={"period": "today"}).json()) == 2
    assert len(client.get("/traces", params={"limit": 1}).json()) == 1
    assert client.get("/traces", params={"period": "1y"}).status_code == 422

    detail = client.get(f"/traces/{listed[1]['traceId']}").json()

    assert [s["stage"] for s in detail["stages"]] == ["embed", "retrieve", "generate", "check"]
    embed, retrieve, generate, check = detail["stages"]
    assert embed["model"] == "fake-words-v1" and embed["tokensIn"] > 0
    assert retrieve["model"] is None and retrieve["tokensIn"] is None
    assert generate["model"] == "fake-answerer-v1" and generate["tokensOut"] > 0
    assert check["model"] is None
    assert [c["rank"] for c in detail["retrieved"]] == list(range(1, len(detail["retrieved"]) + 1))
    assert any(c["cited"] for c in detail["retrieved"])
    assert client.get(f"/traces/{uuid.uuid4()}").status_code == 404


def test_the_schema_names_the_front_ends_types() -> None:
    schema = app.openapi()

    names = set(schema["components"]["schemas"])
    assert {
        "Answer",
        "Refusal",
        "Citation",
        "Passage",
        "Sentence",
        "TraceSummary",
        "SourcePassage",
        "TraceRecord",
        "TraceDetail",
        "RetrievedChunk",
        "StageDetail",
    } <= names
    operations = {
        operation["operationId"] for path in schema["paths"].values() for operation in path.values()
    }
    assert {"ask", "getSourcePassage", "listTraces", "getTrace"} <= operations
    answered = schema["components"]["schemas"]["Answer"]
    assert set(answered["required"]) == set(answered["properties"])
