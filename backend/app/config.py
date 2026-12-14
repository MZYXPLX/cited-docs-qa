"""Settings read from the environment, or from a local `.env` file."""

from functools import lru_cache
from typing import Literal

from pydantic import BaseModel, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class ModelPrice(BaseModel):
    """US dollars per million tokens."""

    input: float = Field(ge=0)
    output: float = Field(default=0, ge=0)
    cache_write: float = Field(default=0, ge=0)
    cache_read: float = Field(default=0, ge=0)


# Claude prices from Anthropic's price list, cached 3 November 2026; voyage-4 from Voyage's
# pricing page, 14 December 2026. Haiku 5.5 charges more for prompts over 100,000 tokens, which
# a question and a handful of passages never reach. The fake models are free.
DEFAULT_PRICES = {
    "claude-haiku-5-5": ModelPrice(input=0.10, output=0.50, cache_write=0.125, cache_read=0.01),
    "claude-sonnet-5-5": ModelPrice(input=2.0, output=10.0, cache_write=2.5, cache_read=0.10),
    # What a declined Sonnet 5.5 request may be retried on.
    "claude-sonnet-5": ModelPrice(input=2.0, output=10.0, cache_write=2.5, cache_read=0.20),
    "voyage-4": ModelPrice(input=0.06),
    "fake-words-v1": ModelPrice(input=0),
    "fake-answerer-v1": ModelPrice(input=0),
    "fake-judge-v1": ModelPrice(input=0),
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_ignore_empty=True, extra="ignore")

    database_url: str
    anthropic_api_key: SecretStr | None = None
    voyage_api_key: SecretStr | None = None

    # Embeddings. "fake" is a deterministic stand-in that needs no key: it only matches words.
    embedder: Literal["voyage", "fake"] = "voyage"
    embedding_model: str = "voyage-4"
    # The column is created with this size by migration 0002. Changing it means migrating again.
    embedding_dim: int = Field(default=1024, gt=0, le=2000)  # HNSW indexes at most 2000
    voyage_api_url: str = "https://api.voyageai.com/v1/embeddings"
    embedding_batch_size: int = Field(default=128, gt=0, le=1000)
    embedding_batch_tokens: int = Field(default=80_000, gt=0)

    # Chunking, in estimated tokens.
    chunk_target_tokens: int = Field(default=400, gt=0)
    chunk_max_tokens: int = Field(default=500, gt=0)
    chunk_overlap_tokens: int = Field(default=50, ge=0)

    # Hybrid search.
    search_candidates: int = Field(default=20, gt=0, le=200)
    search_top_k: int = Field(default=5, gt=0, le=50)
    rrf_k: int = Field(default=60, ge=0)

    # Answering. "fake" is a stand-in that quotes the passages back and needs no key.
    answerer: Literal["claude", "fake"] = "claude"
    answer_model: str = "claude-haiku-5-5"
    # A request may ask for any of these.
    answer_models: tuple[str, ...] = ("claude-haiku-5-5", "claude-sonnet-5-5")
    answer_effort: Literal["low", "medium", "high"] = "low"
    answer_max_tokens: int = Field(default=4000, gt=0)  # thinking counts towards it
    claude_timeout_seconds: float = Field(default=60, gt=0)
    # Requests to these models ask the API to retry a declined request on another model.
    server_fallback_models: tuple[str, ...] = ("claude-sonnet-5-5",)

    # "I don't know" without asking Claude, when the closest passage's cosine similarity to the
    # question is below this. 0 to 1. The right value depends on the embedding model, so the
    # fake embedder has its own. See the README for how to pick it from an eval run.
    answer_threshold: float = Field(default=0.35, ge=0, le=1)
    fake_answer_threshold: float = Field(default=0.15, ge=0, le=1)
    refusal_passages: int = Field(default=3, ge=1, le=10)  # shown with "I don't know"
    quote_min_words: int = Field(default=2, ge=1)  # a shorter quote backs nothing
    source_context_chars: int = Field(default=600, ge=0)  # text shown around a cited passage

    # Evaluation.
    judge_model: str = "claude-sonnet-5-5"
    judge_effort: Literal["low", "medium", "high"] = "low"
    judge_max_tokens: int = Field(default=4000, gt=0)
    eval_max_cost_usd: float = Field(default=2.0, gt=0)  # a run stops when it has spent this

    model_prices: dict[str, ModelPrice] = Field(default_factory=lambda: dict(DEFAULT_PRICES))

    # Help-centre crawl. The user agent carries no personal details.
    crawler_user_agent: str = "docs-qa-crawler/0.1"
    crawler_delay_seconds: float = Field(default=1.0, ge=0)
    crawler_max_pages: int = Field(default=50, gt=0)
    crawler_max_bytes: int = Field(default=10_000_000, gt=0)

    @model_validator(mode="after")
    def check_chunk_sizes(self) -> "Settings":
        if not self.chunk_overlap_tokens < self.chunk_target_tokens <= self.chunk_max_tokens:
            raise ValueError("chunk sizes must satisfy overlap < target <= max")
        return self

    @model_validator(mode="after")
    def check_models_have_prices(self) -> "Settings":
        """A model without a price would be traced as free, so refuse it at start-up."""
        used = {*self.answer_models, self.answer_model, self.judge_model, self.embedding_model}
        if unpriced := sorted(used - self.model_prices.keys()):
            raise ValueError(f"no price in MODEL_PRICES for {', '.join(unpriced)}")
        if self.answer_model not in self.answer_models:
            raise ValueError("ANSWER_MODEL must be one of ANSWER_MODELS")
        return self

    def threshold_for(self, embedding_model: str) -> float:
        if embedding_model.startswith("fake-"):
            return self.fake_answer_threshold
        return self.answer_threshold


@lru_cache
def get_settings() -> Settings:
    return Settings()
