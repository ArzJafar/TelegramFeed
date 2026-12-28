"""Shared validation helpers for list/search query parameters."""

from __future__ import annotations

from sqlalchemy import asc, desc
from sqlalchemy.orm import InstrumentedAttribute

from app.models.post import Post

ALLOWED_SORT_FIELDS: dict[str, InstrumentedAttribute] = {
    "sent_at": Post.sent_at,
    "created_at": Post.created_at,
    "views": Post.views,
    "forwards": Post.forwards,
    "replies": Post.replies,
}

SORT_QUERY_PATTERN = r"^-?(sent_at|created_at|views|forwards|replies)$"


def resolve_sort_order(sort: str):
    """Resolve an allowlisted sort expression, defaulting to newest first.

    Never uses getattr on arbitrary user input. Invalid values fall back to the
    documented default (endpoints also reject them with 422 via Query pattern).
    """
    raw = (sort or "").strip()
    descending = raw.startswith("-")
    field = raw[1:] if descending else raw
    column = ALLOWED_SORT_FIELDS.get(field, Post.sent_at)
    return desc(column) if descending else asc(column)
