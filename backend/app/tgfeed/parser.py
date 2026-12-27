"""RSS parsing, media extraction, and server-side HTML sanitization for tgfeed."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from typing import Optional
from urllib.parse import urlparse

from defusedxml import ElementTree as DefusedET

from app.telegram.normalizer import normalize_text

CONTENT_NS = "http://purl.org/rss/1.0/modules/content/"
GUID_RE = re.compile(r"https?://t\.me/(?:s/)?[^/\s]+/(\d+)", re.IGNORECASE)
GALLERY_RE = re.compile(
    r'<div\b[^>]*\bclass\s*=\s*["\'][^"\']*\bimage-gallery\b[^"\']*["\'][^>]*>'
    r".*?</div>\s*$",
    re.IGNORECASE | re.DOTALL,
)
PRECEDING_BREAKS_RE = re.compile(r"(?:<br\s*/?>\s*){2}\s*$", re.IGNORECASE)

ALLOWED_TAGS = {
    "p",
    "br",
    "b",
    "strong",
    "i",
    "em",
    "u",
    "s",
    "a",
    "code",
    "pre",
    "blockquote",
    "ul",
    "ol",
    "li",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "hr",
}
VOID_TAGS = {"br", "hr"}
DROP_CONTENT_TAGS = {
    "script",
    "style",
    "iframe",
    "object",
    "embed",
    "svg",
    "math",
    "template",
    "noscript",
}
UNSUPPORTED_MARKER = "TGFEED_UNSUPPORTED"


class TgfeedError(Exception):
    """Base error for tgfeed retrieval/parsing."""


@dataclass
class ParsedVideo:
    """Video metadata extracted from Telegram's public web preview."""

    video_url: Optional[str] = None
    thumbnail_url: Optional[str] = None
    duration_sec: Optional[int] = None
    width: Optional[int] = None
    height: Optional[int] = None


@dataclass
class ParsedPost:
    message_id: int
    tg_link: str
    sent_at: datetime
    content: str
    content_norm: str
    photo_urls: list[str] = field(default_factory=list)
    videos: list[ParsedVideo] = field(default_factory=list)


@dataclass
class ParsedChannel:
    title: str
    avatar_url: Optional[str]
    items: list[ParsedPost]


class _ImageSrcParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.sources: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        if tag.lower() != "img":
            return
        for name, value in attrs:
            if name.lower() == "src" and value:
                src = html.unescape(value).strip()
                if src:
                    self.sources.append(src)
                break

    handle_startendtag = handle_starttag


def _extract_img_sources(fragment: str) -> list[str]:
    parser = _ImageSrcParser()
    try:
        parser.feed(fragment)
        parser.close()
    except Exception:
        return parser.sources
    return parser.sources


def extract_gallery(raw_html: str) -> tuple[str, list[str]]:
    """Strip a trailing tgfeed image-gallery div and return its image URLs in order."""
    if not raw_html:
        return "", []
    match = GALLERY_RE.search(raw_html)
    if not match:
        return raw_html, []
    gallery_html = raw_html[match.start() : match.end()]
    photos = _extract_img_sources(gallery_html)
    before = raw_html[: match.start()]
    before = PRECEDING_BREAKS_RE.sub("", before, count=1)
    return before, photos


