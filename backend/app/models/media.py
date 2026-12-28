"""Media model."""

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Integer,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, BigInt

if TYPE_CHECKING:
    from app.models.channel import Channel
    from app.models.post import Post


class Media(Base):
    __tablename__ = "media"

    id: Mapped[int] = mapped_column(BigInt, primary_key=True, autoincrement=True)
    file_id: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    original_name: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    mime_type: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    size_bytes: Mapped[int] = mapped_column(
        BigInteger, nullable=False, default=0, server_default="0"
    )
    storage_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    # Remote origin URL for web-sourced media (used to retry failed downloads).
    source_url: Mapped[Optional[str]] = mapped_column(String(2048), nullable=True)
    sha256: Mapped[Optional[str]] = mapped_column(String(64), index=True, nullable=True)
    width: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    height: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    duration_sec: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    thumbnail_path: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    channel_id: Mapped[Optional[int]] = mapped_column(
        BigInteger, ForeignKey("channels.id", ondelete="SET NULL"), nullable=True, index=True
    )
    channel: Mapped[Optional["Channel"]] = relationship(back_populates="media")
    posts: Mapped[list["Post"]] = relationship(
        back_populates="media_ref", foreign_keys="Post.media_file_id"
    )
