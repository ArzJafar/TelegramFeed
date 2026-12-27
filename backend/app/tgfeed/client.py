"""HTTP client for the internal tgfeed sidecar."""

from __future__ import annotations

import logging
import re
from typing import Optional
from urllib.parse import urlparse

import httpx

from app.core.config import get_settings
from app.tgfeed.parser import ParsedChannel, TgfeedError, parse_feed
from app.tgfeed.web_preview import fetch_channel_preview_videos

logger = logging.getLogger("telegramfeed.tgfeed")

USERNAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{3,31}$")
_TELEGRAM_HOSTS = {"t.me", "www.t.me", "telegram.me", "www.telegram.me"}


def normalize_username(raw: str) -> str:
    """Normalize an @username or t.me/t.me/s link to a lowercase canonical username."""
    value = (raw or "").strip()
    if not value:
        raise TgfeedError("Channel username is required")

    if "://" in value:
        parsed = urlparse(value)
        host = parsed.netloc.lower()
        if host not in _TELEGRAM_HOSTS:
            raise TgfeedError("Only Telegram channel usernames or t.me links are supported")
        path = parsed.path
    else:
        value = value.split("?", 1)[0].split("#", 1)[0]
        value = value.lstrip("/")
        lower = value.lower()
        for prefix in ("www.t.me/", "t.me/", "telegram.me/", "www.telegram.me/"):
            if lower.startswith(prefix):
                value = value[len(prefix) :]
                break
        path = value

    segments = [segment for segment in path.split("/") if segment]
    if segments and segments[0].lower() == "s":
        segments = segments[1:]
    if not segments:
        raise TgfeedError("Invalid Telegram channel username or link")

    candidate = segments[0].lstrip("@")
    if candidate.startswith("+") or candidate.lower() == "joinchat":
        raise TgfeedError("Private/invite links cannot be read through tgfeed")
    candidate = candidate.lower()
    if not USERNAME_RE.fullmatch(candidate):
        raise TgfeedError(
            "Invalid Telegram username (expected 4-32 characters: letters, digits, underscore)"
        )
    return candidate


def _error_detail(response: httpx.Response) -> str:
    try:
        payload = response.json()
        if isinstance(payload, dict):
            detail = payload.get("error")
            if isinstance(detail, dict):
                detail = detail.get("message")
            if detail:
                return str(detail)
    except Exception:
        pass
    text = (response.text or "").strip()
    return text[:300] if text else response.reason_phrase or "unknown error"


async def fetch_channel_feed(
    username: str,
    *,
    client: Optional[httpx.AsyncClient] = None,
    base_url: Optional[str] = None,
    timeout: float = 180.0,
    preview_client: Optional[httpx.AsyncClient] = None,
    preview_timeout: float = 30.0,
) -> ParsedChannel:
    """Fetch and parse a public channel RSS feed from tgfeed.

    The tgfeed container is an internal service: environment proxy settings are
    deliberately ignored (trust_env=False) so host HTTP(S)_PROXY values do not
    hijack the Compose-network request. In production (no injected ``client``)
    the public t.me preview page is also read best-effort to enrich posts with
    video metadata that tgfeed's RSS omits. Callers/tests injecting a tgfeed
    ``client`` can opt into preview enrichment with ``preview_client``.
    """
    canonical = normalize_username(username)
    settings = get_settings()
    base = (base_url or settings.tgfeed_url).rstrip("/")
    url = f"{base}/telegram/channel/{canonical}?format=rss&cache_ttl=0"

    owns_client = client is None
    if client is None:
        client = httpx.AsyncClient(
            trust_env=False,
            timeout=httpx.Timeout(timeout),
            follow_redirects=False,
        )
    try:
        try:
            response = await client.get(
                url, headers={"Accept": "application/rss+xml, application/xml, text/xml"}
            )
        except httpx.HTTPError as exc:
            raise TgfeedError(f"tgfeed is unreachable: {exc}") from exc
        finally:
            if owns_client:
                await client.aclose()

        if response.status_code != 200:
            detail = _error_detail(response)
            raise TgfeedError(f"tgfeed error (HTTP {response.status_code}): {detail}")  # noqa: TRY301

        parsed = parse_feed(response.content)
    except TgfeedError:
        raise
    except Exception as exc:
        raise TgfeedError(f"Unexpected tgfeed error: {exc}") from exc

    if owns_client or preview_client is not None:
        try:
            videos = await fetch_channel_preview_videos(
                canonical,
                client=preview_client,
                timeout=preview_timeout,
            )
        except Exception as exc:
            logger.warning("Public preview video enrichment failed for @%s: %s", canonical, exc)
        else:
            for item in parsed.items:
                item.videos = list(videos.get(item.message_id, []))

    return parsed
