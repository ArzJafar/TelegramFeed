"""Ordered per-post media links (albums/galleries)."""

from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.media import Media
    from app.models.post import Post


class PostMedia(Base):
    """Link a post to an ordered list of media items.

    The legacy ``posts.media_file_id`` column is kept as a convenience pointer to
    the first media item, while this table stores the full ordered list.
    """

    __tablename__ = "post_media"
    __table_args__ = (
        ForeignKeyConstraint(
            ["channel_id", "message_id"],
            ["posts.channel_id", "posts.message_id"],
            ondelete="CASCADE",
            name="fk_post_media_post",
        ),
        UniqueConstraint(
            "channel_id", "message_id", "position", name="uq_post_media_post_position"
        ),
        Index("ix_post_media_media_id", "media_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    channel_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    message_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    media_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("media.id", ondelete="CASCADE", name="fk_post_media_media"),
        nullable=False,
    )

    post: Mapped["Post"] = relationship(back_populates="media_items")
    media: Mapped["Media"] = relationship()
