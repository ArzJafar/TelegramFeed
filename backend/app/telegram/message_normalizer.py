"""Telegram message normalization.

Converts a Telethon Message into a plain dict suitable for DB storage.
Handles grouped media (grouped_id), text/html content, media metadata,
timestamps, and the t.me link. Identity is (channel_id, message_id).
"""

import html
import re
from datetime import timezone
from typing import Optional

from telethon.tl.types import Message

from app.telegram.normalizer import normalize_text


def _render_html(message: Message) -> str:
    """Render message text with entities as safe HTML (preserved as original content)."""
    text = message.message or ""
    if not text:
        return ""
    try:
        # Telethon's Message.to_dict includes text_html if available
        text_html = getattr(message, "text_html", None)
        if isinstance(text_html, str) and text_html.strip():
            return text_html
    except Exception:
        pass
    # Fallback: escape plain text
    return html.escape(text).replace("\n", "<br>")


def _plain_text(message: Message) -> str:
    """Return the message's plain text (no HTML/entities) for normalization."""
    raw = getattr(message, "message", None) or ""
    if raw:
        return raw
    # Fallback: strip tags from the rendered HTML content.
    html_content = _render_html(message)
    text = re.sub(r"<[^>]+>", " ", html_content)
    text = html.unescape(text)
    return text


def _extract_media(message: Message) -> Optional[dict]:
    media = message.media
    if media is None:
        return None
    info: dict = {}
    # Photo
    from telethon.tl.types import MessageMediaDocument, MessageMediaPhoto

    if isinstance(media, MessageMediaPhoto):
        info["media_type"] = "photo"
        # Telegram photos are always JPEG on the wire. The photo object carries
        # the stable file id; MessageMediaPhoto itself has no id attribute.
        info["mime_type"] = "image/jpeg"
        photo = getattr(media, "photo", None)
        photo_id = getattr(photo, "id", None) if photo is not None else None
        if photo_id is not None:
            info["file_id"] = str(photo_id)
        width = height = size = None
        for size_obj in getattr(photo, "sizes", None) or []:
            w = getattr(size_obj, "w", None)
            h = getattr(size_obj, "h", None)
            if isinstance(w, int) and isinstance(h, int) and w > 0 and h > 0:
                width, height = w, h
            sz = getattr(size_obj, "size", None)
            if isinstance(sz, int) and sz > 0:
                size = sz
        if width is not None:
            info["width"] = width
            info["height"] = height
        if size is not None:
            info["size_bytes"] = size
    elif isinstance(media, MessageMediaDocument):
        doc = getattr(media, "document", None)
        info["media_type"] = "document"
        mime = getattr(doc, "mime_type", None) if doc else None
        info["mime_type"] = mime
        doc_id = getattr(doc, "id", None) if doc is not None else None
        if doc_id is not None:
            info["file_id"] = str(doc_id)
        doc_size = getattr(doc, "size", None) if doc is not None else None
        if isinstance(doc_size, int) and doc_size > 0:
            info["size_bytes"] = doc_size
        if mime:
            if mime.startswith("image/"):
                info["media_type"] = "photo"
            elif mime.startswith("video/"):
                info["media_type"] = "video"
            elif mime.startswith("audio/"):
                info["media_type"] = "audio"
            elif mime.startswith("voice"):
                info["media_type"] = "voice"
        # attributes for width/height/duration
        if doc:
            for attr in getattr(doc, "attributes", []) or []:
                a_type = type(attr).__name__
                if a_type == "DocumentAttributeImageSize":
                    info["width"] = getattr(attr, "w", None)
                    info["height"] = getattr(attr, "h", None)
                elif a_type == "DocumentAttributeVideo":
                    info["duration_sec"] = getattr(attr, "duration", None)
                    info["width"] = getattr(attr, "w", None)
                    info["height"] = getattr(attr, "h", None)
                elif a_type == "DocumentAttributeAudio":
                    info["duration_sec"] = getattr(attr, "duration", None)
                    info["voice"] = getattr(attr, "voice", False)
                    if getattr(attr, "voice", False):
                        info["media_type"] = "voice"
                elif a_type in ("DocumentAttributeFilename", "DocumentAttributeFileName"):
                    info["original_name"] = getattr(attr, "file_name", None)
    else:
        info["media_type"] = "other"
    info.setdefault("file_id", "")
    return info

def normalize_message(
    message: Message,
    channel_id: int,
    telegram_id: Optional[int] = None,
    username: Optional[str] = None,
) -> dict:
    """Normalize a Telethon Message into a storage dict.

    Returns a dict with two keys:
      - ``post``: fields valid for the ``Post`` model (suitable for ``Post(**data)``).
      - ``media``: media-only fields for the ``Media`` model, or ``None`` if no media.

    `channel_id` is the stable surrogate channel id (post FK). `telegram_id`/`username`
    are used to build the public t.me link and are never written to posts.channel_id.
    """
    sent_at = message.date
    if sent_at is not None and sent_at.tzinfo is None:
        sent_at = sent_at.replace(tzinfo=timezone.utc)

    content = _render_html(message)
    media_info = _extract_media(message)

    grouped_id = None
    if message.grouped_id is not None:
        grouped_id = str(message.grouped_id)

    # Plain-text normalized form used for search (content may be HTML).
    content_norm = normalize_text(_plain_text(message))

    # t.me link: prefer username, else the Telegram channel id (-100... form).
    if username:
        tg_link = f"https://t.me/{username}/{message.id}"
    elif telegram_id is not None:
        channel_text = str(telegram_id).replace("-100", "")
        tg_link = f"https://t.me/c/{channel_text}/{message.id}"
    else:
        tg_link = None

    post = {
        "channel_id": channel_id,
        "message_id": message.id,
        "grouped_id": grouped_id,
        "sent_at": sent_at,
        "content": content,
        "content_norm": content_norm,
        "media_type": media_info.get("media_type") if media_info else None,
        "views": getattr(message, "views", 0) or 0,
        "forwards": getattr(message, "forwards", 0) or 0,
        "replies": (
            getattr(message.replies, "replies", 0) if getattr(message, "replies", None) else 0
        ),
        "is_edited": bool(message.edit_date),
        "edited_at": message.edit_date,
        "tg_link": tg_link,
    }

    media = None
    if media_info:
        media = {
            "file_id": media_info.get("file_id"),
            "mime_type": media_info.get("mime_type"),
            "original_name": media_info.get("original_name"),
            "width": media_info.get("width"),
            "height": media_info.get("height"),
            "duration_sec": media_info.get("duration_sec"),
            "size_bytes": media_info.get("size_bytes"),
        }

    return {"post": post, "media": media}
