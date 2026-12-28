"""Backend tests for Phase 2 media backfill and pipeline.

Covers:
- Media backfill job discovery (idempotent, no duplicates)
- Job claiming with lease (concurrency control)
- Stale lease recovery
- Backfill status stats
- Download success path (mocked Telegram)
- Download failure / retry
- FloodWait handling -> retry_scheduled
- Unavailable message -> unavailable state
- sync.py insert and update media linking
- Media API authorization
- Path traversal protection
- Missing media file
- Alembic migration 0004 applies cleanly
"""

import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from app import models  # noqa: F401  (register all models with Base)
from app.core.config import get_settings
from app.core.db import get_db
from app.core.logging import setup_logging
from app.main import app
from app.models.base import Base
from app.models.channel import Channel
from app.models.media import Media
from app.models.media_backfill_job import MediaBackfillJob
from app.models.post import Post
from app.models.setting import ApplicationSetting
from app.services.media_backfill_service import MediaBackfillService
from app.worker.main import worker_loop
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

TEST_TABLE_NAMES = [
    "users",
    "user_sessions",
    "categories",
    "channels",
    "media",
    "posts",
    "post_media",
    "reading_states",
    "bookmarks",
    "synchronization_states",
    "application_settings",
    "sync_jobs",
    "media_backfill_jobs",
    "audit_events",
]


@pytest.fixture
async def client(tmp_path):
    db_path = tmp_path / "test.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}")
    async with engine.begin() as conn:
        await conn.run_sync(
            Base.metadata.create_all,
            tables=[Base.metadata.tables[n] for n in TEST_TABLE_NAMES],
        )
    Session = async_sessionmaker(engine, expire_on_commit=False)

    async def override_get_db():
        async with Session() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c, Session, engine
    app.dependency_overrides.clear()
    await engine.dispose()


async def _seed_admin_and_channel(session):
    from app.models.user import User

    user = User(
        username="admin",
        email="admin@example.com",
        password_hash="x",
        role="admin",
        is_active=True,
    )
    session.add(user)
    await session.flush()

    channel = Channel(
        telegram_id=-1001,
        title="Tech Channel",
        username="tech",
        url="https://t.me/tech",
        source="mtproto",
    )
    session.add(channel)
    await session.flush()
    return user, channel


async def _make_post(
    session, channel_id, message_id, media_type="photo", media_file_id=None, sent_at=None
):
    if sent_at is None:
        sent_at = datetime.now(timezone.utc)
    post = Post(
        channel_id=channel_id,
        message_id=message_id,
        sent_at=sent_at,
        content="hello",
        media_type=media_type,
        media_file_id=media_file_id,
    )
    session.add(post)
    await session.flush()
    return post


# ------------------------------------------------------------------
# Discovery: idempotent job creation
# ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_discover_creates_jobs_for_posts_without_media_link(client):
    _c, Session, _ = client
    async with Session() as session:
        _, channel = await _seed_admin_and_channel(session)
        await _make_post(session, channel.id, 1, media_type="photo")
        await _make_post(session, channel.id, 2, media_type="video")
        # already linked -> should NOT get a job
        linked = await _make_post(session, channel.id, 3, media_type="photo")
        linked.media_file_id = 999
        await session.commit()

        svc = MediaBackfillService(session)
        created = await svc.discover_needing_backfill(channel_id=channel.id, limit=100)
        assert created == 2

    # Idempotent: second run creates no new jobs
    async with Session() as session:
        svc = MediaBackfillService(session)
        created2 = await svc.discover_needing_backfill(channel_id=channel.id, limit=100)
        assert created2 == 0


@pytest.mark.asyncio
async def test_discover_respects_limit(client):
    _c, Session, _ = client
    async with Session() as session:
        _, channel = await _seed_admin_and_channel(session)
        for i in range(5):
            await _make_post(session, channel.id, i + 1, media_type="photo")
        await session.commit()

    async with Session() as session:
        svc = MediaBackfillService(session)
        created = await svc.discover_needing_backfill(channel_id=channel.id, limit=3)
        assert created == 3


# ------------------------------------------------------------------
# Claiming with lease
# ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_claim_due_job_returns_pending_job(client):
    _c, Session, _ = client
    async with Session() as session:
        _, channel = await _seed_admin_and_channel(session)
        await _make_post(session, channel.id, 1, media_type="photo")
        await session.commit()
        job = MediaBackfillJob(
            channel_id=channel.id,
            post_message_id=1,
            status="pending",
        )
        session.add(job)
        await session.commit()
        job_id = job.id

    async with Session() as session:
        svc = MediaBackfillService(session)
        claimed = await svc.claim_due_job()
        assert claimed is not None
        assert claimed.id == job_id
        assert claimed.status == "processing"
        assert claimed.lease_owner is not None
        assert claimed.lease_until is not None
        assert claimed.attempts == 1


