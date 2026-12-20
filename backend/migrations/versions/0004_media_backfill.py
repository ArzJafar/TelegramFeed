"""Media backfill jobs table for historical media recovery.

Adds a resumable, lease-aware job queue for recovering media from
historical posts that have media_type but no media_file_id link.
States: pending, processing, downloaded, failed, unavailable, retry_scheduled.
"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "media_backfill_jobs",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("channel_id", sa.BigInteger(), nullable=False, index=True),
        sa.Column("post_message_id", sa.BigInteger(), nullable=False, index=True),
        sa.Column("status", sa.String(50), nullable=False, server_default="pending"),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="5"),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("run_after", sa.DateTime(timezone=True), nullable=True),
        sa.Column("lease_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("lease_owner", sa.String(255), nullable=True),
        sa.Column("media_id", sa.BigInteger(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["channel_id"], ["channels.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["media_id"], ["media.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_media_backfill_jobs_status_run_after",
        "media_backfill_jobs",
        ["status", "run_after"],
    )
    op.create_index(
        "uq_media_backfill_jobs_channel_message",
        "media_backfill_jobs",
        ["channel_id", "post_message_id"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("uq_media_backfill_jobs_channel_message", table_name="media_backfill_jobs")
    op.drop_index("ix_media_backfill_jobs_status_run_after", table_name="media_backfill_jobs")
    op.drop_table("media_backfill_jobs")
