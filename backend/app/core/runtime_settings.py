"""Runtime overrides sourced from administrator-managed database settings.

Environment/config values (``Settings``) are the deployment baseline. Values
stored in ``application_settings`` override them at runtime for the whitelisted
runtime keys after validation. The override cache is refreshed by the API on
startup/update and by the worker at the start of each loop iteration.
"""

from __future__ import annotations

from typing import Any, Mapping

from app.core.config import get_settings, parse_origins

_MISSING = object()
_OVERRIDES: dict[str, Any] = {}


def clear_runtime_overrides() -> None:
    _OVERRIDES.clear()


def set_runtime_overrides(overrides: Mapping[str, Any]) -> None:
    _OVERRIDES.clear()
    _OVERRIDES.update(overrides)


def get_runtime_overrides() -> dict[str, Any]:
    return dict(_OVERRIDES)


def get_effective_setting(key: str, *, fallback: Any = _MISSING) -> Any:
    """Return the DB override for *key* if present, else the baseline value.

    ``fallback`` allows callers that already resolved a baseline Settings object
    (or a test double) to use it when no database override is active.
    """
    if key in _OVERRIDES:
        return _OVERRIDES[key]
    if fallback is not _MISSING:
        return fallback
    return getattr(get_settings(), key)


def get_effective_trusted_embed_origins() -> list[str]:
    if "trusted_embed_origins" in _OVERRIDES:
        value = _OVERRIDES["trusted_embed_origins"]
        if isinstance(value, list):
            return list(value)
        return parse_origins(str(value or ""))
    return get_settings().trusted_embed_origins_list