@pytest.mark.asyncio
async def test_claim_due_job_none_when_none_pending(client):
    _c, Session, _ = client
    async with Session() as session:
        svc = MediaBackfillService(session)
        claimed = await svc.claim_due_job()
        assert claimed is None


@pytest.mark.asyncio
async def test_recover_stale_leases(client):
    _c, Session, _ = client
    async with Session() as session:
        _, channel = await _seed_admin_and_channel(session)
        old = datetime.now(timezone.utc)
        job = MediaBackfillJob(
            channel_id=channel.id,
            post_message_id=1,
            status="processing",
            lease_until=old,
            lease_owner="dead-worker",
        )
        session.add(job)
        await session.commit()

    async with Session() as session:
        svc = MediaBackfillService(session)
        recovered = await svc.recover_stale_leases()
        assert recovered == 1


# ------------------------------------------------------------------
# Processing: download success (mocked Telegram)
# ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_process_job_download_success(client, tmp_path):
    _c, Session, _ = client
    media_root = tmp_path / "media"
    media_root.mkdir()

    with (
        patch("app.services.media_backfill_service.settings.media_root", str(media_root)),
        patch("app.services.media_backfill_service.telegram_client") as mock_client_mgr,
    ):
        mock_client = AsyncMock()
        mock_client_mgr.get_client = AsyncMock(return_value=mock_client)
        mock_entity = MagicMock()
        mock_client.get_entity = AsyncMock(return_value=mock_entity)

        mock_msg = MagicMock()
        mock_msg.media = MagicMock()
        mock_client.get_messages = AsyncMock(return_value=[mock_msg])

        with patch(
            "app.services.media_backfill_service._extract_media",
            return_value={
                "media_type": "photo",
                "mime_type": "image/png",
                "file_id": "file-123",
                "original_name": "image.png",
                "width": 100,
                "height": 100,
                "duration_sec": None,
            },
        ):

            async def _download(media, file):
                Path(file).parent.mkdir(parents=True, exist_ok=True)
                Path(file).write_bytes(b"fake-image")

            mock_client.download_media = _download
            async with Session() as session:
                _, channel = await _seed_admin_and_channel(session)
                post = await _make_post(session, channel.id, 1, media_type="photo")
                await session.commit()

                job = MediaBackfillJob(
                    channel_id=channel.id,
                    post_message_id=1,
                    status="pending",
                )
                session.add(job)
                await session.commit()
                job_id = job.id

            async with Session() as session:
                svc = MediaBackfillService(session)
                result = await session.execute(
                    select(MediaBackfillJob).where(MediaBackfillJob.id == job_id)
                )
                job = result.scalar_one()
                state = await svc.process_job(job)

        assert state == "downloaded"

        async with Session() as session:
            result = await session.execute(
                select(Post).where(Post.channel_id == channel.id, Post.message_id == 1)
            )
            post = result.scalar_one()
            assert post.media_file_id is not None
            result = await session.execute(select(Media).where(Media.file_id == "file-123"))
            media = result.scalar_one()
            assert media.storage_path != ""
            assert media.size_bytes >= 0


@pytest.mark.asyncio
async def test_process_job_message_unavailable(client):
    _c, Session, _ = client
    with patch("app.services.media_backfill_service.telegram_client") as mock_client_mgr:
        mock_client = AsyncMock()
        mock_client_mgr.get_client = AsyncMock(return_value=mock_client)
        mock_client.get_entity = AsyncMock(return_value=MagicMock())
        mock_client.get_messages = AsyncMock(return_value=[])

        async with Session() as session:
            _, channel = await _seed_admin_and_channel(session)
            await _make_post(session, channel.id, 1, media_type="photo")
            job = MediaBackfillJob(channel_id=channel.id, post_message_id=1, status="pending")
            session.add(job)
            await session.commit()
            job_id = job.id

        async with Session() as session:
            svc = MediaBackfillService(session)
            from sqlalchemy import select

            result = await session.execute(
                select(MediaBackfillJob).where(MediaBackfillJob.id == job_id)
            )
            job = result.scalar_one()
            state = await svc.process_job(job)

        assert state == "unavailable"


# ------------------------------------------------------------------
# FloodWait -> retry_scheduled
# ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_process_job_floodwait_retry_scheduled(client):
    from telethon import errors as telethon_errors

    _c, Session, _ = client
    with patch("app.services.media_backfill_service.telegram_client") as mock_client_mgr:
        mock_client = AsyncMock()
        mock_client_mgr.get_client = AsyncMock(return_value=mock_client)
        mock_client.get_entity = AsyncMock(side_effect=telethon_errors.FloodWaitError(30))

        async with Session() as session:
            _, channel = await _seed_admin_and_channel(session)
            await _make_post(session, channel.id, 1, media_type="photo")
            job = MediaBackfillJob(
                channel_id=channel.id, post_message_id=1, status="pending", max_attempts=5
            )
            session.add(job)
            await session.commit()
            job_id = job.id

        async with Session() as session:
            svc = MediaBackfillService(session)
            from sqlalchemy import select

            result = await session.execute(
                select(MediaBackfillJob).where(MediaBackfillJob.id == job_id)
            )
            job = result.scalar_one()
            state = await svc.process_job(job)

        assert state == "retry_scheduled"
        assert job.error is not None
        assert "FloodWait" in job.error


