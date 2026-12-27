"""Extract public-channel video metadata from Telegram's web preview page.

tgfeed only exposes photo galleries in its RSS output. Public posts with videos
therefore need a small supplementary read of ``https://t.me/s/{username}``,
which is the same public preview page tgfeed itself scrapes. Only fixed,
username-validated t.me URLs are fetched; video/thumbnail URLs found in the
markup are later validated and downloaded by :mod:`app.tgfeed.media_downloader`.
"""

from __future__ import annotations

import re
from html.parser import HTMLParser
from typing import Optional

import httpx

from app.tgfeed.parser import ParsedVideo, TgfeedError

PREVIEW_BASE_URL = "https://t.me"
MAX_PREVIEW_BYTES = 5 * 1024 * 1024
PREVIEW_TIMEOUT_SECONDS = 30.0
PREVIEW_STREAM_CHUNK_SIZE = 64 * 1024
PREVIEW_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
)

_USERNAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{3,31}$")
_DATA_POST_RE = re.compile(r"^[^/]+/(\d+)$")
_CSS_URL_RE = re.compile(r"url\(\s*(['\"]?)(.*?)\1\s*\)", re.IGNORECASE)
_CSS_WIDTH_RE = re.compile(r"(?:^|;)\s*width\s*:\s*([0-9]+(?:\.[0-9]+)?)px", re.IGNORECASE)
_CSS_PADDING_TOP_RE = re.compile(
    r"(?:^|;)\s*padding-top\s*:\s*([0-9]+(?:\.[0-9]+)?)%", re.IGNORECASE
)


def _extract_css_url(style: str) -> Optional[str]:
    match = _CSS_URL_RE.search(style or "")
    if not match:
        return None
    value = match.group(2).strip()
    return value or None


def _parse_duration(value: str) -> Optional[int]:
    parts = [part.strip() for part in (value or "").strip().split(":")]
    if len(parts) not in (2, 3) or not all(part.isdigit() for part in parts):
        return None
    numbers = [int(part) for part in parts]
    if len(numbers) == 2:
        minutes, seconds = numbers
        return minutes * 60 + seconds
    hours, minutes, seconds = numbers
    return hours * 3600 + minutes * 60 + seconds


