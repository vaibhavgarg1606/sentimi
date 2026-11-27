"""Application settings, read from environment variables (and a .env file if present)."""

from functools import lru_cache
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # "../.env" lets you run from backend/ with the repo-root .env; ".env" wins if both exist.
    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"), env_file_encoding="utf-8", extra="ignore"
    )

    database_url: str = "sqlite+aiosqlite:///./sentimi.db"
    llm_provider: Literal["gemini", "fake"] = "fake"
    gemini_api_key: SecretStr | None = None
    gemini_model: str = ""
    # Comma-separated string (not list[str]) so a plain env var works without JSON syntax.
    cors_origins: str = "http://localhost:5173"
    history_limit: int = 10

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