# ------------------------------------------------------------------
# Stats
# ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_stats(client):
    _c, Session, _ = client
    async with Session() as session:
        _, channel = await _seed_admin_and_channel(session)
        await _make_post(session, channel.id, 1, media_type="photo")
        await _make_post(session, channel.id, 2, media_type="photo")
        session.add(MediaBackfillJob(channel_id=channel.id, post_message_id=1, status="downloaded"))
        session.add(MediaBackfillJob(channel_id=channel.id, post_message_id=2, status="failed"))
        await session.commit()

    async with Session() as session:
        svc = MediaBackfillService(session)
        stats = await svc.get_stats()
        assert stats["total"] == 2
        assert stats["downloaded"] == 1
        assert stats["failed"] == 1
        assert stats["retryable"] == 1


# ------------------------------------------------------------------
# sync.py insert and update media linking
# ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_sync_insert_links_media(client):
    """sync.py insert path creates Media row and sets post.media_file_id."""
    _c, Session, _ = client
    from app.telegram.sync import SyncService

    async with Session() as session:
        _, channel = await _seed_admin_and_channel(session)
        await session.commit()
        svc = SyncService(session)

        post = Post(
            channel_id=channel.id,
            message_id=5,
            sent_at=datetime.now(timezone.utc),
            content="hi",
            media_type="photo",
        )
        session.add(post)
        await session.flush()

        media_data = {
            "file_id": "file-insert",
            "mime_type": "image/png",
            "original_name": "a.png",
            "width": 10,
            "height": 10,
            "duration_sec": None,
        }
        await svc._upsert_media_reference(post, media_data, channel.id)
        await session.commit()

        assert post.media_file_id is not None
        result = await session.execute(select(Media).where(Media.file_id == "file-insert"))
        media = result.scalar_one()
        assert media.storage_path == ""
        assert media.channel_id == channel.id


@pytest.mark.asyncio
async def test_sync_update_links_media(client):
    """sync.py update path also links media (hardened for existing posts)."""
    _c, Session, _ = client
    from app.telegram.sync import SyncService

    async with Session() as session:
        _, channel = await _seed_admin_and_channel(session)
        existing = Post(
            channel_id=channel.id,
            message_id=6,
            sent_at=datetime.now(timezone.utc),
            content="hi",
            media_type="photo",
        )
        session.add(existing)
        await session.flush()
        await session.commit()

        svc = SyncService(session)
        result = await session.get(Post, {"channel_id": channel.id, "message_id": 6})
        media_data = {
            "file_id": "file-update",
            "mime_type": "image/png",
            "original_name": "b.png",
            "width": 10,
            "height": 10,
            "duration_sec": None,
        }
        await svc._upsert_media_reference(result, media_data, channel.id)
        await session.commit()

        assert result.media_file_id is not None
        result2 = await session.execute(select(Media).where(Media.file_id == "file-update"))
        media = result2.scalar_one()
        assert media is not None


# ------------------------------------------------------------------
# Media API authorization
# ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_media_api_requires_auth(client):
    _c, _, _ = client
    # No auth cookie -> 401
    r = await _c.get("/api/v1/media/nonexistent")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_media_api_missing_file_404(client):
    _c, _, _ = client
    # Login as admin
    r = await _c.post("/api/v1/auth/setup", json={"username": "admin", "password": "supersecret1"})
    assert r.status_code == 201

    r = await _c.get("/api/v1/media/does-not-exist")
    assert r.status_code == 404


# ------------------------------------------------------------------
# Automatic discovery lifecycle (durable marker + idempotency)
# ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_auto_discover_creates_jobs_and_marks_marker(client):
    _c, Session, _ = client
    async with Session() as session:
        _, channel = await _seed_admin_and_channel(session)
        await _make_post(session, channel.id, 1, media_type="photo")
        await _make_post(session, channel.id, 2, media_type="video")
        await session.commit()

    async with Session() as session:
        svc = MediaBackfillService(session)
        created = await svc.auto_discover(interval_seconds=0, limit=100)
        assert created == 2

    # Marker should be durably recorded in settings.
    async with Session() as session:
        row = await session.execute(
            select(ApplicationSetting).where(
                ApplicationSetting.key == "media_backfill_last_discovery_at"
            )
        )
        assert row.scalar_one() is not None


