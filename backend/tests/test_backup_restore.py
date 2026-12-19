"""End-to-end PostgreSQL backup/restore test.

Skips unless TEST_DATABASE_URL (or DATABASE_URL) points at a PostgreSQL server
and the postgres client tools (pg_dump/pg_restore/psql) are installed.

The test performs a REAL logical backup and restore:
  1. ensure the source schema is migrated (alembic upgrade head, idempotent),
  2. write a sentinel row into a uniquely named table,
  3. pg_dump -Fc the source database,
  4. create a fresh database and pg_restore the dump into it,
  5. verify the sentinel row and the migrated schema exist in the restored DB,
  6. verify a corrupt dump is rejected by pg_restore (not a silent success),
  7. clean up all temporary databases/tables.

This exercises actual data movement and validation rather than exit codes alone.
"""

import os
import shutil
import subprocess
import tempfile
import uuid
from pathlib import Path

import pytest
from sqlalchemy.engine import make_url

DSN = os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL")
BACKEND_DIR = Path(__file__).resolve().parent.parent

_TOOLS = ("pg_dump", "pg_restore", "psql")
_HAS_TOOLS = all(shutil.which(t) for t in _TOOLS)

pytestmark = [
    pytest.mark.skipif(not DSN, reason="set TEST_DATABASE_URL to a PostgreSQL database"),
    pytest.mark.skipif(not _HAS_TOOLS, reason="pg_dump/pg_restore/psql not installed"),
]


def _sync(dsn: str, database: str | None = None) -> str:
    """Return a synchronous libpq URI (psql/pg_dump/pg_restore need postgresql://)."""
    u = make_url(dsn)
    if database:
        u = u.set(database=database)
    return u.set(drivername="postgresql").render_as_string(hide_password=False)


def _run(
    args: list[str], dsn: str | None = None, check: bool = True
) -> subprocess.CompletedProcess:
    """Run a subprocess, printing stdout/stderr on failure for CI debugging."""
    cmd = list(args)
    if dsn:
        cmd = [args[0], dsn, *args[1:]]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if check and result.returncode != 0:
        print(f"Command failed (exit {result.returncode}): {' '.join(cmd)}")
        if result.stdout:
            print(f"STDOUT:\n{result.stdout}")
        if result.stderr:
            print(f"STDERR:\n{result.stderr}")
        raise subprocess.CalledProcessError(
            result.returncode, cmd, output=result.stdout, stderr=result.stderr
        )
    return result


def _psql(dsn: str, sql: str, check: bool = True) -> subprocess.CompletedProcess:
    return _run(["psql", "-v", "ON_ERROR_STOP=1", "-tAc", sql], dsn=dsn, check=check)


def test_backup_restore_roundtrip_and_corrupt_rejection() -> None:
    assert DSN, "TEST_DATABASE_URL must be set"
    async_dsn = DSN
    src = _sync(DSN)
    admin = _sync(DSN, "postgres")

    suffix = uuid.uuid4().hex[:8]
    restore_db = f"zz_restore_{suffix}"
    corrupt_db = f"zz_corrupt_{suffix}"
    sentinel = f"zz_sentinel_{suffix}"

    tmp = Path(tempfile.mkdtemp(prefix="tf-backup-"))
    dump = tmp / "backup.dump"
    corrupt = tmp / "corrupt.dump"
    corrupt.write_bytes(b"this is definitely not a pg_dump custom-format archive")

    try:
        # 1. Ensure the source schema is migrated (idempotent).
        subprocess.run(
            ["alembic", "upgrade", "head"],
            cwd=BACKEND_DIR,
            env={**os.environ, "DATABASE_URL": async_dsn},
            check=True,
            capture_output=True,
        )

        # 2. Write a sentinel row into a uniquely named table.
        _psql(src, f"DROP TABLE IF EXISTS {sentinel};")
        _psql(src, f"CREATE TABLE {sentinel} (id text primary key, note text);")
        _psql(src, f"INSERT INTO {sentinel} VALUES ('s1', 'roundtrip-ok');")

        # 3. Real logical backup (custom format).
        _run(["pg_dump", "-Fc", src, "-f", str(dump)])
        assert dump.is_file() and dump.stat().st_size > 0, "pg_dump produced an empty archive"

        # 4. Restore into a fresh database (from template0 so the public schema
        #    is clean; PG 15+ template1 pre-creates public with restrictive ACLs).
        # pg_restore may exit 1 for non-fatal conditions (e.g. "already exists"
        # notices); we treat >1 as fatal and rely on data assertions below for
        # the real verification of a successful restore.
        _psql(admin, f"DROP DATABASE IF EXISTS {restore_db};", check=False)
        _psql(admin, f"CREATE DATABASE {restore_db} TEMPLATE template0;")
        restore_result = _run(
            [
                "pg_restore",
                "--no-owner",
                "--no-privileges",
                "-d",
                _sync(DSN, restore_db),
                str(dump),
            ],
            check=False,
        )
        if restore_result.returncode not in (0, 1):
            print(f"pg_restore failed (exit {restore_result.returncode})")
            if restore_result.stderr:
                print(f"STDERR:\n{restore_result.stderr}")
            raise AssertionError(f"pg_restore exited with code {restore_result.returncode}")
        if restore_result.returncode == 1:
            print(
                "pg_restore exited with code 1 (non-fatal warnings possible); "
                "verifying data integrity via assertions below..."
            )

        # 5. Verify data + migrated schema in the restored database.
        restored_dsn = _sync(DSN, restore_db)
        note = _psql(restored_dsn, f"SELECT note FROM {sentinel} WHERE id = 's1';")
        assert note.returncode == 0 and "roundtrip-ok" in note.stdout, (
            "sentinel row missing after restore"
        )
        tables = _psql(
            restored_dsn,
            "SELECT count(*) FROM information_schema.tables WHERE table_schema='public';",
        )
        assert tables.returncode == 0 and int(tables.stdout.strip()) >= 10, (
            "restored DB missing app schema"
        )
        rev = _psql(restored_dsn, "SELECT version_num FROM alembic_version;")
        assert rev.returncode == 0 and rev.stdout.strip(), "alembic_version missing after restore"

        # 6. A corrupt dump must be rejected, not silently applied.
        _psql(admin, f"DROP DATABASE IF EXISTS {corrupt_db};", check=False)
        _psql(admin, f"CREATE DATABASE {corrupt_db};")
        bad = _run(["pg_restore", "-d", _sync(DSN, corrupt_db), str(corrupt)], check=False)
        assert bad.returncode != 0, "pg_restore accepted a corrupt dump"
    finally:
        _psql(admin, f"DROP DATABASE IF EXISTS {restore_db};", check=False)
        _psql(admin, f"DROP DATABASE IF EXISTS {corrupt_db};", check=False)
        _psql(src, f"DROP TABLE IF EXISTS {sentinel};", check=False)
        shutil.rmtree(tmp, ignore_errors=True)
