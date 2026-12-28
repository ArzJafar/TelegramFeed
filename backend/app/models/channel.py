"""Channel model."""

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, BigInt

if TYPE_CHECKING:
    from app.models.category import Category
    from app.models.media import Media
    from app.models.post import Post
    from app.models.synchronization_state import SynchronizationState


class Channel(Base):
    __tablename__ = "channels"
    __table_args__ = (CheckConstraint("source IN ('web', 'mtproto')", name="ck_channels_source"),)

    id: Mapped[int] = mapped_column(BigInt, primary_key=True, autoincrement=True)
    telegram_id: Mapped[Optional[int]] = mapped_column(BigInteger, unique=True, nullable=True)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    username: Mapped[Optional[str]] = mapped_column(
        String(255), unique=True, index=True, nullable=True
    )
    url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    category_id: Mapped[Optional[int]] = mapped_column(
        BigInt, ForeignKey("categories.id", ondelete="SET NULL"), nullable=True, index=True
    )
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    sync_auto: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    sync_history_limit: Mapped[int] = mapped_column(
        Integer, nullable=False, default=200, server_default="200"
    )
    last_sync_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_sync_status: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    last_sync_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    synced_message_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    avatar_url: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    # "web" (public preview via tgfeed) or "mtproto" (Telethon, incl. private/invite channels).
    # Matches migration 0005: the database default is "web"; the channel service
    # explicitly sets "mtproto" for private/invite links.
    source: Mapped[str] = mapped_column(
        String(20), nullable=False, default="web", server_default="web"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    category: Mapped[Optional["Category"]] = relationship(back_populates="channels")
    posts: Mapped[list["Post"]] = relationship(
        back_populates="channel", cascade="all, delete-orphan"
    )
    # Media metadata is preserved as an orphan (channel_id NULL) when a channel
    # is deleted, matching the FK ON DELETE SET NULL. Files are not removed by
    # the ORM; storage cleanup is a separate retention concern.
    media: Mapped[list["Media"]] = relationship(back_populates="channel", passive_deletes=True)
    sync_state: Mapped[Optional["SynchronizationState"]] = relationship(
        back_populates="channel", cascade="all, delete-orphan", uselist=False
    )