class _PreviewVideoParser(HTMLParser):
    """Stateful parser for video players in the t.me/s/{username} markup."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.videos_by_message: dict[int, list[ParsedVideo]] = {}
        self._message_id: Optional[int] = None
        self._video: Optional[dict] = None
        self._duration_tag: Optional[str] = None
        self._duration_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        tag = tag.lower()
        attr_map = {name.lower(): (value or "") for name, value in attrs}
        classes = set(attr_map.get("class", "").split())

        if tag == "div":
            match = _DATA_POST_RE.fullmatch(attr_map.get("data-post", "").strip())
            if match:
                self._message_id = int(match.group(1))

        if tag == "a" and "tgme_widget_message_video_player" in classes:
            self._finalize_video()
            href_match = re.search(r"/(\d+)/?$", attr_map.get("href", "").strip())
            message_id = int(href_match.group(1)) if href_match else self._message_id
            self._video = {"message_id": message_id}
            return

        if self._video is None:
            return

        if "tgme_widget_message_video_thumb" in classes:
            thumbnail = _extract_css_url(attr_map.get("style", ""))
            if thumbnail:
                self._video["thumbnail_url"] = thumbnail
        elif "tgme_widget_message_video_wrap" in classes:
            style = attr_map.get("style", "")
            width_match = _CSS_WIDTH_RE.search(style)
            padding_match = _CSS_PADDING_TOP_RE.search(style)
            if width_match:
                width = round(float(width_match.group(1)))
                if width > 0:
                    self._video["width"] = width
                    if padding_match:
                        pad = float(padding_match.group(1))
                        if pad > 0:
                            self._video["height"] = round(width * pad / 100.0)
        elif tag == "video":
            src = attr_map.get("src", "").strip()
            if src:
                self._video["video_url"] = src
        elif "message_video_duration" in classes:
            self._duration_tag = tag
            self._duration_parts = []

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        self.handle_starttag(tag, attrs)
        if self._duration_tag == tag.lower():
            self._finish_duration()

    def handle_data(self, data: str) -> None:
        if self._duration_tag is not None:
            self._duration_parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if self._duration_tag == tag:
            self._finish_duration()
        if tag == "a" and self._video is not None:
            self._finalize_video()

    def _finish_duration(self) -> None:
        if self._video is not None:
            duration = _parse_duration("".join(self._duration_parts))
            if duration is not None:
                self._video["duration_sec"] = duration
        self._duration_tag = None
        self._duration_parts = []

    def _finalize_video(self) -> None:
        data = self._video
        self._video = None
        self._duration_tag = None
        self._duration_parts = []
        if not data:
            return
        message_id = data.get("message_id")
        if message_id is None:
            return
        self.videos_by_message.setdefault(int(message_id), []).append(
            ParsedVideo(
                video_url=data.get("video_url") or None,
                thumbnail_url=data.get("thumbnail_url") or None,
                duration_sec=data.get("duration_sec"),
                width=data.get("width"),
                height=data.get("height"),
            )
        )

    def finish(self) -> dict[int, list[ParsedVideo]]:
        self._finalize_video()
        return self.videos_by_message


def parse_preview_videos(html_text: str) -> dict[int, list[ParsedVideo]]:
    """Return video metadata keyed by message ID from a t.me/s channel page."""
    parser = _PreviewVideoParser()
    try:
        parser.feed(html_text or "")
        parser.close()
    except Exception as exc:
        raise TgfeedError(f"could not parse t.me preview page: {exc}") from exc
    return parser.finish()


async def fetch_channel_preview_videos(
    username: str,
    *,
    client: Optional[httpx.AsyncClient] = None,
    timeout: float = PREVIEW_TIMEOUT_SECONDS,
    max_bytes: int = MAX_PREVIEW_BYTES,
) -> dict[int, list[ParsedVideo]]:
    """Fetch t.me's public preview page and extract video metadata by message ID.

    The public t.me page is reached best-effort. The first attempt honours the
    configured ``HTTPS_PROXY`` (worker/compose proxy). If that fails (e.g. the
    proxy blocks public t.me while a direct route is available) it retries once
    without a proxy so video enrichment is not silently lost for every post.
    """
    canonical = (username or "").strip().lower()
    if not _USERNAME_RE.fullmatch(canonical):
        raise TgfeedError(f"Invalid public channel username: {username!r}")

    url = f"{PREVIEW_BASE_URL}/s/{canonical}"

    async def _fetch(trust_env: bool) -> bytes:
        own = client is None
        c = client or httpx.AsyncClient(
            follow_redirects=False,
            timeout=httpx.Timeout(timeout),
            trust_env=trust_env,
        )
        try:
            async with c.stream(
                "GET",
                url,
                headers={
                    "Accept": "text/html,application/xhtml+xml",
                    "User-Agent": PREVIEW_USER_AGENT,
                },
            ) as response:
                if response.status_code in (301, 302, 303, 307, 308):
                    raise TgfeedError("t.me preview redirected; public preview is unavailable")
                if response.status_code != 200:
                    raise TgfeedError(f"t.me preview error (HTTP {response.status_code})")

                content_type = (
                    response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
                )
                if content_type and content_type not in ("text/html", "application/xhtml+xml"):
                    raise TgfeedError(
                        f"t.me preview returned unexpected content type: {content_type}"
                    )

                content_length = response.headers.get("content-length")
                if content_length:
                    try:
                        if int(content_length) > max_bytes:
                            raise TgfeedError("t.me preview response exceeds size limit")
                    except ValueError:
                        pass

                chunks: list[bytes] = []
                total = 0
                async for chunk in response.aiter_bytes(chunk_size=PREVIEW_STREAM_CHUNK_SIZE):
                    if not chunk:
                        continue
                    total += len(chunk)
                    if total > max_bytes:
                        raise TgfeedError("t.me preview response exceeds size limit")
                    chunks.append(chunk)
        except httpx.HTTPError as exc:
            raise TgfeedError(f"t.me preview is unreachable: {exc}") from exc
        finally:
            if own:
                await c.aclose()
        return b"".join(chunks)

    last_error: Optional[Exception] = None
    for trust_env in (True, False):
        try:
            body = await _fetch(trust_env)
            return parse_preview_videos(body.decode("utf-8", errors="replace"))
        except TgfeedError as exc:
            # Only network-unreachable failures are fixed by dropping the proxy.
            # Bad HTTP status / content type / size limit are retried verbatim.
            if not isinstance(exc.__cause__, httpx.HTTPError):
                raise
            last_error = exc
            continue

    raise TgfeedError(f"t.me preview is unavailable: {last_error}") from last_error
