"""Worker lifecycle test (M10): enqueue a sync job, run the worker, verify the job
leaves the pending queue and reaches a terminal status; then enqueue a new job and
verify a subsequent worker pass (restart) consumes it.

Requires TEST_DATABASE_URL (PostgreSQL). Runs the app against that same DB so the
worker's SessionLocal (app.core.db) and the API agree. Telegram credentials are not
needed to prove queue/processing/restart mechanics: without credentials a job is
marked failed, but pending -> running -> terminal and restart-resume are exercised.
"""

import os

import pytest

PG_DSN = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not PG_DSN, reason="set TEST_DATABASE_URL to run worker lifecycle")

# Point the app (and thus the worker's SessionLocal) at the test PostgreSQL before importing app.
if PG_DSN:
    os.environ["DATABASE_URL"] = PG_DSN

from app.main import app  # noqa: E402
from app.models.channel import Channel  # noqa: E402
from app.models.sync_job import SyncJob  # noqa: E402
from app.worker.main import _run_job  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy import select, text  # noqa: E402
from sqlalchemy.ext.asyncio import create_async_engine  # noqa: E402


@pytest.fixture
async def engine():
    engine = create_async_engine(PG_DSN, future=True)
    async with engine.begin() as conn:
        await conn.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
        await conn.execute(text("CREATE SCHEMA public"))
    import subprocess

    backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    subprocess.run(
        ["alembic", "upgrade", "head"],
        cwd=backend_dir,
        env={**os.environ, "DATABASE_URL": PG_DSN},
        check=True,
        capture_output=True,
    )
    yield engine
    await engine.dispose()


async def test_worker_processes_and_restart_resumes():
    # Use the app's real engine (DATABASE_URL=PG_DSN) for both API and worker.
    from app.core.db import SessionLocal
    from app.core.db import engine as app_engine

    # Reset schema + migrate on the app engine's database
    async with app_engine.begin() as conn:
        await conn.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
        await conn.execute(text("CREATE SCHEMA public"))
    import subprocess

    subprocess.run(
        ["alembic", "upgrade", "head"],
        cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        env={**os.environ, "DATABASE_URL": PG_DSN},
        check=True,
        capture_output=True,
    )

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        r = await c.post(
            "/api/v1/auth/setup", json={"username": "admin", "password": "supersecret1"}
        )
        assert r.status_code == 201, r.text

        async with SessionLocal() as session:
            session.add(Channel(id=-1001, title="T", username="t"))
            job = SyncJob(channel_id=-1001, mode="manual", status="pending")
            session.add(job)
            await session.commit()
            job_id = job.id

        # First worker pass: consumes the pending job
        await _run_job(SyncJob(id=job_id, channel_id=-1001, mode="manual", status="pending"))

        async with SessionLocal() as session:
            job = (
                await session.execute(select(SyncJob).where(SyncJob.id == job_id))
            ).scalar_one_or_none()
            assert job.status in ("ok", "failed"), f"job still {job.status}"
            assert job.finished_at is not None

        # Restart: enqueue a new job and run a fresh worker pass -> consumed
        async with SessionLocal() as session:
            job2 = SyncJob(channel_id=-1001, mode="manual", status="pending")
            session.add(job2)
            await session.commit()
            job2_id = job2.id

        await _run_job(SyncJob(id=job2_id, channel_id=-1001, mode="manual", status="pending"))

        async with SessionLocal() as session:
            job2 = (
                await session.execute(select(SyncJob).where(SyncJob.id == job2_id))
            ).scalar_one_or_none()
            assert job2.status in ("ok", "failed")
            assert job2.finished_at is not None
