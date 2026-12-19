# TelegramFeed Backend

FastAPI + SQLAlchemy 2.x (async) + PostgreSQL + Alembic + Telethon.

## Layout

- `app/main.py` — FastAPI app, middleware (CSP/CORS), exception handlers, route registration.
- `app/api/v1/` — versioned REST endpoints (auth, channels, categories, feed, search, posts, media, sync, settings, health).
- `app/core/` — config (Pydantic), DB session, security (bcrypt, session tokens), exceptions, logging.
- `app/models/` — SQLAlchemy models (composite PK `(channel_id, message_id)` for posts).
- `app/schemas/` — Pydantic request/response models.
- `app/services/` — business logic (auth, feed, search, sync jobs, settings).
- `app/telegram/` — Telethon client wrapper, message normalizer, Persian text normalizer, sync logic.
- `app/worker/` — background worker that executes sync jobs (API enqueues jobs; worker runs Telethon).

## Requirements

- Python 3.11+
- PostgreSQL 16+
- Telegram API ID/Hash (from https://my.telegram.org/apps)

## Run

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example .env   # fill API_ID, API_HASH, SECRET_KEY, DATABASE_URL

# Migrate
alembic upgrade head

# API (or use Docker Compose)
uvicorn app.main:app --host 0.0.0.0 --port 8000

# Worker (separate process/container)
python -m app.worker.main
```

OpenAPI: http://localhost:8000/docs (development only).

## Configuration (env)

See `.env.example`. Key vars: `DATABASE_URL`, `API_ID`, `API_HASH`, `SESSION_PATH`, `MEDIA_ROOT`,
`SECRET_KEY`, `APP_BASE_PATH`, `PUBLIC_BASE_URL`, `TRUSTED_EMBED_ORIGINS`, `CORS_ORIGINS`,
`SYNC_INTERVAL_SECONDS`, `SYNC_HISTORY_LIMIT`, `MEDIA_ENABLED`, `MEDIA_MAX_SIZE_MB`.

## Tests

```bash
pip install pytest pytest-asyncio httpx aiosqlite ruff
ruff check .
pytest
```

Tests use an in-process SQLite fixture (no PostgreSQL/Telegram account required) and cover
normalization, auth, the full API flow, model constraints, and media path safety.
Alembic is validated in PostgreSQL offline mode (`alembic upgrade head --sql`).

## Notes

- Never commit `.env`, `*.session`, `media/`, or `data/`.
- The Telegram session file is stored under `SESSION_PATH` (volume in Docker), mode 600.
