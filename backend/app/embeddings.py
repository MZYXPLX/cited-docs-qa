"""Turning text into vectors: Voyage AI, or a stand-in that needs no key."""

import hashlib
import logging
import math
import re
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Literal, Protocol

import httpx
from pydantic import SecretStr

from app.chunking import estimate_tokens
from app.config import Settings

logger = logging.getLogger(__name__)


class EmbeddingError(Exception):
    pass


@dataclass(frozen=True)
class Embeddings:
    vectors: list[list[float]]
    tokens: int  # as billed by the provider


class Embedder(Protocol):
    model: str
    dimension: int

    def embed_documents(self, texts: Sequence[str]) -> Embeddings: ...

    def embed_query(self, text: str) -> Embeddings: ...


class VoyageEmbedder:
    """Voyage's REST API. Documents and queries are embedded differently (`input_type`)."""

    def __init__(
        self,
        api_key: SecretStr,
        *,
        model: str,
        dimension: int,
        url: str,
        batch_size: int,
        batch_tokens: int,
        client: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
        attempts: int = 6,
    ) -> None:
        self.model = model
        self.dimension = dimension
        self._api_key = api_key
        self._url = url
        self._batch_size = batch_size
        self._batch_tokens = batch_tokens
        self._client = client or httpx.Client(timeout=60)
        self._sleep = sleep
        self._attempts = attempts

    def embed_documents(self, texts: Sequence[str]) -> Embeddings:
        vectors: list[list[float]] = []
        tokens = 0
        for batch in self._batches(texts):
            result = self._request(batch, "document")
            vectors += result.vectors
            tokens += result.tokens
        return Embeddings(vectors, tokens)

    def embed_query(self, text: str) -> Embeddings:
        return self._request([text], "query")

    def _batches(self, texts: Sequence[str]) -> list[list[str]]:
        batches: list[list[str]] = []
        size = 0
        for text in texts:
            tokens = estimate_tokens(text)
            full = not batches or len(batches[-1]) >= self._batch_size
            if full or size + tokens > self._batch_tokens:
                batches.append([])
                size = 0
            batches[-1].append(text)
            size += tokens
        return batches

    def _request(self, texts: list[str], input_type: Literal["document", "query"]) -> Embeddings:
        payload = {
            "model": self.model,
            "input": texts,
            "input_type": input_type,
            "output_dimension": self.dimension,
            "truncation": False,  # fail rather than embed half a passage
        }
        headers = {"Authorization": f"Bearer {self._api_key.get_secret_value()}"}

        for attempt in range(1, self._attempts + 1):
            response = None
            try:
                response = self._client.post(self._url, json=payload, headers=headers)
            except httpx.TransportError as error:
                problem = f"could not reach Voyage ({type(error).__name__})"
            else:
                if response.is_success:
                    return self._read(response, len(texts))
                problem = f"Voyage replied {response.status_code}: {_detail(response)}"
                if response.status_code != 429 and response.status_code < 500:
                    raise EmbeddingError(problem)

            if attempt < self._attempts:
                wait = _retry_after(response) or min(2.0**attempt, 60.0)
                logger.warning("%s; trying again in %.0f s", problem, wait)
                self._sleep(wait)

        raise EmbeddingError(
            f"{problem}. Gave up after {self._attempts} attempts. "
            "If this is a rate limit, lower EMBEDDING_BATCH_TOKENS."
        )

    def _read(self, response: httpx.Response, expected: int) -> Embeddings:
        body = response.json()
        data = sorted(body["data"], key=lambda item: item["index"])
        vectors = [item["embedding"] for item in data]
        if len(vectors) != expected or any(len(v) != self.dimension for v in vectors):
            raise EmbeddingError("Voyage returned vectors of an unexpected number or size.")
        return Embeddings(vectors, body["usage"]["total_tokens"])


def _retry_after(response: httpx.Response | None) -> float | None:
    if response is None:
        return None
    try:
        return min(float(response.headers["retry-after"]), 60.0)
    except (KeyError, ValueError):
        return None


def _detail(response: httpx.Response) -> str:
    try:
        return str(response.json()["detail"])[:300]
    except (ValueError, KeyError, TypeError):
        return response.reason_phrase


_COMMON_WORDS = (
    "a an and are as at be but by can do does for from how i if in is it its many much my of on "
    "or our should that the their there they this to was we what when where which who why will "
    "with you your"
)
_STOP_WORDS = frozenset(_COMMON_WORDS.split())


class FakeEmbedder:
    """Deterministic vectors from the words alone, for tests and for trying things without a key.

    Texts that share words come out close. It knows nothing about meaning.
    """

    model = "fake-words-v1"

    def __init__(self, dimension: int) -> None:
        self.dimension = dimension

    def embed_documents(self, texts: Sequence[str]) -> Embeddings:
        return Embeddings([self._vector(t) for t in texts], sum(map(estimate_tokens, texts)))

    def embed_query(self, text: str) -> Embeddings:
        return self.embed_documents([text])

    def _vector(self, text: str) -> list[float]:
        vector = [0.0] * self.dimension
        for word in re.findall(r"[a-z0-9]+", text.lower()):
            if word in _STOP_WORDS:
                continue
            if len(word) > 3:
                word = word.removesuffix("s")
            digest = hashlib.sha256(word.encode()).digest()
            sign = 1.0 if digest[4] % 2 else -1.0
            vector[int.from_bytes(digest[:4]) % self.dimension] += sign
        length = math.sqrt(sum(value * value for value in vector))
        if length == 0:  # cosine distance is undefined for a zero vector
            vector[0] = length = 1.0
        return [value / length for value in vector]


def get_embedder(settings: Settings) -> Embedder:
    if settings.embedder == "fake":
        return FakeEmbedder(settings.embedding_dim)
    if settings.voyage_api_key is None:
        raise EmbeddingError(
            "VOYAGE_API_KEY is not set. Add it to backend/.env, "
            "or use --embedder fake to try the pipeline without a key."
        )
    return VoyageEmbedder(
        settings.voyage_api_key,
        model=settings.embedding_model,
        dimension=settings.embedding_dim,
        url=settings.voyage_api_url,
        batch_size=settings.embedding_batch_size,
        batch_tokens=settings.embedding_batch_tokens,
    )
