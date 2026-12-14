import json
import math

import httpx
import pytest
from pydantic import SecretStr

from app.config import Settings
from app.embeddings import EmbeddingError, FakeEmbedder, VoyageEmbedder, get_embedder


def dot(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


def test_fake_embedder_is_deterministic_and_matches_words() -> None:
    embedder = FakeEmbedder(64)
    texts = ["Claim your travel expenses", "travel expense claims", "Charge the scanner battery"]

    claim, related, unrelated = embedder.embed_documents(texts).vectors

    assert embedder.embed_query(texts[0]).vectors[0] == claim
    assert math.isclose(dot(claim, claim), 1.0)
    assert dot(claim, related) > dot(claim, unrelated)
    assert math.isclose(dot(*embedder.embed_documents(["", "the of"]).vectors), 1.0)


def voyage(handler, *, sleeps: list[float] | None = None, **options) -> VoyageEmbedder:
    return VoyageEmbedder(
        SecretStr("test-key"),
        model="voyage-test",
        dimension=2,
        url="https://api.voyage.test/v1/embeddings",
        batch_size=options.get("batch_size", 2),
        batch_tokens=options.get("batch_tokens", 10_000),
        client=httpx.Client(transport=httpx.MockTransport(handler)),
        sleep=(sleeps if sleeps is not None else []).append,
        attempts=3,
    )


def reply(request: httpx.Request) -> httpx.Response:
    texts = json.loads(request.content)["input"]
    # Out of order on purpose: the client must go by `index`.
    data = [{"index": i, "embedding": [float(len(t)), 0.0]} for i, t in enumerate(texts)]
    return httpx.Response(200, json={"data": data[::-1], "usage": {"total_tokens": len(texts)}})


def test_voyage_batches_documents_and_counts_tokens() -> None:
    requests: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"] == "Bearer test-key"
        requests.append(json.loads(request.content))
        return reply(request)

    result = voyage(handler).embed_documents(["a", "bb", "ccc"])

    assert [r["input"] for r in requests] == [["a", "bb"], ["ccc"]]
    assert requests[0] | {"input": None} == {
        "model": "voyage-test",
        "input": None,
        "input_type": "document",
        "output_dimension": 2,
        "truncation": False,
    }
    assert [v[0] for v in result.vectors] == [1.0, 2.0, 3.0]
    assert result.tokens == 3


def test_voyage_keeps_batches_within_the_token_budget() -> None:
    sizes: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sizes.append(len(json.loads(request.content)["input"]))
        return reply(request)

    voyage(handler, batch_size=100, batch_tokens=10).embed_documents(["x" * 20] * 5)

    assert sizes == [2, 2, 1]


def test_voyage_marks_queries_as_queries() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert json.loads(request.content)["input_type"] == "query"
        return reply(request)

    voyage(handler).embed_query("who?")


def test_voyage_waits_and_retries_when_rate_limited() -> None:
    responses = [httpx.Response(429, headers={"retry-after": "7"}), httpx.Response(503)]
    sleeps: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        return responses.pop(0) if responses else reply(request)

    assert voyage(handler, sleeps=sleeps).embed_query("hi").tokens == 1
    assert sleeps == [7.0, 4.0]


def test_voyage_gives_up_after_its_attempts() -> None:
    sleeps: list[float] = []

    with pytest.raises(EmbeddingError, match="429.*Gave up"):
        voyage(lambda _: httpx.Response(429), sleeps=sleeps).embed_query("hi")
    assert len(sleeps) == 2


def test_voyage_does_not_retry_a_refused_key() -> None:
    sleeps: list[float] = []
    refused = httpx.Response(401, json={"detail": "Provided API key is invalid."})

    with pytest.raises(EmbeddingError, match="401: Provided API key is invalid") as error:
        voyage(lambda _: refused, sleeps=sleeps).embed_query("hi")
    assert sleeps == []
    assert "test-key" not in str(error.value)


def test_voyage_without_a_key_says_what_to_do() -> None:
    settings = Settings(_env_file=None, database_url="unused", voyage_api_key=None)

    with pytest.raises(EmbeddingError, match="VOYAGE_API_KEY"):
        get_embedder(settings.model_copy(update={"embedder": "voyage"}))
