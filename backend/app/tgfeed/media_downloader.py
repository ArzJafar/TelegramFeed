"""Secure downloader for public-channel photos/videos served by Telegram CDN.

Security properties:
- only HTTPS URLs on known Telegram CDN host suffixes are fetched;
- redirects are followed manually and every hop must satisfy the same policy;
- requests honour HTTPS_PROXY/HTTP_PROXY from the environment (the worker is
  configured with the Compose proxy variables), unlike the internal tgfeed call;
- the configured ``MEDIA_MAX_SIZE_MB`` limit is enforced before and while
  streaming, not just after the file is written;
- the response is sniffed to verify it is a real raster image or supported
  video container (SVG/HTML/arbitrary payloads are rejected);
- files are written to a temporary name inside the channel media directory and
  atomically renamed on success.
"""

from __future__ import annotations

import contextlib
import hashlib
import ipaddress
import logging
import os
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
from urllib.parse import urljoin, urlparse

import httpx

from app.core.runtime_settings import get_effective_setting

logger = logging.getLogger("telegramfeed.tgfeed.media")

# Telegram photo CDN hosts. Hosts are matched as exact domain or subdomain.
ALLOWED_CDN_DOMAINS = (
    "telesco.pe",
    "telegram-cdn.org",
    "cdn-telegram.org",
)
MAX_REDIRECTS = 3
STREAM_CHUNK_SIZE = 64 * 1024
REQUEST_TIMEOUT_SECONDS = 60.0


class MediaDownloadError(Exception):
    """Raised when web media cannot be safely downloaded or verified."""


@dataclass
class DownloadedPhoto:
    storage_path: str
    mime_type: str
    size_bytes: int
    sha256: str


def validate_media_url(url: str) -> str:
    """Validate that *url* is an HTTPS URL on an allowed Telegram CDN host."""
    raw = (url or "").strip()
    if not raw:
        raise MediaDownloadError("empty media URL")
    try:
        parsed = urlparse(raw)
    except ValueError as exc:
        raise MediaDownloadError(f"invalid media URL: {exc}") from exc
    if parsed.scheme.lower() != "https":
        raise MediaDownloadError("only https media URLs are allowed")
    if parsed.username or parsed.password:
        raise MediaDownloadError("media URL must not contain credentials")
    host = (parsed.hostname or "").lower().rstrip(".")
    if not host:
        raise MediaDownloadError("media URL has no host")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise MediaDownloadError("IP literal media hosts are not allowed")
    if parsed.port not in (None, 443):
        raise MediaDownloadError("non-standard media URL port is not allowed")
    if not any(host == domain or host.endswith(f".{domain}") for domain in ALLOWED_CDN_DOMAINS):
        raise MediaDownloadError(f"media host is not an allowed Telegram CDN: {host}")
    return raw


def detect_image_type(buffer: bytes) -> Optional[tuple[str, str]]:
    """Return (mime_type, extension) when *buffer* starts a known raster image."""
    if not buffer:
        return None
    if buffer.startswith(b"\xff\xd8\xff"):
        return "image/jpeg", "jpg"
    if buffer.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png", "png"
    if buffer.startswith(b"GIF87a") or buffer.startswith(b"GIF89a"):
        return "image/gif", "gif"
    if len(buffer) >= 12 and buffer[:4] == b"RIFF" and buffer[8:12] == b"WEBP":
        return "image/webp", "webp"
    if len(buffer) >= 12 and buffer[4:8] == b"ftyp" and buffer[8:12] in (b"avif", b"avis"):
        return "image/avif", "avif"
    return None


def detect_video_type(buffer: bytes) -> Optional[tuple[str, str]]:
    """Return (mime_type, extension) when *buffer* starts a supported video."""
    if not buffer:
        return None
    if len(buffer) >= 12 and buffer[4:8] == b"ftyp":
        brand = buffer[8:12]
        if brand == b"qt  ":
            return "video/quicktime", "mov"
        if brand in (b"avc1", b"dash", b"f4v ", b"msdh", b"msix", b"M4V ") or brand.startswith(
            (b"mp4", b"iso", b"3g")
        ):
            return "video/mp4", "mp4"
    if buffer.startswith(b"\x1a\x45\xdf\xa3"):
        header = buffer[:64].lower()
        if b"webm" in header:
            return "video/webm", "webm"
        if b"matroska" in header:
            return "video/x-matroska", "mkv"
    return None


def _max_bytes() -> int:
    return int(get_effective_setting("media_max_size_mb")) * 1024 * 1024


def _detect_type(media_kind: str, buffer: bytes) -> Optional[tuple[str, str]]:
    if media_kind == "image":
        return detect_image_type(buffer)
    if media_kind == "video":
        return detect_video_type(buffer)
    return None


