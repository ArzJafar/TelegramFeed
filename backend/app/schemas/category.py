"""Category schemas."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from app.schemas.base import BaseSchema


class CategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    slug: str = Field(min_length=1, max_length=255)
    description: Optional[str] = None


class CategoryUpdate(BaseModel):
    name: Optional[str] = Field(default=None, max_length=255)
    slug: Optional[str] = Field(default=None, max_length=255)
    description: Optional[str] = None


class CategoryOut(BaseSchema):
    id: int
    name: str
    slug: str
    description: Optional[str] = None
    user_id: Optional[int] = None
    channel_count: int = 0
    created_at: datetime
    updated_at: datetime
