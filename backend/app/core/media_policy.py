"""Central media MIME policy shared by downloaders and delivery routes.

Only explicitly allowed raster images, audio and video types may be stored and
served inline. Everything else (SVG/HTML/XML/PDF/executables/unknown binary)
is rejected for download or delivered as an opaque attachment.
"""

from __future__ import annotations

# Types safe to render inline in an <img>/<video>/<audio> element.
INLINE_SAFE_MIME_TYPES = frozenset(
    {
        "image/jpeg",
        "image/png",
        "image/gif",
        "image/webp",
        "image/avif",
        "video/mp4",
        "video/webm",
        "video/quicktime",
        "video/x-matroska",
        "video/ogg",
        "audio/mpeg",
        "audio/mp4",
        "audio/ogg",
        "audio/wav",
        "audio/x-wav",
        "audio/webm",
        "audio/flac",
        "audio/aac",
        "audio/opus",
    }
)

# Document types allowed to be downloaded, but always served as attachment.
ATTACHMENT_ONLY_MIME_TYPES = frozenset({"application/pdf"})

DOWNLOADABLE_MIME_TYPES = INLINE_SAFE_MIME_TYPES | ATTACHMENT_ONLY_MIME_TYPES

# Explicitly denied active content types (defense in depth / audit clarity).
DANGEROUS_MIME_TYPES = frozenset(
    {
        "image/svg+xml",
        "text/html",
        "application/xhtml+xml",
        "text/xml",
        "application/xml",
        "text/javascript",
        "application/javascript",
        "application/x-shockwave-flash",
        "application/x-msdownload",
        "application/x-executable",
    }
)


def normalize_mime(value: str | None) -> str:
    """Return a lower-cased MIME type without parameters."""
    return (value or "").split(";", 1)[0].strip().lower()


def is_downloadable_mime(value: str | None) -> bool:
    """Return True only for explicitly allowed, non-dangerous MIME types."""
    mime = normalize_mime(value)
    return mime in DOWNLOADABLE_MIME_TYPES and mime not in DANGEROUS_MIME_TYPES


def safe_disposition(value: str | None) -> tuple[str, str]:
    """Return ``(served_mime, content_disposition_type)`` for delivery.

    Unknown or active types are forced to an ``application/octet-stream``
    attachment so they can never execute in the application origin.
    """
    mime = normalize_mime(value)
    if mime in INLINE_SAFE_MIME_TYPES and mime not in DANGEROUS_MIME_TYPES:
        return mime, "inline"
    return "application/octet-stream", "attachment"
