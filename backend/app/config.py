"""Settings read from the environment, or from a local `.env` file."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_ignore_empty=True, extra="ignore")

    database_url: str
    # Not used yet: answering needs it (M2).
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


@lru_cache
def get_settings() -> Settings:
    return Settings()
