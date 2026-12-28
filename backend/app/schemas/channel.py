"""Channel schemas."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, model_validator

from app.schemas.base import BaseSchema


class ChannelCreate(BaseModel):
    username: str = Field(
        min_length=1, max_length=255, description="Telegram @username, URL or t.me/ link"
    )
    category_id: Optional[int] = None
    description: Optional[str] = None
    sync_auto: bool = True
    sync_history_limit: int = Field(default=200, ge=1, le=10000)


class ChannelUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=255)
    category_id: Optional[int] = None
    description: Optional[str] = None
    is_enabled: Optional[bool] = None
    sync_auto: Optional[bool] = None
    sync_history_limit: Optional[int] = Field(default=None, ge=1, le=10000)

    @model_validator(mode="after")
    def _reject_null_for_required_fields(self) -> "ChannelUpdate":
        for field_name in ("title", "is_enabled", "sync_auto", "sync_history_limit"):
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"{field_name} cannot be null")
        return self


class ChannelOut(BaseSchema):
    id: int
    title: str
    username: Optional[str] = None
    url: Optional[str] = None
    category_id: Optional[int] = None
    category_name: Optional[str] = None
    description: Optional[str] = None
    is_enabled: bool
    sync_auto: bool
    sync_history_limit: int
    last_sync_at: Optional[datetime] = None
    last_sync_status: Optional[str] = None
    last_sync_error: Optional[str] = None
    synced_message_id: Optional[int] = None
    avatar_url: Optional[str] = None
    source: str = "web"


class SyncTrigger(BaseModel):
    channel_id: int


class SyncResult(BaseModel):
    channel_id: int
    fetched: int
    inserted: int
    updated: int
    last_message_id: Optional[int] = None
    status: str