class _Sanitizer(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.stack: list[str] = []
        self.drop_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        tag = tag.lower()
        if tag in DROP_CONTENT_TAGS:
            self.drop_depth += 1
            return
        if self.drop_depth:
            return
        if tag not in ALLOWED_TAGS:
            # Unwrap unknown tags: drop the tag itself, keep its text children.
            return
        if tag in VOID_TAGS:
            self.parts.append(f"<{tag}>")
            return
        if tag == "a":
            attr_map = {name.lower(): (value or "") for name, value in attrs}
            href = attr_map.get("href", "").strip()
            parsed = urlparse(href)
            if (
                not href
                or parsed.scheme.lower() not in ("http", "https")
                or not parsed.netloc
                or any(ord(ch) < 0x20 for ch in href)
            ):
                # Invalid/unsafe link: unwrap it and keep the link text.
                return
            title = attr_map.get("title")
            attrs_html = f' href="{html.escape(href, quote=True)}"'
            if title:
                attrs_html += f' title="{html.escape(title, quote=True)}"'
            attrs_html += ' rel="noopener noreferrer" target="_blank"'
            self.stack.append(tag)
            self.parts.append(f"<a{attrs_html}>")
            return
        self.stack.append(tag)
        self.parts.append(f"<{tag}>")

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        tag = tag.lower()
        if tag in DROP_CONTENT_TAGS or self.drop_depth:
            return
        self.handle_starttag(tag, attrs)
        if tag not in VOID_TAGS and self.stack and self.stack[-1] == tag:
            self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in DROP_CONTENT_TAGS:
            if self.drop_depth:
                self.drop_depth -= 1
            return
        if self.drop_depth or tag in VOID_TAGS:
            return
        if tag not in self.stack:
            return
        while self.stack:
            open_tag = self.stack.pop()
            self.parts.append(f"</{open_tag}>")
            if open_tag == tag:
                break

    def handle_data(self, data: str) -> None:
        if self.drop_depth or not data:
            return
        self.parts.append(html.escape(data, quote=False))

    def handle_comment(self, data: str) -> None:
        return

    def handle_decl(self, decl: str) -> None:
        return

    def handle_pi(self, data: str) -> None:
        return


def sanitize_html(raw_html: str) -> str:
    """Allow-list sanitize untrusted post HTML; unknown tags are unwrapped."""
    if not raw_html:
        return ""
    parser = _Sanitizer()
    try:
        parser.feed(raw_html)
        parser.close()
    except Exception:
        return html.escape(raw_html, quote=False).replace("\n", "<br>")
    while parser.stack:
        parser.parts.append(f"</{parser.stack.pop()}>")
    result = "".join(parser.parts).strip()
    return result


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag.lower() in ("br", "p", "div", "li"):
            self.parts.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in ("p", "div", "li"):
            self.parts.append(" ")

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def html_to_text(raw_html: str) -> str:
    if not raw_html:
        return ""
    extractor = _TextExtractor()
    try:
        extractor.feed(raw_html)
        extractor.close()
    except Exception:
        return html.unescape(re.sub(r"<[^>]+>", " ", raw_html))
    return "".join(extractor.parts)


def _parse_pub_date(value: Optional[str]) -> datetime:
    if not value:
        raise TgfeedError("RSS item is missing pubDate")
    try:
        dt = parsedate_to_datetime(value)
    except (TypeError, ValueError) as exc:
        raise TgfeedError(f"Invalid RSS pubDate: {value!r}") from exc
    if dt is None:
        raise TgfeedError(f"Invalid RSS pubDate: {value!r}")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _parse_message_id(guid: Optional[str], link: Optional[str]) -> tuple[int, str]:
    raw = (guid or link or "").strip()
    match = GUID_RE.search(raw)
    if not match:
        raise TgfeedError("RSS item has no valid Telegram message guid")
    tg_link = raw if raw.startswith("http") else f"https://t.me/{raw.lstrip('/')}"
    return int(match.group(1)), tg_link


def parse_feed(xml_content: bytes | str) -> ParsedChannel:
    """Parse a tgfeed RSS response into channel metadata and normalized posts."""
    try:
        root = DefusedET.fromstring(xml_content)
    except Exception as exc:
        raise TgfeedError(f"Invalid RSS from tgfeed: {exc}") from exc

    channel = root.find("channel")
    if channel is None:
        raise TgfeedError("Invalid RSS from tgfeed: missing <channel>")

    title = (channel.findtext("title") or "").strip()
    avatar_url = (channel.findtext("image/url") or "").strip() or None

    items: list[ParsedPost] = []
    for item in channel.findall("item"):
        guid = item.findtext("guid")
        link = item.findtext("link")
        message_id, tg_link = _parse_message_id(guid, link)
        sent_at = _parse_pub_date(item.findtext("pubDate"))

        content_el = item.find(f"{{{CONTENT_NS}}}encoded")
        raw_content = content_el.text if content_el is not None and content_el.text else ""
        if not raw_content:
            raw_content = item.findtext("description") or ""

        enclosure = item.find("enclosure")
        enclosure_url = None
        if enclosure is not None:
            enclosure_url = (enclosure.get("url") or "").strip() or None

        if UNSUPPORTED_MARKER in raw_content:
            body_raw = ""
            photos: list[str] = []
            note = "This message contains unsupported content."
            if tg_link:
                body_raw = (
                    f"<p>{note} "
                    f'<a href="{html.escape(tg_link, quote=True)}">Open in Telegram</a></p>'
                )
            else:
                body_raw = f"<p>{note}</p>"
            content = sanitize_html(body_raw)
        else:
            body_raw, gallery_photos = extract_gallery(raw_content)
            photos = list(gallery_photos)
            content = sanitize_html(body_raw)
            if not photos and enclosure_url and not html_to_text(content).strip():
                # Single image-only post: tgfeed exposes the photo only via <enclosure>.
                photos = [enclosure_url]
            # Enclosure with text (no gallery) is a link preview, not a post photo.

        content_norm = normalize_text(html_to_text(content))
        items.append(
            ParsedPost(
                message_id=message_id,
                tg_link=tg_link,
                sent_at=sent_at,
                content=content,
                content_norm=content_norm,
                photo_urls=photos,
            )
        )

    if not items:
        raise TgfeedError(
            "tgfeed returned an empty feed (channel may not exist, be private, "
            "or have no public web preview)"
        )

    return ParsedChannel(title=title, avatar_url=avatar_url, items=items)
