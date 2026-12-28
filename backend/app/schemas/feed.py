"""Feed schemas."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field

from app.core.query import SORT_QUERY_PATTERN
from app.schemas.post import PostOut


class FeedQuery(BaseModel):
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=50, ge=1, le=200)
    channel_id: Optional[int] = None
    category_id: Optional[int] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    is_read: Optional[bool] = None
    bookmarked: Optional[bool] = None
    search: Optional[str] = None
    sort: str = Field(default="-sent_at", pattern=SORT_QUERY_PATTERN)


class FeedResponse(BaseModel):
    items: List[PostOut]
    total: int
    page: int
    page_size: int
    pages: int
