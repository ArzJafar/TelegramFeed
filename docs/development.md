# Development Guide

This guide covers developing TelegramFeed locally. It assumes a Linux/macOS shell with Python
3.11+, Node 22, and Docker Compose v2 (for containerized runs). The installer and production
deployment require Docker Engine and Docker Compose v2 to be installed beforehand; this document
does not install them.

## Repository layout

- `backend/` — FastAPI API, tgfeed web-sync/Telethon worker, Alembic, tests (`backend/tests`).
- `vendor/tgfeed/` — unmodified upstream tgfeed sidecar (git submodule, pinned commit).
- `frontend/` — Vue 3 + TypeScript + Vite + Tailwind app.
- `docs/` — architecture, audit, decisions, and phase documentation.
- `docker-compose.yml`, `Dockerfile`(s), `setup.sh`, and the `telegramfeed` management CLI.

After cloning, initialize the sidecar submodule: `git submodule update --init --recursive`. Never edit
files inside `vendor/tgfeed`; TelegramFeed integrates with it over its HTTP API only.

## Backend setup

```sh
cd backend
python3.11 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
pip install pytest pytest-asyncio httpx ruff aiosqlite pip-audit   # test/dev extras
```

Configure the database (either Docker Compose or a local PostgreSQL 16) and set `DATABASE_URL`
in `backend/.env` (or export it). Apply migrations:

```sh
alembic upgrade head
```

Run the API (from `backend/`):

```sh
uvicorn app.main:app --reload --port 8000
```

Run the worker separately (it owns the Telegram session):

```sh
python -m app.worker.main
```

The API and worker must share the same database and media/session volumes when run in Compose.

## Frontend setup

```sh
cd frontend
npm ci
npm run dev          # dev server; /api is proxied to the backend
```

Useful scripts:

- `npm run lint` — ESLint.
- `npm run typecheck` — `vue-tsc --noEmit`.
- `npm run test` — Vitest unit tests (typecheck + run).
- `npm run build` — production build (`dist/`).

## Tests and checks

Backend (set `TEST_DATABASE_URL` and `DATABASE_URL` to a PostgreSQL test database for real-PG
tests; the backup/restore test also needs `pg_dump`/`pg_restore`/`psql`). Offline tgfeed tests use
`backend/tests/fixtures/linuxor.xml` and mocked HTTP/CDN responses, so they do not require Docker
or network access:

```sh
cd backend
alembic upgrade head
pytest tests/ --ignore=tests/test_worker_lifecycle.py
pytest tests/test_worker_lifecycle.py
```

Frontend:

```sh
cd frontend
npm run test
```

Lint/format:

```sh
cd backend && ruff check && ruff format --check
cd frontend && npm run lint
```

## GreenCI (local CI reproduction)

Clone GreenCI outside this repository (for example `~/Tools/greenci`), install it per its README
(the project uses the npm launcher `@el4cteo/greenci` when Cargo is unavailable), and inspect the
GitHub Actions workflow before running:

```sh
greenci doctor
greenci list
greenci check
greenci run
greenci logs
greenci rerun
```

GreenCI is a local reproduction of GitHub Actions, not a guarantee of identical GitHub-hosted
execution (permissions, concurrency, environments, OIDC, some caching, and OS differences are
limited). A local pass does not replace GitHub Actions after a push.

## Database and migrations

- Use Alembic for all schema changes; add migrations rather than editing applied ones.
- Back up before schema changes that affect user-facing behavior.
- Never drop project volumes or run `docker compose down -v`/volume prune during normal work.

## Working with the existing branch

Develop on a dedicated branch (e.g. `feature/telegramfeed-next`). Do not work on `main`, do not
force-push, and do not rewrite history. Commit completed phases with Conventional Commits and push
only when explicitly authorized.