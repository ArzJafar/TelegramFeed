"""Add surrogate channel id + telegram_id.

channels.id becomes a stable surrogate autoincrement primary key.
channels.telegram_id (BIGINT, unique, nullable) holds the Telegram channel id;
channels.resolved_at marks when a pending channel was resolved.

Child rows (posts, media, reading_states, bookmarks, synchronization_states)
are remapped from the old Telegram-id key to the new surrogate id. sync_jobs
channel_id is likewise remapped (it has no FK in 0001).

Foreign keys to channels.id exist only on: posts, media, synchronization_states.
reading_states/bookmarks reference channels only indirectly via the posts
composite FK, so their channel_id is remapped but no channels FK is touched.

This migration is PostgreSQL-targeted and runs inside a single transaction.
Rehearse on a restored backup before applying to production data.
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

# Tables with a FK column channel_id -> channels.id (drop/recreate constraints).
FK_TABLES = ["posts", "media", "synchronization_states"]
# All tables holding a channel_id that must be remapped (incl. no-FK tables).
REMAP_TABLES = [
    "posts",
    "media",
    "reading_states",
    "bookmarks",
    "synchronization_states",
    "sync_jobs",
]

# ondelete action per FK table for recreation.
FK_ONDELETE = {
    "posts": "CASCADE",
    "media": "SET NULL",
    "synchronization_states": "CASCADE",
}


def _child_fk_names(conn):
    """Return (table, constraint_name) for FKs child -> channels.id."""
    inspector = sa.inspect(conn)
    found = []
    for table in FK_TABLES:
        for fk in inspector.get_foreign_keys(table):
            if (fk.get("referred_table") or "") == "channels":
                found.append((table, fk["name"]))
    return found


def _drop_child_fks(conn):
    for table, name in _child_fk_names(conn):
        op.drop_constraint(name, table, type_="foreignkey")


def _recreate_child_fks(conn):
    for table in FK_TABLES:
        op.create_foreign_key(
            f"fk_{table}_channel_id_channels",
            table,
            "channels",
            ["channel_id"],
            ["id"],
            ondelete=FK_ONDELETE[table],
        )


def upgrade() -> None:
    conn = op.get_bind()

    # 1. Drop child FKs so we can swap the channels table.
    _drop_child_fks(conn)

    # 2. Shadow table with surrogate id + telegram_id + resolved_at.
    op.create_table(
        "channels_new",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("telegram_id", sa.BigInteger(), nullable=True, unique=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("username", sa.String(255), nullable=True, unique=True),
        sa.Column("url", sa.String(512), nullable=True),
        sa.Column("category_id", sa.BigInteger(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("sync_auto", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("sync_history_limit", sa.Integer(), nullable=False, server_default="200"),
        sa.Column("last_sync_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_sync_status", sa.String(50), nullable=True),
        sa.Column("last_sync_error", sa.Text(), nullable=True),
        sa.Column("synced_message_id", sa.BigInteger(), nullable=True),
        sa.Column("avatar_url", sa.String(1024), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["category_id"],
            ["categories.id"],
            ondelete="SET NULL",
            name="fk_channels_new_category_id_categories",
        ),
    )
    op.create_index("ix_channels_new_username", "channels_new", ["username"], unique=True)
    op.create_index("ix_channels_new_category_id", "channels_new", ["category_id"])

    # 3. Copy existing rows: telegram_id = old id (Telegram id).
    op.execute(
        """
        INSERT INTO channels_new
            (telegram_id, resolved_at, title, username, url, category_id, description,
             is_enabled, sync_auto, sync_history_limit, last_sync_at, last_sync_status,
             last_sync_error, synced_message_id, avatar_url, created_at, updated_at)
        SELECT id, NULL, title, username, url, category_id, description, is_enabled, sync_auto,
               sync_history_limit, last_sync_at, last_sync_status, last_sync_error,
               synced_message_id, avatar_url, created_at, updated_at
        FROM channels
        """
    )

    # 4. Remap child rows to new surrogate ids via old_id -> new_id mapping.
    conn.execute(sa.text("CREATE TEMPORARY TABLE channel_id_map (old_id BIGINT, new_id BIGINT)"))
    conn.execute(
        sa.text(
            """
            INSERT INTO channel_id_map (old_id, new_id)
            SELECT c.id, cn.id FROM channels c JOIN channels_new cn ON cn.telegram_id = c.id
            """
        )
    )
    for table in REMAP_TABLES:
        conn.execute(
            sa.text(
                f"UPDATE {table} t SET channel_id = m.new_id "
                f"FROM channel_id_map m WHERE t.channel_id = m.old_id"
            )
        )

    # 5. Swap: drop old channels, rename shadow into place, recreate FKs.
    op.drop_index("ix_channels_username", table_name="channels")
    op.drop_index("ix_channels_category_id", table_name="channels")
    op.drop_table("channels")
    op.rename_table("channels_new", "channels")
    op.create_index("ix_channels_username", "channels", ["username"], unique=True)
    op.create_index("ix_channels_category_id", "channels", ["category_id"])
    _recreate_child_fks(conn)

    conn.execute(sa.text("DROP TABLE channel_id_map"))


def downgrade() -> None:
    """Reverse the surrogate swap. Requires every channel to have a telegram_id."""
    conn = op.get_bind()
    # Never silently drop rows that cannot be mapped back to the legacy
    # Telegram-id primary key (e.g. pending/web channels with telegram_id NULL).
    unmappable = conn.execute(
        sa.text("SELECT count(*) FROM channels WHERE telegram_id IS NULL")
    ).scalar_one()
    if unmappable:
        raise RuntimeError(
            f"Cannot downgrade migration 0002: {unmappable} channel row(s) have "
            "telegram_id NULL and cannot be mapped back to the legacy primary key. "
            "Resolve or remove those channels explicitly before downgrading."
        )
    _drop_child_fks(conn)

    op.create_table(
        "channels_old",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("username", sa.String(255), nullable=True),
        sa.Column("url", sa.String(512), nullable=True),
        sa.Column("category_id", sa.BigInteger(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("sync_auto", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("sync_history_limit", sa.Integer(), nullable=False, server_default="200"),
        sa.Column("last_sync_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_sync_status", sa.String(50), nullable=True),
        sa.Column("last_sync_error", sa.Text(), nullable=True),
        sa.Column("synced_message_id", sa.BigInteger(), nullable=True),
        sa.Column("avatar_url", sa.String(1024), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    conn.execute(
        sa.text(
            """
            INSERT INTO channels_old
                (id, title, username, url, category_id, description, is_enabled, sync_auto,
                 sync_history_limit, last_sync_at, last_sync_status, last_sync_error,
                 synced_message_id, avatar_url, created_at, updated_at)
            SELECT telegram_id, title, username, url, category_id, description, is_enabled, sync_auto,
                   sync_history_limit, last_sync_at, last_sync_status, last_sync_error,
                   synced_message_id, avatar_url, created_at, updated_at
            FROM channels
            WHERE telegram_id IS NOT NULL
            """
        )
    )
    # Remap children back to the Telegram id.
    for table in REMAP_TABLES:
        conn.execute(
            sa.text(
                f"UPDATE {table} t SET channel_id = c.id "
                f"FROM channels c WHERE t.channel_id = c.id AND c.telegram_id IS NOT NULL"
            )
        )

    op.drop_index("ix_channels_username", table_name="channels")
    op.drop_index("ix_channels_category_id", table_name="channels")
    op.drop_table("channels")
    op.rename_table("channels_old", "channels")
    op.create_index("ix_channels_username", "channels", ["username"])
    op.create_index("ix_channels_category_id", "channels", ["category_id"])
    _recreate_child_fks(conn)
