#!/bin/sh
# Wait for PostgreSQL to accept connections, then run the given command
# (typically: alembic upgrade head). Self-retrying so it works with any
# Compose implementation, not just ones honoring depends_on service_healthy.
#
# Environment overrides:
#   WAIT_TIMEOUT    max seconds to wait (default: 120)
#   WAIT_INTERVAL   seconds between attempts (default: 2)
#   CONNECT_TIMEOUT seconds for each connection attempt (default: 5)
set -e

WAIT_TIMEOUT="${WAIT_TIMEOUT:-120}"
WAIT_INTERVAL="${WAIT_INTERVAL:-2}"
CONNECT_TIMEOUT="${CONNECT_TIMEOUT:-5}"

DATABASE_URL="${DATABASE_URL:-}"

if [ -z "$DATABASE_URL" ]; then
  echo "ERROR: DATABASE_URL is not set." >&2
  exit 1
fi

# Verify asyncpg is available before entering the wait loop.
python -c "import asyncpg" 2>/dev/null || {
  echo "ERROR: asyncpg Python package is not installed." >&2
  exit 1
}

elapsed=0
while [ "$elapsed" -lt "$WAIT_TIMEOUT" ]; do
  if python - "$DATABASE_URL" "$CONNECT_TIMEOUT" <<'PYEOF' 2>/dev/null
import asyncio
import sys

import asyncpg

database_url = sys.argv[1]
connect_timeout = float(sys.argv[2])

# Convert SQLAlchemy asyncpg URL to asyncpg-native URL.
# postgresql+asyncpg://user:pass@host:port/db -> postgresql://user:pass@host:port/db
if database_url.startswith("postgresql+asyncpg://"):
    database_url = "postgresql://" + database_url[len("postgresql+asyncpg://"):]

async def check():
    conn = None
    try:
        conn = await asyncio.wait_for(
            asyncpg.connect(database_url, timeout=connect_timeout),
            timeout=connect_timeout,
        )
        await conn.execute("SELECT 1")
        return True
    except Exception as exc:
        # Sanitized diagnostic: never print the full URL (may contain password).
        print("connection check failed: %s" % type(exc).__name__, file=sys.stderr)
        return False
    finally:
        if conn is not None:
            try:
                await conn.close()
            except Exception:
                pass

try:
    ok = asyncio.run(check())
    sys.exit(0 if ok else 1)
except SystemExit as exc:
    sys.exit(exc.code)
except Exception as exc:
    print("check error: %s" % type(exc).__name__, file=sys.stderr)
    sys.exit(1)
PYEOF
  then
    echo "PostgreSQL is ready."
    exec "$@"
  fi
  echo "waiting for postgres..."
  sleep "$WAIT_INTERVAL"
  elapsed=$((elapsed + WAIT_INTERVAL))
done

echo "PostgreSQL did not become ready in time (waited ${WAIT_TIMEOUT}s)." >&2
exit 1
