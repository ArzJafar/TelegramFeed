"""Add channel source, ordered post media, and media source URLs.

- channels.source: "web" for public channels read through the tgfeed sidecar,
  "mtproto" for Telethon-backed channels. Existing channels that already have
  posts stay on mtproto; channels without posts (and public channels) become web.
  Existing private/invite-link channels remain mtproto.
- post_media: ordered list of media attached to a post (albums/galleries).
  The legacy posts.media_file_id column is kept for backward compatibility.
- media.source_url: origin URL for web-sourced photos so failed downloads can
  be retried later.

Revision ID: 0005
Revises: 0004
"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "channels",
        sa.Column("source", sa.String(20), nullable=False, server_default="web"),
    )
    # Backfill: channels that already have posts keep the existing Telethon path.
    op.execute(
        """
        UPDATE channels c
        SET source = 'mtproto'
        WHERE EXISTS (SELECT 1 FROM posts p WHERE p.channel_id = c.id)
        """
    )
    # Existing private/invite-style channels always remain on mtproto.
    op.execute(
        """
        UPDATE channels
        SET source = 'mtproto'
        WHERE username LIKE '+%'
           OR username LIKE '%joinchat%'
           OR COALESCE(url, '') LIKE '%/+%'
           OR COALESCE(url, '') LIKE '%/joinchat/%'
           OR COALESCE(url, '') LIKE '%/c/%'
        """
    )
    op.create_check_constraint(
        "ck_channels_source", "channels", "source IN ('web', 'mtproto')"
    )

    op.add_column("media", sa.Column("source_url", sa.String(2048), nullable=True))

    op.create_table(
        "post_media",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("channel_id", sa.BigInteger(), nullable=False),
        sa.Column("message_id", sa.BigInteger(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("media_id", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(
            ["channel_id", "message_id"],
            ["posts.channel_id", "posts.message_id"],
            ondelete="CASCADE",
            name="fk_post_media_post",
        ),
        sa.ForeignKeyConstraint(
            ["media_id"],
            ["media.id"],
            ondelete="CASCADE",
            name="fk_post_media_media",
        ),
        sa.UniqueConstraint(
            "channel_id", "message_id", "position", name="uq_post_media_post_position"
        ),
    )
    op.create_index("ix_post_media_media_id", "post_media", ["media_id"])


def downgrade() -> None:
    op.drop_index("ix_post_media_media_id", table_name="post_media")
    op.drop_table("post_media")
    op.drop_column("media", "source_url")
    op.drop_constraint("ck_channels_source", "channels", type_="check")
    op.drop_column("channels", "source")
