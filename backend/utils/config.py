"""Application configuration loaded from environment / `.env`.

Uses ``pydantic-settings`` so every value can be overridden by an environment
variable of the same (case-insensitive) name. ``get_settings()`` is cached so
the file is parsed once per process.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed application settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- Market data API keys (optional; yfinance needs none) ---
    finnhub_api_key: str = ""
    alphavantage_api_key: str = ""

    # --- Storage ---
    storage_backend: str = "local"
    data_dir: str = "./data"

    # --- Caching ---
    cache_ttl_seconds: int = 300

    # --- App ---
    default_watchlist: list[str] = Field(
        default_factory=lambda: ["AAPL", "MSFT", "NVDA", "GOOGL", "AMZN", "META", "TSLA"]
    )
    log_level: str = "INFO"

    @field_validator("default_watchlist", mode="before")
    @classmethod
    def _split_watchlist(cls, value: object) -> object:
        """Allow the watchlist to be provided as a comma-separated string."""
        if isinstance(value, str):
            return [t.strip().upper() for t in value.split(",") if t.strip()]
        return value

    @property
    def has_finnhub(self) -> bool:
        return bool(self.finnhub_api_key)

    @property
    def has_alphavantage(self) -> bool:
        return bool(self.alphavantage_api_key)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide :class:`Settings` instance."""
    return Settings()
