"""Add sync job lease/attempts/scheduling fields.

Adds attempts/max_attempts/run_after/lease_until/lease_owner to sync_jobs so
the worker can claim jobs atomically, retry with backoff, defer FloodWait, and
recover stale leases after a restart.
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("sync_jobs") as batch_op:
        batch_op.add_column(sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"))
        batch_op.add_column(
            sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="5")
        )
        batch_op.add_column(sa.Column("run_after", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("lease_until", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("lease_owner", sa.String(255), nullable=True))
    op.create_index("ix_sync_jobs_run_after_status", "sync_jobs", ["run_after", "status"])


def downgrade() -> None:
    with op.batch_alter_table("sync_jobs") as batch_op:
        batch_op.drop_index("ix_sync_jobs_run_after_status")
        batch_op.drop_column("lease_owner")
        batch_op.drop_column("lease_until")
        batch_op.drop_column("run_after")
        batch_op.drop_column("max_attempts")
        batch_op.drop_column("attempts")
