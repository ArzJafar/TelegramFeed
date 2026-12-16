"""Model sanity tests: build schema on SQLite (no PG server) to validate definitions.

PostgreSQL-specific pg_trgm/gin indexes live in the Alembic migration (not exercised here).
"""
import pytest
from app import models  # noqa: F401  (register)
from app.models.base import Base
from app.models.channel import Channel
from app.models.post import Post
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

# Tables that use PostgreSQL-only types in models (excluded from SQLite check)
PG_ONLY_TABLES = {"audit_events"}


def _sqlite_tables():
    from app.models.base import Base
    return [Base.metadata.tables[name] for name in Base.metadata.tables if name not in PG_ONLY_TABLES]


@pytest.mark.asyncio
async def test_create_tables_and_composite_pk():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all, tables=_sqlite_tables())
    # Verify posts composite PK exists
    posts = Base.metadata.tables["posts"]
    assert list(posts.primary_key.columns.keys()) == ["channel_id", "message_id"]
    # Verify reading_states composite FK to posts
    rs = Base.metadata.tables["reading_states"]
    assert "channel_id" in rs.primary_key.columns and "message_id" in rs.primary_key.columns
    await engine.dispose()


@pytest.mark.asyncio
async def test_upsert_dedup_semantics():
    """Simulate insert-then-conflict for (channel_id, message_id) uniqueness."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all, tables=_sqlite_tables())
    Session = async_sessionmaker(engine, expire_on_commit=False)
    async with Session() as session:
        session.add(Channel(id=-1001, title="Test", username="test"))
        await session.commit()
        session.add(Post(channel_id=-1001, message_id=1, sent_at=__import__("datetime").datetime.now(__import__("datetime").timezone.utc), content="hi"))
        await session.commit()
        # Second insert of same identity should fail (PK violation)
        from sqlalchemy.exc import IntegrityError
        session.add(Post(channel_id=-1001, message_id=1, sent_at=__import__("datetime").datetime.now(__import__("datetime").timezone.utc), content="dup"))
        with pytest.raises(IntegrityError):
            await session.flush()
        await session.rollback()
    await engine.dispose()
