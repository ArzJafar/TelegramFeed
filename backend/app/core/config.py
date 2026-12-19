"""Application configuration using Pydantic Settings."""

from functools import lru_cache
from typing import Optional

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

    # Media
    media_enabled: bool = True
    media_root: str = "/data/media"
    media_max_size_mb: int = 50
    media_retention_days: Optional[int] = None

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


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
