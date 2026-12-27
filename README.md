# TelegramFeed

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-blue.svg)](https://fastapi.tiangolo.com/)
[![Vue 3](https://img.shields.io/badge/Vue-3-green?logo=vue.js)](https://vuejs.org/)
[![PostgreSQL 16](https://img.shields.io/badge/PostgreSQL-16-blue?logo=postgresql)](https://www.postgresql.org/)
[![Docker Compose](https://img.shields.io/badge/Docker-Compose-blue?logo=docker)](https://docs.docker.com/compose/)
[![Telethon](https://img.shields.io/badge/Telethon-1.40-purple.svg)](https://telethon.dev/)
[![release: v1](https://img.shields.io/badge/release-v1-green.svg)](https://github.com/ArzJafar/TelegramFeed/releases/tag/v1)

A self-hosted public Telegram channel feed and aggregation application. Collects posts from public
Telegram channels, stores and organizes them, and presents them in a searchable web interface — so
you can follow many Telegram channels without opening Telegram itself.

TelegramFeed is intended for individuals and internal organizations that want a self-hosted,
Docker-deployed feed aggregator. The current stable release is **v1**; main tracks post-v1
development. See the [License](#18-license) section for licensing details.

---

## Badges

| Badge | Meaning |
|-------|---------|
| License: MIT | MIT License |
| Python 3.11+ | Backend runtime |
| FastAPI | Backend web framework |
| Vue 3 | Frontend framework |
| PostgreSQL 16 | Database |
| Docker Compose | Supported deployment runtime |
| Telethon | Telegram client library |
| release: v1 | Current stable tag |

---

## Table of contents

1. [Project introduction](#1-project-introduction)
2. [Badges](#badges)
3. [Features](#3-features)
4. [Technology stack](#4-technology-stack)
5. [Prerequisites](#5-prerequisites)
6. [Quick Start](#6-quick-start)
7. [Configuration](#7-configuration)
8. [Management commands](#8-management-commands)
9. [API documentation](#9-api-documentation)
10. [Enterprise embedding](#10-enterprise-embedding)
11. [Data persistence and backups](#11-data-persistence-and-backups)
12. [Development](#12-development)
13. [Testing](#13-testing)
14. [Troubleshooting](#14-troubleshooting)
15. [Security](#15-security)
16. [Contributing](#16-contributing)
17. [License](#17-license)
18. [Acknowledgements](#18-acknowledgements)
19. [Repository](#19-repository)

---

## 1. Project introduction

TelegramFeed is a self-hosted public Telegram channel feed and aggregation application. It collects
posts from public Telegram channels (by username, `t.me/`, or `t.me/s/` links), stores and organizes
them in a PostgreSQL database, and presents them through a clean, searchable web interface.

### Intended use

- **Individuals:** Follow many public Telegram channels from a single feed without opening the
  Telegram app.
- **Internal organizations:** Deploy inside company infrastructure as an internal news/feed
  aggregator. Supports iframe embedding via `TRUSTED_EMBED_ORIGINS` for embedding in internal
  portals (see [Enterprise embedding](#10-enterprise-embedding)).

### Interface

The web interface is a dark-themed, responsive single-page application built with Vue 3. It
supports English (LTR) and Persian (RTL) layouts.

### Release status

Current stable release: **v1** (tagged `v1`). Main contains post-v1 fixes and refactors; see
the GitHub repository for the latest commit.

---

## 3. Features

Implemented features (verified against the source code):

- **Public Telegram channel management** — add public channels by username, `t.me/`, or `t.me/s/`
  links without any Telegram account or `API_ID`/`API_HASH`. The worker reads them through the
  bundled **tgfeed** sidecar (public web preview) and downloads post photos locally.
- **Private channel support (optional)** — private/invite links can still be followed through
  Telethon/MTProto after configuring Telegram credentials in the optional Setup Wizard.
- **Channel organization** — categories with names and slugs; channels can be assigned to a category.
- **Message synchronization** — background worker polls channels. Public channels use tgfeed
  (same newest ~20 posts per sync, galleries/albums preserved, server-side HTML sanitization,
  idempotent upserts, photo retry on next sync). MTProto channels continue to use Telethon with
  history backfill, edit detection, FloodWait handling, and media recovery.
- **Message search** — full-text search over normalized content (including Persian), with pagination
  and filters (channel, category, date range, read/unread, bookmarked).
- **Media support** — media files are downloaded and stored locally; served with validated MIME types
  and path-traversal protection; size limits enforced. Historical media recovery is **automatic and
  resumable**: on startup and periodically, the API/worker discover posts that have `media_type` but
  no `media_file_id`, enqueue backfill jobs, download the original media via the existing Telethon
  session, store it under the media root, and link it to the post — without resetting sync cursors or
  re-syncing channels. Progress is visible via `GET /api/v1/media/backfill/status`, `GET
  /api/v1/media/backfill/jobs`, and a recovery status card in the feed shell (`POST
  /api/v1/media/backfill` remains available for manual admin-triggered recovery).
- **Bookmarks** — bookmark and unbookmark individual posts.
- **Read/unread state** — mark posts as read or unread; persisted per user.
- **Telegram authentication (optional, private channels only)** — web-based Setup Wizard (API
  ID/Hash, phone, verification code, optional 2FA) plus interactive terminal login
  (`telegramfeed telegram connect`). Public channels do not require this.
- **Administrator management** — first-admin creation (guarded: only allowed when no users exist),
  login/logout, password reset.
- **Web-based setup** — `/telegram-setup` wizard in the browser after administrator login.
- **Docker deployment** — single `docker compose` stack: tgfeed sidecar + API + worker + PostgreSQL;
  one installer command (`./setup.sh`).
- **API** — FastAPI backend at `/api/v1` with health, auth, channels, categories, feed, search,
  posts, media, sync, settings, and Telegram endpoints; OpenAPI docs at `/docs` (disabled in
  production).
- **Enterprise embedding** — configurable `TRUSTED_EMBED_ORIGINS` allowlist; CSP `frame-ancestors`
  mirrors trusted origins; framing denied by default.

### Planned (not yet implemented)

- Multi-user roles beyond admin/reader
- Email-based password recovery
- End-to-end encrypted backups

---

## 4. Technology stack

| Layer | Technology | Version | Purpose |
|-------|-----------|---------|---------|
| Backend language | Python | 3.11+ | Application runtime |
| Backend framework | FastAPI | 0.115 | Web API and frontend serving |
| ASGI server | uvicorn | 0.32 | Production server |
| Database | PostgreSQL | 16 | Primary data store |
| Database driver | asyncpg | 0.29 | Async PostgreSQL driver |
| ORM | SQLAlchemy | 2.0 | Async ORM and models |
| Migrations | Alembic | 1.13 | Schema migrations |
| Telegram client | Telethon | 1.40 | Optional MTProto client for private channels/login |
| Public channel reader | tgfeed (vendored submodule) | v1.2.6 | Internal RSS sidecar for public web preview |
| Password hashing | bcrypt | 4.1 | Password storage |
| Frontend framework | Vue | 3.5 | Single-page application |
| Frontend language | TypeScript | 5.6 | Typed frontend |
| Build tooling | Vite | 5.4 | Frontend build/dev server |
| Styling | Tailwind CSS | 3.4 | Utility-first CSS |
| State management | Pinia | 2.1 | Client-side state |
| Routing | Vue Router | 4.4 | Client-side routing |
| Container platform | Docker | Engine + Compose v2 | Deployment |
| Linting (backend) | ruff | 0.8 | Python lint/format |
| Linting (frontend) | eslint | 8.57 | TypeScript/Vue lint |
| Testing (backend) | pytest | 8.0 | Backend tests |

---

## 5. Prerequisites

For the initial release, Docker Engine and Docker Compose are prerequisites. Users must install them
themselves using the official documentation; `setup.sh` does **not** install Docker.

- **Git**
- **Docker Engine** — https://docs.docker.com/engine/install/
- **Docker Compose v2** (the `docker compose` plugin) — https://docs.docker.com/compose/install/
- A supported Linux environment (Ubuntu, Debian, Fedora, RHEL, or similar)
- Sufficient disk space (5 GB+ recommended) and RAM (1 GB+ recommended for the API, worker, and
  PostgreSQL containers)

Your user must be able to access the Docker daemon (e.g. be a member of the `docker` group):

https://docs.docker.com/engine/install/linux-postinstall/

---

## 6. Quick Start

The installer generates a mode-`600` `.env` automatically, so you never need to edit secret files.

```bash
git clone --recurse-submodules https://github.com/ArzJafar/TelegramFeed.git
cd TelegramFeed
chmod +x setup.sh telegramfeed
./setup.sh
```

If you already cloned without submodules, initialize the vendored tgfeed sidecar before building:

```bash
git submodule update --init --recursive
```

### What the installer does automatically

1. Checks prerequisites (OS/arch, Docker CLI, Docker daemon, Docker Compose v2, Docker access
   permissions, utilities, disk space, ports, Compose validity) and initializes the `vendor/tgfeed`
   git submodule if needed.
2. Generates `.env` with strong random secrets (permissions `600`) — secrets are never printed and
   `.env` is never committed. `API_ID`/`API_HASH` may stay empty for public channels.
3. Builds the application and tgfeed images (BuildKit is used by tgfeed's Dockerfile).
4. Starts PostgreSQL, waits for readiness, and applies database migrations.
5. Starts tgfeed, API, and Worker, verifies tgfeed on its internal port and waits for API readiness.
6. Prints the application URL, optional Telegram Setup Wizard URL, and management instructions.

### First-time setup through the web interface

After `./setup.sh` completes:

1. Open `http://localhost:8000` (port is `API_PORT` in `.env`, default `8000`). On a fresh
   installation it opens the setup wizard at `/setup`.
2. Create the administrator account in the browser (or run `./telegramfeed admin create`).
3. Log in, open **Channels**, and add a public channel such as `@linuxor` or
   `https://t.me/linuxor`. No Telegram credentials are needed. Wait for the worker sync to finish;
   the feed then shows posts and locally stored photos/albums.
4. **Optional — private channels only:** open `http://localhost:8000/telegram-setup`, enter your
   Telegram API ID and API Hash (from https://my.telegram.org/apps), then phone number and
   verification code (plus 2FA password if required). Private/invite links still use Telethon.

API credentials are saved in the application database / `.env` (mode `600`) and are never shown in
logs, API responses, or browser storage. The administrator setup endpoint is guarded: once a user
exists, it returns 403, so an initialized installation cannot be taken over through the setup
endpoint.

The API binds only to the published compose port (`8000` by default). PostgreSQL and the tgfeed
sidecar are **not** exposed to the host or the LAN; tgfeed's port `8080` is internal to the Compose
network only.

---

## 7. Configuration

`.env` is generated automatically by `./setup.sh` and should **not** be committed to Git. It is read
by Docker Compose for interpolation and by the application at runtime.

| Variable | Purpose | Required | Default | Security notes |
|----------|---------|----------|---------|----------------|
| `POSTGRES_USER` | PostgreSQL username | yes | `telegramfeed` | — |
| `POSTGRES_PASSWORD` | PostgreSQL password | yes | generated | Treat as a secret |
| `POSTGRES_DB` | PostgreSQL database name | yes | `telegramfeed` | — |
| `API_PORT` | Host port for the API | no | `8000` | — |
| `API_ID` | Telegram API ID (my.telegram.org) | no | (empty) | Optional; only needed for private MTProto channels |
| `API_HASH` | Telegram API Hash (my.telegram.org) | no | (empty) | Optional; only needed for private MTProto channels; never logged |
| `SESSION_NAME` | Telethon session name | no | `telegramfeed_session` | — |
| `SECRET_KEY` | Session signing key | yes | generated | Treat as a secret; 64+ chars |
| `DATABASE_URL` | SQLAlchemy asyncpg URL | yes | generated | Contains password; URL-encoded |
| `APP_BASE_PATH` | Base path for subpath deployments | no | `/` | — |
| `PUBLIC_BASE_URL` | Public base URL of the API | no | `http://localhost:8000` | — |
| `TRUSTED_EMBED_ORIGINS` | Comma-separated iframe embed origins | no | (empty) | Deny framing by default |
| `CORS_ORIGINS` | Comma-separated allowed CORS origins | no | (none) | No wildcard with credentials |
| `ENVIRONMENT` | `development` or `production` | no | `development` | Affects cookie Secure flag |
| `SESSION_COOKIE_SAMESITE` | Cookie SameSite attribute | no | `Lax` | `Lax` or `None` |
| `MEDIA_ENABLED` | Enable media download/serving | no | `true` | — |
| `MEDIA_MAX_SIZE_MB` | Max media file size in MB | no | `50` | — |
| `MEDIA_ROOT` | Media storage path in container | no | `/data/media` | — |
| `SESSION_PATH` | Telegram session path in container | no | `/data/session` | — |
| `SYNC_INTERVAL_SECONDS` | Auto-sync interval in seconds | no | `300` | — |
| `SYNC_HISTORY_LIMIT` | Max messages per channel per MTProto sync | no | `200` | Not used by public web channels |
| `TGFEED_URL` | Internal tgfeed service URL | no | `http://tgfeed:8080` | Never publish tgfeed to the host; do not use host `127.0.0.1` |
| `HTTPS_PROXY` | Proxy for tgfeed (`t.me`) and worker CDN photo downloads | no | (empty) | Optional; if the proxy runs on the host use `host.docker.internal` (or the host gateway IP), **not** `127.0.0.1` |

Database passwords are URL-encoded in `DATABASE_URL` so special characters are handled safely.
Never print or commit `.env` values.

### Public channels through tgfeed (architecture and known limits)

Public channels (`channels.source = "web"`) are fetched from the unmodified vendored **tgfeed**
sidecar at `GET {TGFEED_URL}/telegram/channel/{username}?format=rss&cache_ttl=0`. The sidecar is built
from `./vendor/tgfeed` and pinned as a git submodule; TelegramFeed never patches files inside it.
The RSS response is parsed with `defusedxml`, HTML is allow-list sanitized on the server before
storage, album photos are downloaded from Telegram CDN hosts into `MEDIA_ROOT` (no hotlinking, CSP
`img-src 'self'`), and stored under deterministic `web:{channel}:{message}:{position}` media IDs.
Failed photo downloads keep the post and are retried on the next sync; existing posts are upserted
by `(channel_id, message_id)` without resetting read/bookmark state.

Known limits of the public web preview (tgfeed returns only the newest page of posts):

- **~20 newest posts per request; no pagination.** History starts with the newest ~20 posts and
  grows as new posts arrive. `sync_history_limit` does not apply to web channels.
- **Possible gaps after downtime or a busy period.** If a fetch contains no message ID at or below
  the stored `synced_message_id`, the worker logs a `possible gap` warning; it cannot fetch the
  missed page through tgfeed's current API.
- **No historical media backfill for web channels.** The Telegram media backfill service skips
  `source = "web"`; missing web photos retry automatically during the next web sync.
- **Private channels are not available** through tgfeed; use the optional Telethon/MTProto path.

A small upstream improvement in a tgfeed fork (not done here, since tgfeed is kept unmodified) would
be a `before=` query parameter: add the before-message-id to tgfeed's scraper URL/request parameters
for the web preview page, include it in the channel cache key, and expose it from the REST
endpoint; TelegramFeed could then page backward through older web-preview messages and close gaps.

---

## 8. Management commands

Use `./telegramfeed` to manage the running stack. All commands preserve data unless `--purge` is
explicitly requested.

| Command | Description |
|---------|-------------|
| `./telegramfeed start` | Start all services (applies migrations if needed) |
| `./telegramfeed stop` | Stop all services (data preserved) |
| `./telegramfeed restart` | Restart services; recreates containers to apply changed `.env` |
| `./telegramfeed status` | Show version, containers, API health, DB, migration revision, Telegram state |
| `./telegramfeed logs [service]` | Show recent logs (api, worker, tgfeed, db, migrate) |
| `./telegramfeed doctor` | Run diagnostics (Docker, Compose, `.env`, health, DB, migration, volumes, ports) |
| `./telegramfeed update` | Initialize submodule if needed, rebuild images (incl. tgfeed), apply migrations, recreate tgfeed/API/Worker; volumes preserved |
| `./telegramfeed backup [file]` | Create encrypted-restricted backup (DB + media + session + config; mode 600) |
| `./telegramfeed restore <file>` | Restore from backup (requires `YES` confirmation; safety backup created) |
| `./telegramfeed telegram setup` | Save Telegram API ID/Hash to `.env` |
| `./telegramfeed telegram connect` | Interactive Telegram login (phone + code + 2FA) |
| `./telegramfeed telegram status` | Show Telegram session files |
| `./telegramfeed admin create` | Create the administrator account |
| `./telegramfeed admin reset-password` | Reset an administrator password |
| `./telegramfeed setup` | Re-run the installer (preserves `.env` and data) |
| `./telegramfeed uninstall` | Remove containers/network (data preserved) |
| `./telegramfeed uninstall --purge` | Remove containers/network and permanently delete data (requires `DELETE` confirmation) |

Restore, Telegram setup, admin management, and uninstall are destructive or sensitive operations and
require explicit confirmation.

---

## 9. API documentation

The FastAPI backend serves the API under the base path **`/api/v1/`** (configurable via
`APP_BASE_PATH` for subpath deployments).

| Endpoint group | Path | Auth | Purpose |
|----------------|------|------|---------|
| Health | `/api/v1/health` | none | Liveness probe |
| Health | `/api/v1/health/ready` | none | Readiness probe (database reachable) |
| Auth status | `/api/v1/auth/status` | none | Whether first-time admin setup is still required |
| Auth setup | `/api/v1/auth/setup` | none (guarded) | First-time admin creation (403 after a user exists) |
| Auth login | `/api/v1/auth/login` | none | Create session cookie |
| Auth logout | `/api/v1/auth/logout` | session | Destroy session |
| Auth me | `/api/v1/auth/me` | session | Current user |
| Channels | `/api/v1/channels` | session | List/create/update/delete channels |
| Categories | `/api/v1/categories` | session | List/create/update/delete categories |
| Feed | `/api/v1/feed` | session | Paginated unified feed |
| Search | `/api/v1/search` | session | Full-text search posts |
| Posts | `/api/v1/posts/read`, `/api/v1/posts/bookmark` | session | Mark read/unread, bookmark/unbookmark |
| Media | `/api/v1/media/{file_id}` | session | Serve stored media |
| Media backfill | `/api/v1/media/backfill`, `/api/v1/media/backfill/status`, `/api/v1/media/backfill/jobs` | session (admin) | Discover, run, and inspect historical media recovery |
| Sync | `/api/v1/sync/status`, `/api/v1/sync/reconcile` | session (admin) | Sync overview, trigger reconciliation |
| Settings | `/api/v1/settings` | session (admin) | List/update application settings |
| Telegram | `/api/v1/telegram/{status,setup,connect/*,disconnect}` | session (admin) | Telegram Setup Wizard API |

### Authentication

Sessions are server-side, HttpOnly cookies (`SameSite=Lax`; `Secure` in production). The setup
endpoint (`/api/v1/auth/setup`) is allowed only when no users exist; afterwards it returns `403 Forbidden`.

### OpenAPI / Swagger

OpenAPI documentation is available at `/docs` when `ENVIRONMENT` is not `production`; it is disabled
in production. No endpoint returns API Hash, session strings, phone numbers, or auth codes.

---

## 10. Enterprise embedding

TelegramFeed can be embedded inside internal company software via iframe. Embedding is controlled by
`TRUSTED_EMBED_ORIGINS` (a comma-separated list of origins).

### Default behavior (secure)

Framing is **denied by default**:
- CSP `frame-ancestors 'none'`
- `X-Frame-Options: DENY`

### Trusted origins

Set `TRUSTED_EMBED_ORIGINS` in `.env` to allow explicitly trusted origins:

```
TRUSTED_EMBED_ORIGINS=https://intranet.example.com,https://portal.example.com
```

When trusted origins are configured:
- CSP `frame-ancestors` includes the listed origins (e.g. `frame-ancestors 'self' https://intranet.example.com`)
- `X-Frame-Options` is omitted so CSP governs framing (no contradiction)
- HTTPS is required for cross-site iframe embedding; set `SESSION_COOKIE_SAMESITE=None` and serve
  over HTTPS with a reverse proxy that forwards `X-Forwarded-Proto`

Do **not** use wildcard origins (`*`) in production. Authentication is still required inside the
iframe; the embedding application is responsible for sign-in or a same-origin proxy. Third-party
cookie restrictions (Safari ITP, Chrome) may apply to cross-site iframes.

### Safe example

```env
TRUSTED_EMBED_ORIGINS=https://intranet.company.com
SESSION_COOKIE_SAMESITE=Lax
ENVIRONMENT=production
PUBLIC_BASE_URL=https://feed.company.com
```

---

## 11. Data persistence and backups

### Docker volumes

| Volume | Mounted at | Contents |
|--------|-----------|----------|
| `telegramfeed_db_data` | `/var/lib/postgresql/data` | PostgreSQL database |
| `telegramfeed_media` | `/data/media` | Downloaded media files |
| `telegramfeed_session` | `/data/session` | Telethon session file (secret) |

These volumes persist across container recreation and updates. **Do not delete them** unless you
intend to lose the database, media, and Telegram session.

### Backups

`./telegramfeed backup` creates a mode-`600` archive containing:
- PostgreSQL database (consistent `pg_dump -Fc`)
- Media files
- Telegram session directory (SQLite session + WAL)
- `.env` configuration

Backups contain secrets (including the Telegram session file) and must be treated as secrets.

### Restore

`./telegramfeed restore <file>` restores database, media, session, and configuration. It requires an
explicit `YES` confirmation, creates a safety backup first, stops services that could modify data,
keeps PostgreSQL available for the database restore, and verifies readiness before reporting success.
The original backup archive is never deleted.

### Updates vs destructive uninstall

- `./telegramfeed update` — rebuilds images and applies migrations; **volumes are preserved**.
- `./telegramfeed uninstall` — removes containers and network; **data is preserved**.
- `./telegramfeed uninstall --purge` — **permanently deletes** the database, media, and session
  (requires `DELETE` confirmation).

---

## 12. Development

### Backend

Clone with submodules (or run `git submodule update --init --recursive` once) before building the
Docker stack; backend unit tests themselves run offline and do not need the sidecar running.

```bash
cd backend
# Create a virtual environment and install dependencies
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e ".[dev]"

# Run tests
pytest

# Run lint and format check
ruff check
ruff format --check
```

Backend tests run against SQLite (no PostgreSQL required) and cover health/readiness, CSP, API
flows, models, message normalization, media path safety, tgfeed RSS parsing (including the real
`linuxor.xml` sample), sanitization, web sync idempotency/retries, and photo download security.

### Frontend

```bash
cd frontend
npm ci

# Type check
npm run typecheck

# Lint
npm run lint

# Production build
npm run build

# Preview the production build
npm run preview

# Run the dev server (http://localhost:5173)
npm run dev
```

### Running the frontend in development

Run the backend and the frontend dev server as two processes:

```bash
# terminal 1 — backend API on :8000
cd backend && uvicorn app.main:app --reload --port 8000

# terminal 2 — frontend dev server on :5173
cd frontend && npm run dev
```

The Vite dev server proxies `/api` to `http://localhost:8000`, so the browser only ever
talks to `http://localhost:5173` (same origin, no CORS or cookie issues). The proxy is
dev-only and lives in `frontend/vite.config.ts`.

### Development vs. production

- **Development:** two origins — frontend `http://localhost:5173` (Vite dev, with the
  `/api` proxy) and backend `http://localhost:8000` (Uvicorn). Hot reload and source maps.
- **Production:** a single origin — one URL (e.g. `http://localhost:8000`) where FastAPI
  serves the built SPA, `/assets/*`, and `/api/v1/*` together. The Docker image is
  multi-stage: it builds the Vue frontend and ships `dist` inside the API container, so
  there is no separate frontend server or proxy in production. Deep SPA routes (e.g.
  `/channels`) fall back to `index.html`; unknown `/api/v1/*` paths return JSON 404
  (not the SPA shell).

### Full stack (Docker)

```bash
docker compose up -d --build
```

The backend Dockerfile is multi-stage: it builds the Vue frontend and serves the static `dist`
from the same API container. The `tgfeed` service is built from `./vendor/tgfeed` and stays internal
to the Compose network (no published port).

---

## 13. Testing

### Backend

Clone with submodules (or run `git submodule update --init --recursive` once) before building the
Docker stack; backend unit tests themselves run offline and do not need the sidecar running.

```bash
cd backend
pytest
```

Covers health/readiness, iframe/CSP headers, auth flows (setup → login → me → 403 on re-setup),
channel/category/feed/search/post CRUD, models, Persian message normalization, and media path
safety. Runs on SQLite; no PostgreSQL server required.

### Frontend

```bash
cd frontend
npm run typecheck   # vue-tsc --noEmit
npm run lint        # eslint
npm run build       # production build (includes typecheck)
```

The frontend `test` script runs `vue-tsc --noEmit` (type checking as the test gate).

### Lint (all)

```bash
cd backend && ruff check && ruff format --check
cd ../frontend && npm run lint
```

---

## 14. Troubleshooting

| Problem | Likely cause | Fix |
|---------|-------------|-----|
| Docker daemon unavailable | Docker not running | Start Docker: `sudo systemctl start docker` |
| Docker permission error | User not in `docker` group | https://docs.docker.com/engine/install/linux-postinstall/ |
| Port 8000 in use | Another service on `API_PORT` | Free the port or change `API_PORT` in `.env` then `./telegramfeed restart` |
| Database not ready | PostgreSQL still starting | `./telegramfeed logs db`; wait and retry |
| Migration failed | Schema conflict | `./telegramfeed doctor`; restore from backup if needed |
| API not ready | API container failing | `./telegramfeed logs api` |
| Public channel shows sync error | tgfeed outage, upstream t.me failure, invalid/private username, or empty feed | Check `./telegramfeed logs tgfeed` and `./telegramfeed logs worker`; verify the username; errors recover automatically on a later sync |
| Public channel has only newest ~20 posts | tgfeed web preview has no pagination | Expected limit; older posts become available as new sync windows arrive |
| tgfeed container not built / submodule missing | Repo cloned without submodules | `git submodule update --init --recursive`, then `./telegramfeed update` |
| tgfeed cannot reach t.me through a host proxy | Proxy configured as `127.0.0.1` inside a container | Set `HTTPS_PROXY` to a reachable host (e.g. `http://host.docker.internal:PORT`), not `127.0.0.1`, then `./telegramfeed restart` |
| Private channel not authorized | Optional `API_ID`/`API_HASH` or login missing | `./telegramfeed telegram setup` then `./telegramfeed telegram connect` (public channels do not need this) |
| Worker sync errors | Telegram rate limit (FloodWait) or tgfeed error | Wait; worker retries with backoff; check `./telegramfeed logs worker` |
| Media not rendering | Historical posts lack media links; run backfill | `POST /api/v1/media/backfill`; check `GET /api/v1/media/backfill/status` |
| Missing media file | Download failed or file removed | `GET /api/v1/media/{file_id}` returns 404; retry backfill for `failed`/`retry_scheduled` jobs |
| Missing session file | First run or session deleted | `./telegramfeed telegram connect` |
| Backup/restore failure | Missing archive component | `./telegramfeed doctor`; use the safety backup created before restore |
| `.env` not found | Running outside project root | Run from the TelegramFeed directory containing `docker-compose.yml` |

Run `./telegramfeed doctor` for a full diagnostic report that never prints secret values.

---

## 15. Security

- **Secret handling:** `.env` is generated automatically (mode `600`), never committed, never printed.
  Database passwords and `SECRET_KEY` are strong random values.
- **`.env` protection:** Keep `.env` mode `600`; backups containing `.env` are also secrets.
- **Telegram session protection:** Session file stored in a Docker volume (mode `600`), never
  committed, never exposed to the frontend. API and worker share a single session architecture so
  they cannot concurrently misuse the same Telethon SQLite session.
- **Administrator account security:** First-admin setup is guarded (403 once a user exists).
  Passwords hashed with bcrypt (8–128 characters).
- **HTTPS recommendations:** Use a reverse proxy (Nginx/Traefik) to terminate TLS; forward
  `X-Forwarded-Proto`/`X-Forwarded-Host`. Set `SESSION_COOKIE_SAMESITE=None` only over HTTPS.
- **Trusted origins:** `TRUSTED_EMBED_ORIGINS` allowlist; no wildcards in production; CSP
  `frame-ancestors` mirrors it; `X-Frame-Options` omitted when trusted origins are configured.
- **Backup security:** Archives are mode `600` and contain secrets; store off-host with access
  restrictions; verify restore quarterly.
- **Logging:** Structured logs; never log credentials, tokens, phone numbers, session data, or auth
  codes. OpenAPI docs disabled in production.
- **tgfeed isolation:** The tgfeed sidecar is internal-only (no published host port). Web photo
  downloads allow only HTTPS Telegram CDN hosts, re-validate redirects, enforce the media size
  limit while streaming, and verify image magic bytes. Post HTML is sanitized server-side with a
  small allowlist before storage and rendered with an additional client-side allowlist.

---

## 16. Contributing

1. Fork the repository and create a feature branch from `main`.
2. Implement your change, following the coding conventions below.
3. Add or update tests for the change.
4. Run lint, type checks, and tests locally.
5. Open a pull request against `main` with a clear description.
6. Keep `main` stable — do not force-push or rewrite shared history.

### Coding conventions

- **Backend (Python):** type hints, PEP 8 naming, small focused modules, ruff lint + format,
  docstrings on public functions, Alembic migrations for schema changes.
- **Frontend (TypeScript/Vue):** strict TypeScript, Vue 3 Composition API, Tailwind CSS, typed
  component props, composables for business logic.
- **Commits:** Conventional Commits (`feat:`, `fix:`, `docs:`, `chore:`, `test:`, `refactor:`).
- **Documentation:** keep `docs/` in sync with any API, schema, or architecture change.
- **Security:** never commit secrets, credentials, Telegram session files, `.env`, or local data.

### Pull requests

- Link to the related issue or milestone.
- Include test coverage for new behavior.
- Update documentation if behavior, API, or schema changes.
- A maintainer will review; CI must be green before merge.

---

## 17. License

MIT License.

Copyright (c) 2026 Arz Jafar

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and
associated documentation files (the "Software"), to deal in the Software without restriction,
including without limitation the rights to use, copy, modify, merge, publish, distribute,
sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial
portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT
NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM,
DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

---

## 18. Acknowledgements

TelegramFeed is built on open-source projects including FastAPI, SQLAlchemy, Telethon, Vue 3,
PostgreSQL, and Docker. No code is copied from unrelated repositories.

---

## 19. Repository

https://github.com/ArzJafar/TelegramFeed

Report bugs and feature requests via GitHub issues. See `CONTRIBUTING.md` for the contribution
workflow.
