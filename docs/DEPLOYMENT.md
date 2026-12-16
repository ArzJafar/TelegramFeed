# TelegramFeed — Deployment

## 1. Deployment Model

Docker Compose with three services:

- `api` — FastAPI backend (serves API + frontend static files).
- `worker` — background Telegram synchronization (Telethon).
- `db` — PostgreSQL.

No Redis, RabbitMQ, MinIO, or Elasticsearch is required. Media is stored on local disk. This keeps the system operable on a single Linux server.

## 2. Repository Deployment Files

| File | Purpose |
|------|---------|
| `docker-compose.yml` | Service definitions, volumes, health checks, restart policies |
| `Dockerfile` | Backend image (API + worker entrypoints) |
| `.dockerignore` | Files excluded from the image |
| `.env.example` | Configuration template (copy to `.env`) |
| `Makefile` | Common dev/ops commands |

## 3. docker-compose.yml (template)

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: ${POSTGRES_USER:-telegramfeed}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:-change_me}
      POSTGRES_DB: ${POSTGRES_DB:-telegramfeed}
    volumes:
      - telegramfeed_db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $${POSTGRES_USER} -d $${POSTGRES_DB}"]
      interval: 5s
      timeout: 5s
      retries: 5
    restart: unless-stopped

  migrate:
    image: postgres:16-alpine
    entrypoint: ["/bin/sh", "-c", "until pg_isready ...; do sleep 1; done && alembic upgrade head"]
    environment:
      PGHOST: db
      PGCONNECTION: postgresql+asyncpg://...
    depends_on:
      db:
        condition: service_healthy
    restart: "no"

  api:
    build:
      context: .
      dockerfile: backend/Dockerfile
    environment:
      DATABASE_URL: postgresql+asyncpg://${POSTGRES_USER}:${POSTGRES_PASSWORD}@db:5432/${POSTGRES_DB}
      API_ID: ${API_ID}
      API_HASH: ${API_HASH}
      SECRET_KEY: ${SECRET_KEY}
      APP_BASE_PATH: ${APP_BASE_PATH:-/}
      PUBLIC_BASE_URL: ${PUBLIC_BASE_URL}
      TRUSTED_EMBED_ORIGINS: ${TRUSTED_EMBED_ORIGINS}
      MEDIA_ROOT: /data/media
      SESSION_PATH: /data/session
    ports:
      - "${API_PORT:-8000}:8000"
    volumes:
      - telegramfeed_media:/data/media
      - telegramfeed_session:/data/session
    depends_on:
      db:
        condition: service_healthy
      migrate:
        condition: service_completed_successfully
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 5s
      retries: 3

  worker:
    build:
      context: .
      dockerfile: backend/Dockerfile
    entrypoint: ["python", "-m", "app.worker"]
    environment: (same as api)
    volumes:
      - telegramfeed_media:/data/media
      - telegramfeed_session:/data/session
    depends_on:
      db:
        condition: service_healthy
      migrate:
        condition: service_completed_successfully
    restart: unless-stopped

volumes:
  telegramfeed_db_data:
  telegramfeed_media:
  telegramfeed_session:
```

Notes:
- `api` and `worker` share the same image; different entrypoint.
- Only the worker holds the Telegram connection; API does not import Telethon.
- `migrate` runs Alembic before API/worker start.
- Persistent volumes: `telegramfeed_db_data`, `telegramfeed_media`, `telegramfeed_session`.

## 4. .env.example

```
# PostgreSQL
POSTGRES_USER=telegramfeed
POSTGRES_PASSWORD=change_me_in_production
POSTGRES_DB=telegramfeed
API_PORT=8000

# Telegram API (get from https://my.telegram.org/apps)
API_ID=
API_HASH=
SESSION_NAME=telegramfeed_session

# Application
SECRET_KEY=change_me_64_random_chars
APP_BASE_PATH=/
PUBLIC_BASE_URL=http://localhost:8000
TRUSTED_EMBED_ORIGINS=

