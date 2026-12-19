"""Media schemas."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel

from app.schemas.base import BaseSchema


class MediaOut(BaseSchema):
    id: int
    file_id: str
    original_name: Optional[str] = None
    mime_type: Optional[str] = None
    size_bytes: int
    storage_path: str
    sha256: Optional[str] = None
    width: Optional[int] = None
    height: Optional[int] = None
    duration_sec: Optional[int] = None
    thumbnail_path: Optional[str] = None
    created_at: datetime


class MediaDTO(BaseModel):
    """Public media representation for feed/search: excludes internal storage_path."""

    file_id: str
    original_name: Optional[str] = None
    mime_type: Optional[str] = None
    size_bytes: int = 0
    width: Optional[int] = None
    height: Optional[int] = None
    duration_sec: Optional[int] = None