async def _download_web_media(
    url: str,
    *,
    media_root: str | Path,
    channel_id: int,
    message_id: int,
    position: int,
    media_kind: str,
    accept: str,
    max_size_bytes: Optional[int] = None,
    client: Optional[httpx.AsyncClient] = None,
) -> DownloadedPhoto:
    current_url = validate_media_url(url)
    limit = max_size_bytes if max_size_bytes is not None else _max_bytes()
    if limit <= 0:
        raise MediaDownloadError("invalid media size limit")

    root = Path(media_root)
    media_dir = root / str(channel_id)
    media_dir.mkdir(parents=True, exist_ok=True)

    owns_client = client is None
    if client is None:
        # trust_env=True (default): honour HTTPS_PROXY/HTTP_PROXY for CDN access.
        client = httpx.AsyncClient(
            follow_redirects=False,
            timeout=httpx.Timeout(REQUEST_TIMEOUT_SECONDS),
            trust_env=True,
        )

    tmp_path: Optional[Path] = None
    try:
        for hop in range(MAX_REDIRECTS + 1):
            current_url = validate_media_url(current_url)
            async with client.stream(
                "GET",
                current_url,
                headers={"Accept": accept, "User-Agent": "TelegramFeed/1.0"},
            ) as response:
                if response.status_code in (301, 302, 303, 307, 308):
                    location = response.headers.get("location")
                    if not location:
                        raise MediaDownloadError(  # noqa: TRY301
                            "redirect response without Location header"
                        )
                    if hop >= MAX_REDIRECTS:
                        raise MediaDownloadError("too many media redirects")  # noqa: TRY301
                    current_url = urljoin(current_url, location)
                    continue
                if response.status_code != 200:
                    raise MediaDownloadError(  # noqa: TRY301
                        f"media download failed (HTTP {response.status_code})"
                    )

                content_length = response.headers.get("content-length")
                if content_length:
                    try:
                        if int(content_length) > limit:
                            raise MediaDownloadError("media exceeds configured size limit")
                    except ValueError:
                        pass

                header_buffer = b""
                detected: Optional[tuple[str, str]] = None
                total = 0
                digest = hashlib.sha256()
                tmp_name = f".web-{message_id}-{position}-{uuid.uuid4().hex}.tmp"
                tmp_path = media_dir / tmp_name
                with tmp_path.open("wb") as fh:
                    async for chunk in response.aiter_bytes(chunk_size=STREAM_CHUNK_SIZE):
                        if not chunk:
                            continue
                        total += len(chunk)
                        if total > limit:
                            raise MediaDownloadError(  # noqa: TRY301
                                "media exceeds configured size limit"
                            )
                        if detected is None:
                            header_buffer = (header_buffer + chunk)[:64]
                            detected = _detect_type(media_kind, header_buffer)
                        digest.update(chunk)
                        fh.write(chunk)
                    fh.flush()
                    os.fsync(fh.fileno())

                if detected is None:
                    detected = _detect_type(media_kind, header_buffer)
                if detected is None:
                    raise MediaDownloadError(  # noqa: TRY301
                        f"downloaded file is not a supported {media_kind}"
                    )
                if total <= 0:
                    raise MediaDownloadError("downloaded media is empty")  # noqa: TRY301

                mime_type, extension = detected
                dest = media_dir / f"web-{message_id}-{position}.{extension}"
                os.replace(tmp_path, dest)
                tmp_path = None
                try:
                    relative = str(dest.relative_to(root))
                except ValueError as exc:
                    raise MediaDownloadError("media path escaped MEDIA_ROOT") from exc
                return DownloadedPhoto(
                    storage_path=relative,
                    mime_type=mime_type,
                    size_bytes=total,
                    sha256=digest.hexdigest(),
                )
        raise MediaDownloadError("too many media redirects")  # noqa: TRY301
    except MediaDownloadError:
        raise
    except httpx.HTTPError as exc:
        raise MediaDownloadError(f"media download failed: {exc}") from exc
    except Exception as exc:
        raise MediaDownloadError(f"media download error: {exc}") from exc
    finally:
        if tmp_path is not None:
            with contextlib.suppress(OSError):
                tmp_path.unlink(missing_ok=True)
        if owns_client:
            await client.aclose()


async def download_web_photo(
    url: str,
    *,
    media_root: str | Path,
    channel_id: int,
    message_id: int,
    position: int,
    max_size_bytes: Optional[int] = None,
    client: Optional[httpx.AsyncClient] = None,
) -> DownloadedPhoto:
    """Download and validate a single web photo into ``MEDIA_ROOT``.

    Raises :class:`MediaDownloadError` for any policy/validation/size/HTTP
    failure. Temporary files are always removed on error.
    """
    return await _download_web_media(
        url,
        media_root=media_root,
        channel_id=channel_id,
        message_id=message_id,
        position=position,
        media_kind="image",
        accept="image/*,*/*;q=0.8",
        max_size_bytes=max_size_bytes,
        client=client,
    )


async def download_web_video(
    url: str,
    *,
    media_root: str | Path,
    channel_id: int,
    message_id: int,
    position: int,
    max_size_bytes: Optional[int] = None,
    client: Optional[httpx.AsyncClient] = None,
) -> DownloadedPhoto:
    """Download and validate a single web video into ``MEDIA_ROOT``."""
    return await _download_web_media(
        url,
        media_root=media_root,
        channel_id=channel_id,
        message_id=message_id,
        position=position,
        media_kind="video",
        accept="video/*,*/*;q=0.8",
        max_size_bytes=max_size_bytes,
        client=client,
    )
