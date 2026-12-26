"""Application configuration using Pydantic Settings."""

from functools import lru_cache
from typing import Optional

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", ".env.local"),
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
    )

    # Application
    app_name: str = "TelegramFeed"
    environment: str = "development"  # development | production
    app_base_path: str = "/"
    public_base_url: str = "http://localhost:8000"
    secret_key: str = "change-me-with-at-least-64-random-characters"
    session_cookie_name: str = "telegramfeed_session"
    session_cookie_samesite: str = "Lax"  # Lax | None
    session_ttl_seconds: int = 60 * 60 * 24 * 7  # 7 days

    # Database
    database_url: str = "postgresql+asyncpg://telegramfeed:telegramfeed@localhost:5432/telegramfeed"

    # Telegram
    api_id: int = 0
    api_hash: str = ""
    session_name: str = "telegramfeed_session"
    session_path: str = "/data/session"
    sync_interval_seconds: int = 300
    sync_history_limit: int = 200

    # tgfeed (public channel RSS bridge)
    tgfeed_url: str = "http://tgfeed:8080"

    # Media
    media_enabled: bool = True
    media_root: str = "/data/media"
    media_max_size_mb: int = 50
    media_retention_days: Optional[int] = None

    # Media download concurrency (bounded; 1 = sequential, safest for self-hosted).
    media_download_concurrency: int = 1

    # Historical media recovery / backfill settings.
    media_backfill_batch_size: int = 200
    media_backfill_max_attempts: int = 5
    media_backoff_base_seconds: int = 5
    media_backoff_max_seconds: int = 3600
    media_backfill_discovery_interval_seconds: int = 600

    # Security / iframe
    trusted_embed_origins: str = ""  # comma-separated origins
    cors_origins: str = ""  # comma-separated origins

    @property
    def cors_origins_list(self) -> list[str]:
        if not self.cors_origins:
            return []
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def trusted_embed_origins_list(self) -> list[str]:
        if not self.trusted_embed_origins:
            return []
        return [o.strip() for o in self.trusted_embed_origins.split(",") if o.strip()]

    @model_validator(mode="after")
    def _validate_media_settings(self) -> "Settings":
        if self.media_max_size_mb <= 0:
            raise ValueError("MEDIA_MAX_SIZE_MB must be greater than 0")
        if self.media_download_concurrency < 1:
            raise ValueError("MEDIA_DOWNLOAD_CONCURRENCY must be at least 1")
        if self.media_backfill_batch_size < 1:
            raise ValueError("MEDIA_BACKFILL_BATCH_SIZE must be at least 1")
        if self.media_backfill_max_attempts < 1:
            raise ValueError("MEDIA_BACKFILL_MAX_ATTEMPTS must be at least 1")
        if self.media_backoff_base_seconds < 1:
            raise ValueError("MEDIA_BACKOFF_BASE_SECONDS must be at least 1")
        if self.media_backoff_max_seconds < self.media_backoff_base_seconds:
            raise ValueError("MEDIA_BACKOFF_MAX_SECONDS must be >= MEDIA_BACKOFF_BASE_SECONDS")
        if self.media_backfill_discovery_interval_seconds < 60:
            raise ValueError("MEDIA_BACKFILL_DISCOVERY_INTERVAL_SECONDS must be at least 60")
        if not self.media_root:
            raise ValueError("MEDIA_ROOT must not be empty")
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
