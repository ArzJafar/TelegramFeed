"""Post schemas."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel

from app.schemas.base import BaseSchema
from app.schemas.media import MediaDTO


class ChannelBrief(BaseModel):
    id: int
    title: str
    username: Optional[str] = None
    category_name: Optional[str] = None


class PostOut(BaseSchema):
    channel_id: int
    message_id: int
    grouped_id: Optional[str] = None
    sent_at: datetime
    content: str
    content_preview: str
    media_type: Optional[str] = None
    media: Optional[MediaDTO] = None
    views: int
    forwards: int
    replies: int
    is_read: bool
    is_bookmarked: bool
    tg_link: Optional[str] = None
    channel: ChannelBrief


class PostKey(BaseModel):
    channel_id: int
    message_id: int


class ReadUpdateRequest(BaseModel):
    posts: list[PostKey]
    is_read: bool


class BookmarkRequest(BaseModel):
    channel_id: int
    message_id: int
