"""Application configuration using Pydantic Settings."""

from functools import lru_cache
from typing import Optional
from urllib.parse import urlparse

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_INSECURE_SECRET_KEYS = {
    "",
    "change-me-with-at-least-64-random-characters",
    "change_me_with_64_or_more_random_characters",
    "change_me_in_production",
    "changeme",
}
_SAMESITE_VALUES = {"lax": "Lax", "strict": "Strict", "none": "None"}


def _normalize_origin(raw: str) -> str:
    origin = raw.strip()
    if not origin:
        return ""
    if "*" in origin:
        raise ValueError("Wildcard origins are not allowed")
    parsed = urlparse(origin)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(f"Invalid origin: {origin!r}")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError(f"Invalid origin (credentials/query/fragment not allowed): {origin!r}")
    if parsed.path not in ("", "/"):
        raise ValueError(f"Invalid origin (path not allowed): {origin!r}")
    return f"{parsed.scheme.lower()}://{parsed.netloc.lower()}"


def _parse_origins(raw: str) -> list[str]:
    if not raw:
        return []
    origins: list[str] = []
    for part in raw.split(","):
        normalized = _normalize_origin(part)
        if normalized and normalized not in origins:
            origins.append(normalized)
    return origins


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
    session_cookie_samesite: str = "Lax"  # Lax | Strict | None
    session_cookie_secure: Optional[bool] = None
    session_ttl_seconds: int = 60 * 60 * 24 * 7  # 7 days

    # Auth rate limiting
    auth_rate_limit_attempts: int = 10
    auth_rate_limit_window_seconds: int = 300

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
        return _parse_origins(self.cors_origins)

    @property
    def trusted_embed_origins_list(self) -> list[str]:
        return _parse_origins(self.trusted_embed_origins)

    @property
    def cookie_secure(self) -> bool:
        if self.session_cookie_secure is not None:
            return bool(self.session_cookie_secure)
        return self.environment.lower() == "production" or (
            self.session_cookie_samesite.lower() == "none"
        )

    @model_validator(mode="after")
    def _validate_settings(self) -> "Settings":
        environment = (self.environment or "").strip().lower()
        if environment not in ("development", "production", "test"):
            raise ValueError("ENVIRONMENT must be one of: development, production, test")
        self.environment = environment

        samesite = (self.session_cookie_samesite or "").strip().lower()
        if samesite not in _SAMESITE_VALUES:
            raise ValueError("SESSION_COOKIE_SAMESITE must be one of: Lax, Strict, None")
        self.session_cookie_samesite = _SAMESITE_VALUES[samesite]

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
        if self.session_ttl_seconds < 60:
            raise ValueError("SESSION_TTL_SECONDS must be at least 60")
        if self.auth_rate_limit_attempts < 1:
            raise ValueError("AUTH_RATE_LIMIT_ATTEMPTS must be at least 1")
        if self.auth_rate_limit_window_seconds < 1:
            raise ValueError("AUTH_RATE_LIMIT_WINDOW_SECONDS must be at least 1")

        # Validate origin lists regardless of environment.
        _ = self.trusted_embed_origins_list
        _ = self.cors_origins_list

        if self.environment == "production":
            secret = (self.secret_key or "").strip()
            if secret in _INSECURE_SECRET_KEYS or len(secret) < 32:
                raise ValueError(
                    "SECRET_KEY must be set to at least 32 random characters in production"
                )
            if self.session_cookie_secure is False:
                raise ValueError("SESSION_COOKIE_SECURE cannot be disabled in production")
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