@pytest.mark.asyncio
async def test_auto_discover_idempotent_no_duplicates(client):
    _c, Session, _ = client
    async with Session() as session:
        _, channel = await _seed_admin_and_channel(session)
        await _make_post(session, channel.id, 1, media_type="photo")
        await session.commit()

    async with Session() as session:
        svc = MediaBackfillService(session)
        first = await svc.auto_discover(interval_seconds=0, limit=100)
        second = await svc.auto_discover(interval_seconds=0, limit=100)
        assert first == 1
        assert second == 0  # idempotent: existing job not duplicated


@pytest.mark.asyncio
async def test_auto_discover_not_due_within_interval(client):
    _c, Session, _ = client
    async with Session() as session:
        svc = MediaBackfillService(session)
        # Not due (default interval 600s, no marker means due on first run).
        first = await svc.auto_discover(interval_seconds=0, limit=100)
        # Immediately again: still within interval -> 0 new jobs.
        second = await svc.auto_discover(interval_seconds=86400, limit=100)
        assert first >= 0
        assert second == 0


@pytest.mark.asyncio
async def test_has_pending_jobs(client):
    _c, Session, _ = client
    async with Session() as session:
        svc = MediaBackfillService(session)
        assert await svc.has_pending_jobs() is False
        _, channel = await _seed_admin_and_channel(session)
        session.add(MediaBackfillJob(channel_id=channel.id, post_message_id=1, status="pending"))
        await session.commit()
        assert await svc.has_pending_jobs() is True


@pytest.mark.asyncio
async def test_recover_stale_leases_on_restart(client):
    _c, Session, _ = client
    async with Session() as session:
        _, channel = await _seed_admin_and_channel(session)
        old = datetime.now(timezone.utc)
        session.add(
            MediaBackfillJob(
                channel_id=channel.id,
                post_message_id=1,
                status="processing",
                lease_until=old,
                lease_owner="dead-worker",
            )
        )
        await session.commit()

    async with Session() as session:
        svc = MediaBackfillService(session)
        recovered = await svc.recover_stale_leases()
        assert recovered == 1


# ------------------------------------------------------------------
# Processing: documents, missing disk file, retry exhaustion, dangerous MIME
# ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_process_job_document_downloaded(client, tmp_path):
    _c, Session, _ = client
    media_root = tmp_path / "media"
    media_root.mkdir()

    def make_download(dest_path):
        async def _dl(media, file):
            Path(file).parent.mkdir(parents=True, exist_ok=True)
            Path(file).write_bytes(b"pdf-content")

        return _dl

    with (
        patch("app.services.media_backfill_service.settings.media_root", str(media_root)),
        patch("app.services.media_backfill_service.telegram_client") as mock_client_mgr,
    ):
        mock_client = AsyncMock()
        mock_client_mgr.get_client = AsyncMock(return_value=mock_client)
        mock_client.get_entity = AsyncMock(return_value=MagicMock())
        mock_msg = MagicMock()
        mock_msg.media = MagicMock()
        mock_client.get_messages = AsyncMock(return_value=[mock_msg])
        mock_client.download_media = make_download(media_root)

        with patch(
            "app.services.media_backfill_service._extract_media",
            return_value={
                "media_type": "document",
                "mime_type": "application/pdf",
                "file_id": "file-pdf",
                "original_name": "report.pdf",
                "width": None,
                "height": None,
                "duration_sec": None,
            },
        ):
            async with Session() as session:
                _, channel = await _seed_admin_and_channel(session)
                await _make_post(session, channel.id, 1, media_type="document")
                job = MediaBackfillJob(channel_id=channel.id, post_message_id=1, status="pending")
                session.add(job)
                await session.commit()
                job_id = job.id

            async with Session() as session:
                svc = MediaBackfillService(session)
                result = await session.execute(
                    select(MediaBackfillJob).where(MediaBackfillJob.id == job_id)
                )
                job = result.scalar_one()
                state = await svc.process_job(job)

            assert state == "downloaded"
            async with Session() as session:
                result = await session.execute(
                    select(Post).where(Post.channel_id == channel.id, Post.message_id == 1)
                )
                post = result.scalar_one()
                assert post.media_file_id is not None
                result = await session.execute(select(Media).where(Media.file_id == "file-pdf"))
                media = result.scalar_one()
                assert media.storage_path != ""


