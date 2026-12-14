"""Settings read from the environment, or from a local `.env` file."""

from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_ignore_empty=True, extra="ignore")

    database_url: str
    # Not used yet: ingest and answering need them.
    anthropic_api_key: SecretStr | None = None
    voyage_api_key: SecretStr | None = None


@lru_cache
def get_settings() -> Settings:
    return Settings()
