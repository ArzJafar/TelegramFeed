"""Media backfill job model — tracks historical media recovery per post."""

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, BigInt


class MediaBackfillJob(Base):
    """A resumable job to recover media for a historical post.

    States:
      pending         - queued for processing
      processing      - currently being processed (lease held)
      downloaded      - media successfully recovered and linked
      failed          - download failed, may retry if attempts < max_attempts
      unavailable     - source message/media no longer accessible (permanent)
      retry_scheduled - deferred (e.g. FloodWait), will retry at run_after
    """

    __tablename__ = "media_backfill_jobs"
    __table_args__ = (
        Index(
            "uq_media_backfill_jobs_channel_message",
            "channel_id",
            "post_message_id",
            unique=True,
        ),
        Index("ix_media_backfill_jobs_status_run_after", "status", "run_after"),
    )

    id: Mapped[int] = mapped_column(BigInt, primary_key=True, autoincrement=True)
    channel_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("channels.id", ondelete="CASCADE"), nullable=False, index=True
    )
    post_message_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    status: Mapped[str] = mapped_column(
        String(50), nullable=False, server_default="pending", default="pending"
    )
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0", default=0)
    max_attempts: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="5", default=5
    )
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    run_after: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    lease_until: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    lease_owner: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    media_id: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("media.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
