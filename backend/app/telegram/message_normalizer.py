"""Telegram message normalization.

Converts a Telethon Message into a plain dict suitable for DB storage.
Handles grouped media (grouped_id), text/html content, media metadata,
timestamps, and the t.me link. Identity is (channel_id, message_id).
"""

import html
from datetime import timezone
from typing import Optional

from telethon.tl.types import Message


def _resolve_channel_id(message: Message) -> int:
    peer = message.peer_id
    if peer is None:
        return 0
    # Telethon peer channel_id for channels/supergroups
    channel_id = getattr(peer, "channel_id", None)
    if channel_id is None:
        return 0
    # Telethon stores channel IDs as positive; normalize to -100... absolute form
    if channel_id > 0:
        return int(f"-100{channel_id}")
    return channel_id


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


def _extract_media(message: Message) -> Optional[dict]:
    media = message.media
    if media is None:
        return None
    info: dict = {}
    # Photo
    from telethon.tl.types import MessageMediaDocument, MessageMediaPhoto
    if isinstance(media, MessageMediaPhoto):
        info["media_type"] = "photo"
    elif isinstance(media, MessageMediaDocument):
        doc = media.document
        info["media_type"] = "document"
        mime = getattr(doc, "mime_type", None) if doc else None
        info["mime_type"] = mime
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
                elif a_type == "DocumentAttributeFileName":
                    info["original_name"] = getattr(attr, "file_name", None)
    else:
        info["media_type"] = "other"
    info["file_id"] = str(getattr(media, "id", ""))
    return info


def normalize_message(message: Message, channel_id: int) -> dict:
    """Normalize a Telethon Message into a storage dict."""
    sent_at = message.date
    if sent_at is not None and sent_at.tzinfo is None:
        sent_at = sent_at.replace(tzinfo=timezone.utc)

    content = _render_html(message)
    media_info = _extract_media(message)

    grouped_id = None
    if message.grouped_id is not None:
        grouped_id = str(message.grouped_id)

    # t.me link: use username if available else -100 id
    channel_text = str(channel_id).replace("-100", "")
    tg_link = f"https://t.me/c/{channel_text}/{message.id}"

    return {
        "channel_id": channel_id,
        "message_id": message.id,
        "grouped_id": grouped_id,
        "sent_at": sent_at,
        "content": content,
        "media_type": media_info.get("media_type") if media_info else None,
        "mime_type": media_info.get("mime_type") if media_info else None,
        "original_name": media_info.get("original_name") if media_info else None,
        "file_id": media_info.get("file_id") if media_info else None,
        "width": media_info.get("width") if media_info else None,
        "height": media_info.get("height") if media_info else None,
        "duration_sec": media_info.get("duration_sec") if media_info else None,
        "views": getattr(message, "views", 0) or 0,
        "forwards": getattr(message, "forwards", 0) or 0,
        "replies": (getattr(message.replies, "replies", 0) if getattr(message, "replies", None) else 0),
        "is_edited": bool(message.edit_date),
        "edited_at": message.edit_date,
        "tg_link": tg_link,
    }