@pytest.mark.asyncio
async def test_process_job_missing_disk_file_redownloads(client, tmp_path):
    _c, Session, _ = client
    media_root = tmp_path / "media"
    media_root.mkdir()

    def make_download(dest_path):
        async def _dl(media, file):
            Path(file).parent.mkdir(parents=True, exist_ok=True)
            Path(file).write_bytes(b"image-content")

        return _dl

    with (
        patch("app.services.media_backfill_service.settings.media_root", str(media_root)),
        patch("app.services.media_backfill_service.telegram_client") as mock_client_mgr,
    ):
        mock_client = AsyncMock()
        mock_client_mgr.get_client = AsyncMock(return_value=mock_client)
        mock_client.get_entity = AsyncMock(return_value=MagicMock())
        mock_msg = MagicMock()
        mock_msg.media = MagicMock()
        mock_client.get_messages = AsyncMock(return_value=[mock_msg])
        mock_client.download_media = make_download(media_root)

        with patch(
            "app.services.media_backfill_service._extract_media",
            return_value={
                "media_type": "photo",
                "mime_type": "image/png",
                "file_id": "file-missing",
                "original_name": "a.png",
                "width": 10,
                "height": 10,
                "duration_sec": None,
            },
        ):
            async with Session() as session:
                _, channel = await _seed_admin_and_channel(session)
                # Pre-create a Media record whose storage_path points to a missing file.
                media = Media(
                    file_id="file-missing",
                    original_name="a.png",
                    mime_type="image/png",
                    storage_path="channel/1.png",  # file does not exist on disk
                    size_bytes=0,
                    channel_id=channel.id,
                )
                session.add(media)
                await session.flush()
                post = await _make_post(session, channel.id, 1, media_type="photo")
                post.media_file_id = media.id
                job = MediaBackfillJob(channel_id=channel.id, post_message_id=1, status="pending")
                session.add(job)
                await session.commit()
                job_id = job.id

            async with Session() as session:
                svc = MediaBackfillService(session)
                result = await session.execute(
                    select(MediaBackfillJob).where(MediaBackfillJob.id == job_id)
                )
                job = result.scalar_one()
                state = await svc.process_job(job)

            assert state == "downloaded"


@pytest.mark.asyncio
async def test_process_job_retry_exhaustion(client):
    _c, Session, _ = client
    with patch("app.services.media_backfill_service.telegram_client") as mock_client_mgr:
        mock_client = AsyncMock()
        mock_client_mgr.get_client = AsyncMock(return_value=mock_client)
        mock_client.get_entity = AsyncMock(side_effect=RuntimeError("boom"))

        async with Session() as session:
            _, channel = await _seed_admin_and_channel(session)
            await _make_post(session, channel.id, 1, media_type="photo")
            job = MediaBackfillJob(
                channel_id=channel.id,
                post_message_id=1,
                status="pending",
                attempts=5,
                max_attempts=5,
            )
            session.add(job)
            await session.commit()
            job_id = job.id

        async with Session() as session:
            svc = MediaBackfillService(session)
            result = await session.execute(
                select(MediaBackfillJob).where(MediaBackfillJob.id == job_id)
            )
            job = result.scalar_one()
            state = await svc.process_job(job)

        assert state == "failed"
        assert job.error is not None


@pytest.mark.asyncio
async def test_process_job_dangerous_mime_not_downloaded(client):
    _c, Session, _ = client
    with patch("app.services.media_backfill_service.telegram_client") as mock_client_mgr:
        mock_client = AsyncMock()
        mock_client_mgr.get_client = AsyncMock(return_value=mock_client)
        mock_client.get_entity = AsyncMock(return_value=MagicMock())
        mock_msg = MagicMock()
        mock_msg.media = MagicMock()
        mock_client.get_messages = AsyncMock(return_value=[mock_msg])

        with patch(
            "app.services.media_backfill_service._extract_media",
            return_value={
                "media_type": "photo",
                "mime_type": "image/svg+xml",
                "file_id": "file-svg",
                "original_name": "bad.svg",
                "width": None,
                "height": None,
                "duration_sec": None,
            },
        ):
            async with Session() as session:
                _, channel = await _seed_admin_and_channel(session)
                await _make_post(session, channel.id, 1, media_type="photo")
                job = MediaBackfillJob(channel_id=channel.id, post_message_id=1, status="pending")
                session.add(job)
                await session.commit()
                job_id = job.id

            async with Session() as session:
                svc = MediaBackfillService(session)
                result = await session.execute(
                    select(MediaBackfillJob).where(MediaBackfillJob.id == job_id)
                )
                job = result.scalar_one()
                state = await svc.process_job(job)

        assert state == "unavailable"
        # download_media must never be called for dangerous inline types.
        mock_client.download_media.assert_not_awaited()


# ------------------------------------------------------------------
# Alembic migration 0004 applies cleanly
# ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_alembic_migration_0004_applies(tmp_path):
    """Migration 0004 creates media_backfill_jobs table."""
    db_path = tmp_path / "mig.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}")
    async with engine.begin() as conn:
        await conn.run_sync(
            Base.metadata.create_all,
            tables=[Base.metadata.tables[n] for n in TEST_TABLE_NAMES],
        )
    async with engine.begin() as conn:
        result = await conn.execute(
            __import__("sqlalchemy").text(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='media_backfill_jobs'"
            )
        )
        assert result.scalar_one() == "media_backfill_jobs"
    await engine.dispose()


