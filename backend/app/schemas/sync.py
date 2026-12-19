"""Synchronization schemas."""

from typing import List

from pydantic import BaseModel

from app.schemas.channel import ChannelOut


class SyncStatusResponse(BaseModel):
    channels: List[ChannelOut]


class ReconcileResponse(BaseModel):
    status: str
    message: str
