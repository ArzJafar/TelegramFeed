"""Align database schema with ORM models.

- Add the missing sync_jobs.channel_id -> channels.id foreign key
  (ON DELETE SET NULL) and clean any orphaned channel references first.
- Store audit_events.meta as JSONB on PostgreSQL (the model uses JSONB on
  PostgreSQL and JSON on SQLite for tests).
- Create indexes that existed only in ORM metadata: posts.sent_at,
  categories.user_id, audit_events.user_id.

Revision ID: 0006
Revises: 0005
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        UPDATE sync_jobs
        SET channel_id = NULL
        WHERE channel_id IS NOT NULL
          AND NOT EXISTS (SELECT 1 FROM channels WHERE channels.id = sync_jobs.channel_id)
        """
    )
    op.create_foreign_key(
        "fk_sync_jobs_channel_id_channels",
        "sync_jobs",
        "channels",
        ["channel_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.alter_column(
        "audit_events",
        "meta",
        existing_type=sa.JSON(),
        type_=postgresql.JSONB(astext_type=sa.Text()),
        postgresql_using="meta::jsonb",
        existing_nullable=True,
    )

    op.create_index("ix_posts_sent_at", "posts", ["sent_at"])
    op.create_index("ix_categories_user_id", "categories", ["user_id"])
    op.create_index("ix_audit_events_user_id", "audit_events", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_audit_events_user_id", table_name="audit_events")
    op.drop_index("ix_categories_user_id", table_name="categories")
    op.drop_index("ix_posts_sent_at", table_name="posts")

    op.alter_column(
        "audit_events",
        "meta",
        existing_type=postgresql.JSONB(astext_type=sa.Text()),
        type_=sa.JSON(),
        postgresql_using="meta::json",
        existing_nullable=True,
    )

    op.drop_constraint("fk_sync_jobs_channel_id_channels", "sync_jobs", type_="foreignkey")