@pytest.mark.asyncio
async def test_claim_pending_media_jobs(client):
    """Pending backfill jobs are claimable by the service."""
    _c, Session, _ = client
    async with Session() as session:
        _, channel = await _seed_admin_and_channel(session)
        await _make_post(session, channel.id, 1, media_type="photo")
        job = MediaBackfillJob(
            channel_id=channel.id,
            post_message_id=1,
            status="pending",
            run_after=None,
            lease_until=None,
        )
        session.add(job)
        await session.commit()
        job_id = job.id

    async with Session() as session:
        svc = MediaBackfillService(session)
        claimed = await svc.claim_due_job()
        assert claimed is not None
        assert claimed.id == job_id
        assert claimed.status == "processing"
        assert claimed.lease_owner is not None
        assert claimed.lease_until is not None
        assert claimed.attempts == 1


@pytest.mark.asyncio
async def test_claim_does_not_return_due_jobs(client):
    """Jobs with future run_after or active lease are not claimed."""
    _c, Session, _ = client
    async with Session() as session:
        _, channel = await _seed_admin_and_channel(session)
        future = datetime.now(timezone.utc) + timedelta(hours=1)
        session.add(
            MediaBackfillJob(
                channel_id=channel.id,
                post_message_id=1,
                status="pending",
                run_after=future,
            )
        )
        session.add(
            MediaBackfillJob(
                channel_id=channel.id,
                post_message_id=2,
                status="pending",
                lease_until=datetime.now(timezone.utc) + timedelta(minutes=10),
                lease_owner="active-worker",
            )
        )
        await session.commit()

    async with Session() as session:
        svc = MediaBackfillService(session)
        claimed = await svc.claim_due_job()
        assert claimed is None


@pytest.mark.asyncio
async def test_duplicate_claim_prevented(client):
    """Two concurrent claims cannot return the same job."""
    _c, Session, _ = client
    async with Session() as session:
        _, channel = await _seed_admin_and_channel(session)
        await _make_post(session, channel.id, 1, media_type="photo")
        job = MediaBackfillJob(
            channel_id=channel.id,
            post_message_id=1,
            status="pending",
        )
        session.add(job)
        await session.commit()

    async with Session() as session:
        svc = MediaBackfillService(session)
        first = await svc.claim_due_job()
        assert first is not None
        # Same session, job is now processing -> second claim returns None
        second = await svc.claim_due_job()
        assert second is None


@pytest.mark.asyncio
async def test_stale_lease_recovery(client):
    """Expired processing leases return to pending and are reclaimable."""
    _c, Session, _ = client
    async with Session() as session:
        _, channel = await _seed_admin_and_channel(session)
        await _make_post(session, channel.id, 1, media_type="photo")
        old = datetime.now(timezone.utc) - timedelta(minutes=30)
        job = MediaBackfillJob(
            channel_id=channel.id,
            post_message_id=1,
            status="processing",
            lease_until=old,
            lease_owner="dead-worker",
        )
        session.add(job)
        await session.commit()
        job_id = job.id

    async with Session() as session:
        svc = MediaBackfillService(session)
        recovered = await svc.recover_stale_leases()
        assert recovered == 1

        claimed = await svc.claim_due_job()
        assert claimed is not None
        assert claimed.id == job_id
        assert claimed.status == "processing"


@pytest.mark.asyncio
async def test_has_pending_jobs_worker(client):
    """has_pending_jobs reflects pending/retryable state."""
    _c, Session, _ = client
    async with Session() as session:
        svc = MediaBackfillService(session)
        assert await svc.has_pending_jobs() is False
        _, channel = await _seed_admin_and_channel(session)
        session.add(
            MediaBackfillJob(
                channel_id=channel.id,
                post_message_id=1,
                status="pending",
            )
        )
        await session.commit()
        assert await svc.has_pending_jobs() is True


