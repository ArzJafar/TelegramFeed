"""Settings service."""

import logging
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings, parse_origins
from app.core.runtime_settings import set_runtime_overrides
from app.models.setting import ApplicationSetting

logger = logging.getLogger("telegramfeed.settings")

# Runtime-configurable application settings. Only keys listed here are exposed
# through the settings API and applied at runtime; deployment-level/secret
# settings stay in environment variables or the dedicated Telegram setup flow.
RUNTIME_SETTINGS: dict[str, str] = {
    "trusted_embed_origins": "Comma-separated origins allowed to embed the app",
    "media_enabled": "Whether media download/serving is enabled",
    "media_max_size_mb": "Max media file size in megabytes",
    "sync_interval_seconds": "Automatic sync interval in seconds",
    "sync_history_limit": "Max messages to sync per channel per run",
}
ALLOWED_SETTING_KEYS = frozenset(RUNTIME_SETTINGS)

# Backwards-compatible alias for documentation/tests expecting DEFAULT_SETTINGS.
DEFAULT_SETTINGS = {
    key: (_default_value, description)
    for (key, description), _default_value in zip(
        RUNTIME_SETTINGS.items(),
        ("", "true", "50", "300", "200"),
        strict=True,
    )
}


def _default_settings_from_config() -> dict[str, str]:
    s = get_settings()
    return {
        "trusted_embed_origins": ",".join(s.trusted_embed_origins_list),
        "media_enabled": "true" if s.media_enabled else "false",
        "media_max_size_mb": str(s.media_max_size_mb),
        "sync_interval_seconds": str(s.sync_interval_seconds),
        "sync_history_limit": str(s.sync_history_limit),
    }


def parse_runtime_value(key: str, raw: Any) -> Any:
    """Validate and parse a string setting value into its typed runtime value."""
    if key not in RUNTIME_SETTINGS:
        raise ValueError(f"Setting '{key}' is not runtime-configurable")
    if key == "media_enabled":
        if isinstance(raw, bool):
            return raw
        value = str(raw).strip().lower()
        if value in {"true", "1", "yes", "on"}:
            return True
        if value in {"false", "0", "no", "off"}:
            return False
        raise ValueError("media_enabled must be true or false")
    if key in {"media_max_size_mb", "sync_interval_seconds", "sync_history_limit"}:
        try:
            number = int(str(raw).strip())
        except (TypeError, ValueError):
            raise ValueError(f"{key} must be an integer") from None
        if key == "media_max_size_mb" and not (1 <= number <= 10240):
            raise ValueError("media_max_size_mb must be between 1 and 10240")
        if key == "sync_interval_seconds" and not (60 <= number <= 604800):
            raise ValueError("sync_interval_seconds must be between 60 and 604800")
        if key == "sync_history_limit" and not (1 <= number <= 10000):
            raise ValueError("sync_history_limit must be between 1 and 10000")
        return number
    if key == "trusted_embed_origins":
        if isinstance(raw, (list, tuple)):
            return parse_origins(",".join(str(part) for part in raw))
        return parse_origins(str(raw or "").strip())
    raise ValueError(f"Unsupported setting '{key}'")


def normalize_runtime_value(key: str, raw: Any) -> str:
    parsed = parse_runtime_value(key, raw)
    if isinstance(parsed, bool):
        return "true" if parsed else "false"
    if isinstance(parsed, list):
        return ",".join(parsed)
    return str(parsed)


class SettingService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def list_settings(self):
        result = await self.session.execute(
            select(ApplicationSetting).order_by(ApplicationSetting.key.asc())
        )
        return result.scalars().all()

    async def get(self, key: str) -> Optional[ApplicationSetting]:
        result = await self.session.execute(
            select(ApplicationSetting).where(ApplicationSetting.key == key)
        )
        return result.scalar_one_or_none()

    async def set(
        self, key: str, value: Optional[str], description: Optional[str] = None
    ) -> ApplicationSetting:
        # None clears an override so the environment/config baseline applies.
        normalized = (
            normalize_runtime_value(key, value)
            if value is not None and key in RUNTIME_SETTINGS
            else value
        )
        setting = await self.get(key)
        if setting:
            setting.value = normalized
            if description is not None:
                setting.description = description
        else:
            if description is None and key in RUNTIME_SETTINGS:
                description = RUNTIME_SETTINGS[key]
            setting = ApplicationSetting(key=key, value=normalized, description=description)
            self.session.add(setting)
        await self.session.commit()
        await self.session.refresh(setting)
        return setting

    async def seed_defaults(self) -> None:
        """Insert config-derived defaults for runtime settings not yet present."""
        defaults = _default_settings_from_config()
        for key, description in RUNTIME_SETTINGS.items():
            existing = await self.get(key)
            if existing is None:
                self.session.add(
                    ApplicationSetting(key=key, value=defaults[key], description=description)
                )
        await self.session.commit()

    async def get_runtime_override_values(self) -> dict[str, Any]:
        """Return typed, validated DB overrides for runtime-configurable keys."""
        result = await self.session.execute(
            select(ApplicationSetting).where(ApplicationSetting.key.in_(ALLOWED_SETTING_KEYS))
        )
        overrides: dict[str, Any] = {}
        for row in result.scalars().all():
            if row.value is None:
                continue
            try:
                overrides[row.key] = parse_runtime_value(row.key, row.value)
            except ValueError as exc:
                logger.warning("Ignoring invalid runtime setting %s: %s", row.key, exc)
        return overrides

    async def refresh_runtime_settings(self) -> dict[str, Any]:
        overrides = await self.get_runtime_override_values()
        set_runtime_overrides(overrides)
        return overrides

    async def get_telegram_credentials(self) -> tuple[Optional[int], Optional[str]]:
        """Return (api_id, api_hash) stored in DB settings, or (None, None) if unset."""
        api_id_setting = await self.get("api_id")
        api_hash_setting = await self.get("api_hash")
        api_id: Optional[int] = None
        if api_id_setting and api_id_setting.value is not None:
            try:
                api_id = int(api_id_setting.value)
            except ValueError:
                api_id = None
        api_hash: Optional[str] = None
        if api_hash_setting and api_hash_setting.value is not None:
            api_hash = api_hash_setting.value
        return api_id, api_hash

    async def set_telegram_credentials(
        self, api_id: int, api_hash: str
    ) -> tuple[ApplicationSetting, ApplicationSetting]:
        """Atomically store both Telegram credentials in a single transaction."""
        api_id_setting = await self.get("api_id")
        if api_id_setting:
            api_id_setting.value = str(api_id)
        else:
            api_id_setting = ApplicationSetting(
                key="api_id", value=str(api_id), description="Telegram API ID (my.telegram.org)"
            )
            self.session.add(api_id_setting)
        api_hash_setting = await self.get("api_hash")
        if api_hash_setting:
            api_hash_setting.value = api_hash
        else:
            api_hash_setting = ApplicationSetting(
                key="api_hash",
                value=api_hash,
                description="Telegram API Hash (my.telegram.org)",
            )
            self.session.add(api_hash_setting)
        await self.session.commit()
        await self.session.refresh(api_id_setting)
        await self.session.refresh(api_hash_setting)
        return api_id_setting, api_hash_setting
