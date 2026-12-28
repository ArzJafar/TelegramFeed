"""Regression tests for Phase 3 Telegram/sync/media pipeline fixes."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from app import models  # noqa: F401
from app.models.base import Base
from app.models.channel import Channel
from app.models.media_backfill_job import MediaBackfillJob
from app.models.post import Post
from app.models.reading_state import ReadingState
from app.models.sync_job import SyncJob
from app.models.sync_state import SynchronizationState
from app.services.media_backfill_service import MediaBackfillService
from app.telegram.message_normalizer import _extract_media
from app.telegram.sync import SyncService
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from telethon.tl.types import (
    Document,
    DocumentAttributeFilename,
    DocumentAttributeVideo,
    MessageMediaDocument,
    MessageMediaPhoto,
    Photo,
    PhotoSize,
)

SYNC_TABLES = [
    "channels",
    "posts",
    "media",
    "post_media",
    "reading_states",
    "synchronization_states",
    "sync_jobs",
    "media_backfill_jobs",
]


async def _make_db(tmp_path):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'phase3.db'}")
    async with engine.begin() as conn:
        await conn.run_sync(
            Base.metadata.create_all,
            tables=[Base.metadata.tables[name] for name in SYNC_TABLES],
        )
    Session = async_sessionmaker(engine, expire_on_commit=False)
    return engine, Session


# ---------------------------------------------------------------------------
# TG-01 media extraction
# ---------------------------------------------------------------------------


def test_extract_media_photo_uses_photo_id_and_jpeg_mime():
    photo = Photo(
        id=777,
        access_hash=1,
        file_reference=b"",
        date=datetime.now(timezone.utc),
        sizes=[PhotoSize(type="m", w=640, h=480, size=12345)],
        dc_id=1,
    )
    msg = SimpleNamespace(media=MessageMediaPhoto(photo=photo))
    info = _extract_media(msg)
    assert info["media_type"] == "photo"
    assert info["file_id"] == "777"
    assert info["mime_type"] == "image/jpeg"
    assert info["width"] == 640 and info["height"] == 480
    assert info["size_bytes"] == 12345


def test_extract_media_document_uses_document_id_and_metadata():
    doc = Document(
        id=888,
        access_hash=1,
        file_reference=b"",
        date=datetime.now(timezone.utc),
        mime_type="video/mp4",
        size=999999,
        dc_id=1,
        attributes=[
            DocumentAttributeVideo(duration=12, w=1280, h=720),
            DocumentAttributeFilename(file_name="clip.mp4"),
        ],
    )
    msg = SimpleNamespace(media=MessageMediaDocument(document=doc))
    info = _extract_media(msg)
    assert info["media_type"] == "video"
    assert info["file_id"] == "888"
    assert info["mime_type"] == "video/mp4"
    assert info["size_bytes"] == 999999
    assert info["width"] == 1280 and info["height"] == 720
    assert info["duration_sec"] == 12
    assert info["original_name"] == "clip.mp4"


# ---------------------------------------------------------------------------
# TG-02/TG-03/TG-05 sync behavior
# ---------------------------------------------------------------------------


def _msg(msg_id, content="hello", edit_date=None):
    return SimpleNamespace(
        id=msg_id,
        date=datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc) + timedelta(minutes=msg_id),
        message=content,
        text_html=None,
        views=1,
        forwards=0,
        replies=None,
        edit_date=edit_date,
        grouped_id=None,
        media=None,
    )


class _FakeTelegramClient:
    def __init__(self, messages):
        self.messages = messages
        self.calls = []

    async def get_entity(self, identity):
        return SimpleNamespace(title="Channel", username="chan", id=123456)

    def iter_messages(self, entity, **kwargs):
        self.calls.append(kwargs)

        async def gen():
            if kwargs.get("reverse"):
                min_id = kwargs.get("min_id", 0)
                for m in sorted(self.messages, key=lambda x: x.id):
                    if m.id > min_id:
                        yield m
            else:
                limit = kwargs.get("limit")
                ordered = sorted(self.messages, key=lambda x: x.id, reverse=True)
                if limit is not None:
                    ordered = ordered[:limit]
                for m in ordered:
                    yield m

        return gen()


class _FakeClientManager:
    def __init__(self, client):
        self.client = client

    async def require_config(self, *_args, **_kwargs):
        return None

    async def get_client(self):
        return self.client


@pytest.mark.asyncio
async def test_sync_backlog_is_paginated_and_not_skipped_by_history_limit(tmp_path):
    engine, Session = await _make_db(tmp_path)
    try:
        async with Session() as session:
            channel = Channel(title="C", username="chan", source="mtproto", synced_message_id=1)
            session.add(channel)
            await session.commit()
            channel_id = channel.id
            existing = Post(
                channel_id=channel_id,
                message_id=1,
                sent_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
                content="old",
                content_norm="old",
            )
            session.add(existing)
            await session.commit()

            fake_client = _FakeTelegramClient([_msg(i, f"m{i}") for i in range(2, 8)])
            manager = _FakeClientManager(fake_client)
            with patch("app.telegram.sync.telegram_client", manager):
                stats = await SyncService(session).sync_channel(channel, limit=2)

            assert stats["status"] == "ok"
            assert stats["inserted"] == 6
            assert stats["last_message_id"] == 7
            # Incremental call must use oldest-first iteration with min_id, not a fixed limit.
            incremental_calls = [c for c in fake_client.calls if c.get("reverse")]
            assert incremental_calls and incremental_calls[0]["min_id"] == 1
            assert "limit" not in incremental_calls[0]

            posts = (await session.execute(select(Post))).scalars().all()
            assert sorted(p.message_id for p in posts) == list(range(1, 8))
            ch = await session.get(Channel, channel_id)
            assert ch.synced_message_id == 7
            # No hardcoded ReadingState user_id=1 rows are created by sync.
            states = (await session.execute(select(ReadingState))).scalars().all()
            assert states == []
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_sync_refreshes_edits_for_older_recent_messages(tmp_path):
    engine, Session = await _make_db(tmp_path)
    try:
        async with Session() as session:
            channel = Channel(title="C", username="chan", source="mtproto", synced_message_id=5)
            session.add(channel)
            await session.commit()
            channel_id = channel.id
            for i in range(1, 6):
                session.add(
                    Post(
                        channel_id=channel_id,
                        message_id=i,
                        sent_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
                        content=f"old{i}",
                        content_norm=f"old{i}",
                        media_type=None,
                        views=1,
                        forwards=0,
                        replies=0,
                        tg_link=f"https://t.me/chan/{i}",
                    )
                )
            await session.commit()

            # Message 1 (older than the cursor) was edited; no newer messages exist.
            edited_at = datetime(2026, 1, 2, tzinfo=timezone.utc)
            fake_client = _FakeTelegramClient(
                [_msg(i, "new1" if i == 1 else f"old{i}", edit_date=edited_at if i == 1 else None) for i in range(1, 6)]
            )
            manager = _FakeClientManager(fake_client)
            with patch("app.telegram.sync.telegram_client", manager):
                stats = await SyncService(session).sync_channel(channel, limit=5)

            assert stats["status"] == "ok"
            assert stats["updated"] == 1
            updated_post = await session.get(Post, {"channel_id": channel_id, "message_id": 1})
            assert updated_post.content == "new1"
            assert updated_post.is_edited is True
            assert updated_post.edited_at is not None
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_mark_rate_limited_uses_valid_sync_state_columns(tmp_path):
    engine, Session = await _make_db(tmp_path)
    try:
        async with Session() as session:
            channel = Channel(title="C", username="chan", source="mtproto")
            session.add(channel)
            await session.commit()
            flood_until = datetime.now(timezone.utc) + timedelta(seconds=60)
            svc = SyncService(session)
            await svc._mark_rate_limited(channel.id, flood_until, "FloodWait: wait 60s")
            state = (
                await session.execute(
                    select(SynchronizationState).where(
                        SynchronizationState.channel_id == channel.id
                    )
                )
            ).scalar_one()
            assert state.last_error == "FloodWait: wait 60s"
            assert state.flood_wait_until.replace(tzinfo=timezone.utc) == flood_until
            assert state.error_count == 1
            assert state.last_attempt_at is not None
            await svc._mark_rate_limited(channel.id, flood_until, "again")
            await session.refresh(state)
            assert state.error_count == 2
    finally:
        await engine.dispose()


# ---------------------------------------------------------------------------
# TG-06 backfill future retries
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_has_pending_jobs_ignores_future_retry_jobs(tmp_path):
    engine, Session = await _make_db(tmp_path)
    try:
        async with Session() as session:
            channel = Channel(title="C", username="chan", source="mtproto")
            session.add(channel)
            await session.commit()
            now = datetime.now(timezone.utc)
            session.add(
                MediaBackfillJob(
                    channel_id=channel.id,
                    post_message_id=1,
                    status="retry_scheduled",
                    run_after=now + timedelta(hours=1),
                )
            )
            await session.commit()
            svc = MediaBackfillService(session)
            assert await svc.has_pending_jobs() is False

            # Once due, it becomes pending work again.
            job = (
                await session.execute(select(MediaBackfillJob))
            ).scalar_one()
            job.run_after = now - timedelta(seconds=1)
            await session.commit()
            assert await svc.has_pending_jobs() is True
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_backfill_rejects_oversized_media_before_download(tmp_path):
    engine, Session = await _make_db(tmp_path)
    try:
        media_root = tmp_path / "media"
        media_root.mkdir()
        with (
            patch("app.services.media_backfill_service.settings.media_root", str(media_root)),
            patch("app.services.media_backfill_service.telegram_client") as mock_client_mgr,
        ):
            mock_client = AsyncMock()
            mock_client_mgr.get_client = AsyncMock(return_value=mock_client)
            mock_client.get_entity = AsyncMock(return_value=MagicMock())
            mock_client.get_messages = AsyncMock(return_value=[MagicMock(media=MagicMock())])
            mock_client.download_media = AsyncMock()
            with patch(
                "app.services.media_backfill_service._extract_media",
                return_value={
                    "media_type": "photo",
                    "mime_type": "image/jpeg",
                    "file_id": "big-photo",
                    "size_bytes": 500 * 1024 * 1024,
                    "original_name": None,
                    "width": None,
                    "height": None,
                    "duration_sec": None,
                },
            ):
                async with Session() as session:
                    channel = Channel(title="C", username="chan", source="mtproto")
                    session.add(channel)
                    await session.commit()
                    session.add(
                        Post(
                            channel_id=channel.id,
                            message_id=1,
                            sent_at=datetime.now(timezone.utc),
                            content="x",
                            content_norm="x",
                            media_type="photo",
                        )
                    )
                    job = MediaBackfillJob(
                        channel_id=channel.id, post_message_id=1, status="pending"
                    )
                    session.add(job)
                    await session.commit()
                    state = await MediaBackfillService(session).process_job(job)
                assert state == "unavailable"
                mock_client.download_media.assert_not_awaited()
    finally:
        await engine.dispose()


# ---------------------------------------------------------------------------
# TG-08 worker retry/backoff and unknown mode
# ---------------------------------------------------------------------------


class _ExplodingTelegramSync:
    def __init__(self, *args, **kwargs):
        pass

    async def sync_channel(self, *args, **kwargs):
        raise RuntimeError("boom")

    async def reconcile_all(self, *args, **kwargs):
        raise AssertionError("must not be called for unknown mode")


@pytest.mark.asyncio
async def test_worker_exception_retries_with_backoff_then_fails(tmp_path):
    engine, Session = await _make_db(tmp_path)
    try:
        import app.worker.main as worker_main

        async with Session() as session:
            channel = Channel(title="C", username="chan", source="mtproto")
            session.add(channel)
            await session.commit()
            channel_id = channel.id
            job = SyncJob(
                channel_id=channel_id,
                mode="manual",
                status="pending",
                attempts=1,
                max_attempts=2,
            )
            session.add(job)
            await session.commit()
            job_id = job.id

        with (
            patch.object(worker_main, "SessionLocal", Session),
            patch.object(worker_main, "TelegramSyncService", _ExplodingTelegramSync),
        ):
            await worker_main._run_job(
                SyncJob(
                    id=job_id,
                    channel_id=channel_id,
                    mode="manual",
                    status="pending",
                    attempts=1,
                    max_attempts=2,
                )
            )
            async with Session() as session:
                retried = await session.get(SyncJob, job_id)
                assert retried.status == "pending"
                assert retried.error and "boom" in retried.error
                assert retried.run_after is not None
                assert retried.finished_at is None
                retried.attempts = 2
                await session.commit()

            # Final attempt: retry budget exhausted -> failed.
            await worker_main._run_job(
                SyncJob(
                    id=job_id,
                    channel_id=channel_id,
                    mode="manual",
                    status="pending",
                    attempts=2,
                    max_attempts=2,
                )
            )
            async with Session() as session:
                failed = await session.get(SyncJob, job_id)
                assert failed.status == "failed"
                assert failed.finished_at is not None
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_worker_unknown_mode_fails_without_dispatching(tmp_path):
    engine, Session = await _make_db(tmp_path)
    try:
        import app.worker.main as worker_main

        async with Session() as session:
            job = SyncJob(channel_id=None, mode="bogus", status="pending")
            session.add(job)
            await session.commit()
            job_id = job.id

        with (
            patch.object(worker_main, "SessionLocal", Session),
            patch.object(worker_main, "TelegramSyncService", _ExplodingTelegramSync),
        ):
            await worker_main._run_job(
                SyncJob(id=job_id, channel_id=None, mode="bogus", status="pending")
            )
            async with Session() as session:
                failed = await session.get(SyncJob, job_id)
                assert failed.status == "failed"
                assert "Unknown sync job mode" in failed.error
                assert failed.finished_at is not None
    finally:
        await engine.dispose()