# Media policy
MEDIA_ENABLED=true
MEDIA_MAX_SIZE_MB=50
MEDIA_RETENTION_DAYS=

# Sync
SYNC_INTERVAL_SECONDS=300
SYNC_HISTORY_LIMIT=200

# Security
ENVIRONMENT=development   # or production
SESSION_COOKIE_SAMESITE=Lax  # Lax | None
```

## 5. First-Time Setup

1. `git clone git@github.com:ArzJafar/TelegramFeed.git`
2. `cd TelegramFeed`
3. `cp .env.example .env` and fill `API_ID`, `API_HASH`, `SECRET_KEY`, `POSTGRES_PASSWORD`.
4. Obtain Telegram API credentials at https://my.telegram.org/apps (API ID + API Hash).
5. `docker compose up -d --build`
6. Open `http://localhost:8000` (or `PUBLIC_BASE_URL`).
7. First visit: `/auth/setup` creates the administrator account.
8. Log in, then add a Telegram channel (username or `t.me/...` URL).
9. Trigger sync; the worker authenticates to Telegram (phone code + optional 2FA) on first run and stores the session in the `telegramfeed_session` volume.

**Telegram authentication:** The first worker start needs an interactive verification code sent to the phone number associated with the API account, plus optional 2FA password. This is a one-time interactive step; afterwards the session file persists.

## 6. Reverse Proxy (Nginx / Traefik)

TelegramFeed runs behind a reverse proxy for TLS and subpath deployment:

- Terminate TLS at the proxy; forward `X-Forwarded-Proto`/`X-Forwarded-Host`.
- Set `APP_BASE_PATH` for subpath (e.g. `/news/`); the frontend and API respect it.
- Proxy sets `SameSite=None; Secure` cookies when embedding cross-site over HTTPS.
- CSP `frame-ancestors` includes the embedding origin(s) from `TRUSTED_EMBED_ORIGINS`.

## 7. Backups & Restore

Backup: `pg_dump` of the database + `telegramfeed_media` volume + `telegramfeed_session` volume + `.env`.
Restore: recreate containers, restore DB dump, restore volumes, re-run migrations.

The session file is a secret — backups must be access-restricted and encrypted if stored off-host.

Verified: `pg_dump -Fc` → `pg_restore` into a fresh database restores all schema tables and the
Alembic version (see `backup-restore` CI job). Example:

```bash
docker compose exec db pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc -f /tmp/backup.dump
docker compose cp db:/tmp/backup.dump ./backup.dump
# restore:
docker compose exec -T db pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists < backup.dump
```

## 7b. Worker lifecycle & recovery

The `worker` container polls the `sync_jobs` table for pending jobs and executes them with Telethon.
- Jobs move `pending -> running -> ok|failed` with timestamps and an error message.
- If the worker restarts, pending jobs remain in the queue and are picked up on the next start
  (no job is lost); a `reconcile` job covers missed messages.
- The API never holds the Telegram connection; only the worker does, so multiple API replicas are safe.
- See `tests/test_worker_lifecycle.py` (job processing + restart resume) and the CI job that runs it
  against a real PostgreSQL service.

## 8. Upgrade Procedure

1. `git pull` (new image tag).
2. `docker compose pull` / rebuild.
3. Migrations run automatically via the `migrate` service on startup (or `alembic upgrade head`).
4. `docker compose up -d`.
5. Verify `/health` and `/health/ready`.

## 9. Non-Root & Resource Limits

- API and worker containers run as a non-root user (UID/GID mapped from host).
- Media and session directories owned by that user.
- Optional `mem_limit` and `cpus` in compose for production.

## 10. Logging

- Structured JSON logs to stdout (Docker-friendly).
- No credentials, tokens, phone numbers, or session data logged.
- Sync errors and FloodWait events logged at warning/error with channel context.
