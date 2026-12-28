"""Post model."""

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.bookmark import Bookmark
    from app.models.channel import Channel
    from app.models.media import Media
    from app.models.post_media import PostMedia
    from app.models.reading_state import ReadingState


class Post(Base):
    __tablename__ = "posts"
    __table_args__ = (
        Index("ix_posts_channel_sent_at", "channel_id", "sent_at"),
        Index("ix_posts_grouped_id", "grouped_id"),
    )

    channel_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("channels.id", ondelete="CASCADE"), primary_key=True
    )
    message_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    grouped_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_norm: Mapped[Optional[str]] = mapped_column(Text, nullable=True, index=True)
    media_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    media_file_id: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("media.id", ondelete="SET NULL"), nullable=True
    )
    views: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    forwards: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    replies: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    is_edited: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    edited_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    tg_link: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    channel: Mapped["Channel"] = relationship(back_populates="posts")
    media_ref: Mapped[Optional["Media"]] = relationship(
        back_populates="posts", foreign_keys=[media_file_id]
    )
    media_items: Mapped[list["PostMedia"]] = relationship(
        back_populates="post",
        cascade="all, delete-orphan",
        order_by="PostMedia.position",
    )
    reading_states: Mapped[list["ReadingState"]] = relationship(
        back_populates="post", cascade="all, delete-orphan"
    )
    bookmarks: Mapped[list["Bookmark"]] = relationship(
        back_populates="post", cascade="all, delete-orphan"
    )