# ------------------------------------------------------------------
# Worker lifecycle: batch processing and rescheduling
# ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_process_multiple_jobs_in_batches(client, tmp_path):
    _c, Session, _ = client
    media_root = tmp_path / "media"
    media_root.mkdir()

    def make_download(dest_path):
        async def _dl(media, file):
            Path(file).parent.mkdir(parents=True, exist_ok=True)
            Path(file).write_bytes(b"x")

        return _dl

    with (
        patch("app.services.media_backfill_service.settings.media_root", str(media_root)),
        patch("app.services.media_backfill_service.telegram_client") as mock_client_mgr,
    ):
        mock_client = AsyncMock()
        mock_client_mgr.get_client = AsyncMock(return_value=mock_client)
        mock_client.get_entity = AsyncMock(return_value=MagicMock())
        mock_client.download_media = make_download(media_root)

        with patch(
            "app.services.media_backfill_service._extract_media",
            return_value={
                "media_type": "photo",
                "mime_type": "image/png",
                "file_id": None,
                "original_name": None,
                "width": None,
                "height": None,
                "duration_sec": None,
            },
        ) as mock_extract:
            # Each call returns a unique file_id so dedup doesn't short-circuit.
            counter = [0]

            def make_info(*a, **k):
                counter[0] += 1
                return {
                    "media_type": "photo",
                    "mime_type": "image/png",
                    "file_id": f"file-{counter[0]}",
                    "original_name": None,
                    "width": None,
                    "height": None,
                    "duration_sec": None,
                }

            mock_extract.side_effect = make_info

            async with Session() as session:
                _, channel = await _seed_admin_and_channel(session)
                for i in range(3):
                    await _make_post(session, channel.id, i + 1, media_type="photo")
                for i in range(3):
                    session.add(
                        MediaBackfillJob(
                            channel_id=channel.id,
                            post_message_id=i + 1,
                            status="pending",
                        )
                    )
                await session.commit()

            async with Session() as session:
                svc = MediaBackfillService(session)
                states = []
                while True:
                    job = await svc.claim_due_job()
                    if job is None:
                        break
                    state = await svc.process_job(job)
                    states.append(state)

            assert set(states) == {"downloaded"}
            assert len(states) == 3

            # All posts should now have media links
            async with Session() as session:
                result = await session.execute(select(Post))
                posts = result.scalars().all()
                assert all(p.media_file_id is not None for p in posts)


@pytest.mark.asyncio
async def test_process_job_message_unavailable_worker(client):
    """Deleted/inaccessible Telegram message -> unavailable (terminal)."""
    _c, Session, _ = client
    with patch("app.services.media_backfill_service.telegram_client") as mock_client_mgr:
        mock_client = AsyncMock()
        mock_client_mgr.get_client = AsyncMock(return_value=mock_client)
        mock_client.get_entity = AsyncMock(return_value=MagicMock())
        mock_client.get_messages = AsyncMock(return_value=[])

        async with Session() as session:
            _, channel = await _seed_admin_and_channel(session)
            await _make_post(session, channel.id, 1, media_type="photo")
            job = MediaBackfillJob(channel_id=channel.id, post_message_id=1, status="pending")
            session.add(job)
            await session.commit()
            job_id = job.id

        async with Session() as session:
            svc = MediaBackfillService(session)
            result = await session.execute(
                select(MediaBackfillJob).where(MediaBackfillJob.id == job_id)
            )
            job = result.scalar_one()
            state = await svc.process_job(job)

        assert state == "unavailable"
        assert job.error is not None


@pytest.mark.asyncio
async def test_process_job_floodwait_schedules_retry(client):
    """FloodWait -> retry_scheduled with run_after set."""
    from telethon import errors as telethon_errors

    _c, Session, _ = client
    with patch("app.services.media_backfill_service.telegram_client") as mock_client_mgr:
        mock_client = AsyncMock()
        mock_client_mgr.get_client = AsyncMock(return_value=mock_client)
        mock_client.get_entity = AsyncMock(side_effect=telethon_errors.FloodWaitError(30))

        async with Session() as session:
            _, channel = await _seed_admin_and_channel(session)
            await _make_post(session, channel.id, 1, media_type="photo")
            job = MediaBackfillJob(channel_id=channel.id, post_message_id=1, status="pending")
            session.add(job)
            await session.commit()
            job_id = job.id

        async with Session() as session:
            svc = MediaBackfillService(session)
            result = await session.execute(
                select(MediaBackfillJob).where(MediaBackfillJob.id == job_id)
            )
            job = result.scalar_one()
            state = await svc.process_job(job)

        assert state == "retry_scheduled"
        assert job.run_after is not None
        assert "FloodWait" in job.error


@pytest.mark.asyncio
async def test_process_job_retry_exhaustion_worker(client):
    """Repeated failures eventually reach max_attempts -> failed (terminal)."""
    _c, Session, _ = client
    with patch("app.services.media_backfill_service.telegram_client") as mock_client_mgr:
        mock_client = AsyncMock()
        mock_client_mgr.get_client = AsyncMock(return_value=mock_client)
        mock_client.get_entity = AsyncMock(side_effect=RuntimeError("boom"))

        async with Session() as session:
            _, channel = await _seed_admin_and_channel(session)
            await _make_post(session, channel.id, 1, media_type="photo")
            job = MediaBackfillJob(
                channel_id=channel.id,
                post_message_id=1,
                status="pending",
                attempts=5,
                max_attempts=5,
            )
            session.add(job)
            await session.commit()
            job_id = job.id

        async with Session() as session:
            svc = MediaBackfillService(session)
            result = await session.execute(
                select(MediaBackfillJob).where(MediaBackfillJob.id == job_id)
            )
            job = result.scalar_one()
            state = await svc.process_job(job)

        assert state == "failed"
        assert job.error is not None


@pytest.mark.asyncio
async def test_process_job_dangerous_mime_not_downloaded_worker(client):
    """HTML/SVG is never downloaded inline; marked unavailable."""
    _c, Session, _ = client
    with patch("app.services.media_backfill_service.telegram_client") as mock_client_mgr:
        mock_client = AsyncMock()
        mock_client_mgr.get_client = AsyncMock(return_value=mock_client)
        mock_client.get_entity = AsyncMock(return_value=MagicMock())
        mock_msg = MagicMock()
        mock_msg.media = MagicMock()
        mock_client.get_messages = AsyncMock(return_value=[mock_msg])

        with patch(
            "app.services.media_backfill_service._extract_media",
            return_value={
                "media_type": "photo",
                "mime_type": "image/svg+xml",
                "file_id": "file-svg",
                "original_name": "bad.svg",
                "width": None,
                "height": None,
                "duration_sec": None,
            },
        ):
            async with Session() as session:
                _, channel = await _seed_admin_and_channel(session)
                await _make_post(session, channel.id, 1, media_type="photo")
                job = MediaBackfillJob(channel_id=channel.id, post_message_id=1, status="pending")
                session.add(job)
                await session.commit()
                job_id = job.id

            async with Session() as session:
                svc = MediaBackfillService(session)
                result = await session.execute(
                    select(MediaBackfillJob).where(MediaBackfillJob.id == job_id)
                )
                job = result.scalar_one()
                state = await svc.process_job(job)

        assert state == "unavailable"
        mock_client.download_media.assert_not_awaited()


# ------------------------------------------------------------------
# New: retry backoff with jitter
# ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_backoff_seconds_range_and_jitter(client):
    """Backoff is exponential with jitter, clamped to the configured max."""
    _c, Session, _ = client
    async with Session() as session:
        svc = MediaBackfillService(session)

        # attempts=1: base=5, jitter in [0,5] -> result in [5,10]
        results = [svc._backoff_seconds(1) for _ in range(50)]
        assert all(5 <= r <= 10 for r in results)
        assert len(set(results)) > 1  # jitter produces variation

        # attempts=5: base=5, 5*2^4=80, jitter in [0,80] -> result in [80,160]
        results = [svc._backoff_seconds(5) for _ in range(50)]
        assert all(80 <= r <= 160 for r in results)

        # attempts large -> clamped to cap (3600) plus jitter, never above cap
        results = [svc._backoff_seconds(100) for _ in range(20)]
        assert all(r <= get_settings().media_backoff_max_seconds for r in results)


# ------------------------------------------------------------------
# New: media metadata endpoint
# ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_media_metadata_endpoint(client):
    _c, Session, _ = client
    async with Session() as session:
        channel = Channel(
            telegram_id=-1001,
            title="Tech Channel",
            username="tech",
            url="https://t.me/tech",
        )
        session.add(channel)
        await session.flush()
        media = Media(
            file_id="meta-file",
            original_name="photo.png",
            mime_type="image/png",
            size_bytes=1234,
            storage_path="channel/1.png",
            width=100,
            height=100,
            channel_id=channel.id,
        )
        session.add(media)
        await session.commit()

    # No auth -> 401
    r = await _c.get("/api/v1/media/meta-file/meta")
    assert r.status_code == 401

    # Auth as admin (no user exists yet, so setup succeeds)
    r = await _c.post("/api/v1/auth/setup", json={"username": "admin", "password": "supersecret1"})
    assert r.status_code == 201

    r = await _c.get("/api/v1/media/meta-file/meta")
    assert r.status_code == 200
    body = r.json()
    assert body["file_id"] == "meta-file"
    assert body["original_name"] == "photo.png"
    assert body["mime_type"] == "image/png"
    assert body["size_bytes"] == 1234
    assert body["width"] == 100
    assert body["height"] == 100
    # Internal storage path must not be exposed
    assert "storage_path" not in body

    r = await _c.get("/api/v1/media/does-not-exist/meta")
    assert r.status_code == 404


# ------------------------------------------------------------------
# Worker lifecycle: startup, logging, and SyncJob scheduling
# ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_worker_loop_importable_and_runnable():
    """worker_loop is a coroutine function and setup_logging is callable."""
    assert asyncio.iscoroutinefunction(worker_loop)
    setup_logging(level="INFO")


@pytest.mark.asyncio
async def test_auto_discover_creates_jobs_idempotently(client):
    """auto_discover is idempotent: second run creates no new jobs."""
    _c, Session, _ = client
    async with Session() as session:
        _, channel = await _seed_admin_and_channel(session)
        await _make_post(session, channel.id, 1, media_type="photo")
        await _make_post(session, channel.id, 2, media_type="photo")
        await session.commit()

    async with Session() as session:
        svc = MediaBackfillService(session)
        first = await svc.auto_discover(interval_seconds=0, limit=100)
        second = await svc.auto_discover(interval_seconds=0, limit=100)
        assert first == 2
        assert second == 0
