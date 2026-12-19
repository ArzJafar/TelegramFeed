# TelegramFeed — Architecture

## 1. Overview

TelegramFeed is a self-hosted Telegram news reader with three runtime services deployed via Docker Compose:

1. **API** — FastAPI backend (REST API, authentication, feed, search, channel/category management, media delivery).
2. **Worker** — background Telegram synchronization process (Telethon client, sync, reconciliation, media download).
3. **Database** — PostgreSQL (users, channels, categories, posts, media, bookmarks, read state, sync state, settings, audit).

The frontend (Vue 3 + TypeScript + Vite + Tailwind) is built statically and served by the API (or a reverse proxy) as static files.

```
                     +-------------------+
                     |  External users   |
                     |  / iframe embed   |
                     +--------+----------+
                              | HTTPS
                              v
                     +-------------------+
                     | Reverse Proxy     | (Nginx/Traefik; optional)
                     | (CORS, TLS, base  |
                     |  path, CSP)       |
                     +--------+----------+
                              |
        +---------------------+---------------------+
        |                                           |
  +-----v------+                              +-----v------+
  |   API      |                              |  Postgres  |
  | (FastAPI)  |                              |  (DB)      |
  |            |                              |            |
  | - REST API |                              | - users    |
  | - Auth     |                              | - channels |
  | - Feed     |                              | - posts    |
  | - Search   |                              | - media    |
  | - Media    |<---------------------------->| - bookmarks|
  | - static   |                              | - ...      |
  +-----+------+                              +------------+
        |
        | shared DB
        v
  +-----v------+
  |  Worker    |
  | (Telethon) |
  |            |
  | - Sync     |
  | - Reconcile|
  | - Media DL |
  +------------+
        |
        | Telegram session file (volume)
        v
  +-------------------+
  |   Telegram API    |
  |  (MTProto, public |
  |   channels only)  |
  +-------------------+
```

## 2. Component Responsibilities

### API (FastAPI)
- HTTP REST API (`/api/v1/...`).
- Authentication: login, logout, session cookies, password hashing (bcrypt/argon2).
- Authorization: role-based access (admin for MVP).
- Channel & category CRUD; sync triggers; sync status/errors.
- Feed query with server-side pagination, filters, sorting.
- Search (PostgreSQL FTS + trigram + normalization).
- Bookmarks; read/unread state.
- Media delivery (local files, MIME-validated, size-limited).
- Application settings; health checks.
- Serves frontend static files.
- OpenAPI docs at `/docs` (development only / guarded in production).

### Worker (Telegram sync)
- Long-running Telethon client with a persistent session file.
- Initial channel history sync (configurable depth).
- Continuous incremental sync (from last synced message ID).
- Periodic reconciliation to recover missed messages.
- Duplicate prevention (`channel_id`, `message_id`).
- Edited-message updates; deleted-message marking where supported.
- Grouped media handling (`grouped_id`).
- FloodWait handling with exponential backoff; connection recovery.
- Lazy media download on first view (or per media policy).
- Sync state tracking per channel (last sync time, status, errors).
- Only ONE process holds the Telegram connection at a time (worker owns it; API does not open Telethon).

### Database (PostgreSQL)
- All application data (see docs/DATABASE_SCHEMA.md).
- Full-text search and trigram indexes.
- Alembic migrations for schema versioning.

### Frontend (Vue 3 + TS + Vite + Tailwind)
- Single-page application consuming `/api/v1/`.
- Unified feed, channel/category management, settings, login.
- Dark theme (primary), English LTR, Persian RTL, responsive.
- Loading/error/empty states.
- iframe-aware (respects CSP, base path).

### Storage (local volumes)
- PostgreSQL data (`/var/lib/postgresql/data`).
- Telegram session file (`/data/session`).
- Downloaded media and thumbnails (`/data/media`).
- Application uploads/settings (as needed).

All persistent data lives in named Docker volumes or bind mounts so it survives container recreation.

## 3. Data Flow

### 3.1 Channel sync (worker-driven)

```
Scheduler/interval trigger
        |
        v
  Worker selects enabled channels due for sync
        |
        v
  For each channel (one at a time, rate-limited):
        |
        v
  Telethon get_entity(channel)  -->  channel metadata upsert
        |
        v
  Telethon iter_messages(min_id=last_synced_id, limit=N)
        |
        v
  Normalize messages (grouped_id, content, media, timestamps)
        |
        v
  Upsert posts + reading_state rows (INSERT ... ON CONFLICT)
        |
        v
  Update channel sync_state (last_sync_at, status, error)
        |
        v
  Backoff if FloodWait; continue to next channel
```

Only the worker talks to Telegram. The API triggers syncs via an endpoint that enqueues a job or sets a `sync_requested` flag the worker polls.

### 3.2 Feed read (API-driven)

```
Client GET /api/v1/feed?page=&page_size=&channel=&category=&search=&read=&sort=
        |
        v
  API validates auth + pagination params
        |
        v
  SQL query: posts JOIN channels/categories, WHERE filters,
             ORDER BY sent_at DESC, LIMIT/OFFSET (keyset preferred)
        |
        v
  Join reading_state + bookmarks for current user
        |
        v
  Return paginated JSON (items + total + page + page_size)
```

### 3.3 Media delivery

```
Client GET /api/v1/media/{file_id}
        |
        v
  API validates auth + file ownership/channel access
        |
        v
  Resolve stored path under /data/media (no path traversal)
        |
        v
  Stream file with correct Content-Type + Content-Disposition
```

Media URLs stored in posts are relative (`/api/v1/media/...`) so they work behind a reverse proxy and base path.

### 3.4 Search

```
Client GET /api/v1/search?q=&channel=&category=&date_range=&read=
        |
        v
  Normalize query (Persian normalization layer)
        |
        v
  PostgreSQL: to_tsvector(query) @@ plainto_tsquery / trigram % operator
        |
        v
  Paginate results
```

## 4. Module Boundaries (backend)

```
backend/app/
  api/          HTTP route handlers, request validation, responses
  core/         config, security, logging, exceptions
  models/       SQLAlchemy ORM models
  schemas/      Pydantic request/response schemas
  services/     business logic (feed, search, sync, media, auth)
  repositories/ data access (DB queries, transaction boundaries)
  telegram/     Telethon client wrapper, session mgmt, message normalization
  worker/       sync scheduler, job execution, reconciliation
```

Telegram-specific logic lives in `backend/app/telegram/` and `backend/app/worker/`, never leaking into feed presentation or API response building.

## 5. Source-provider abstraction (future)

The feed/service layer is designed around a `Post` domain model with source metadata (`source_type = 'telegram'`). Adding RSS/web later requires a new provider implementation behind the same service interface, without rewriting the feed architecture. MVP implements only the Telegram provider.

## 6. Deployment Architecture

```
docker-compose.yml services:

  db:        postgres:16-alpine, volume db_data
  api:       backend Dockerfile, depends_on db (healthy), volume media + session
  worker:    backend Dockerfile (worker entrypoint), depends_on db (healthy) + api (started), volume media + session

Network: internal `telegramfeed` network; only api exposes a port (reverse proxy fronts it).

Volumes:
  telegramfeed_db_data    -> PostgreSQL data
  telegramfeed_media      -> downloaded media/thumbnails
  telegramfeed_session    -> Telegram Telethon session file

Startup ordering: db -> (migrate) -> api + worker.
Migrations run as a one-shot command or in the API lifespan before serving.
```

## 7. Security Boundaries

- Telegram API ID/Hash and session file never exposed to the frontend.
- Session file volume mounted read-only where possible; permissions `600`.
- Secrets via environment only (`.env`, never committed).
- API sets restrictive CSP, `X-Content-Type-Options`, `X-Frame-Options`/`frame-ancestors`, `Referrer-Policy`.
- Cookies: `HttpOnly`, `SameSite=Lax` (standalone) or `None; Secure` (cross-site iframe, explicit trusted origins only).
- All user input validated via Pydantic; media scanned by MIME/type, path traversal blocked.
- No credentials, tokens, or phone numbers in logs.

## 8. Why This Architecture (vs references)

- **vs TG Reader:** Adds auth, categories, background worker, PostgreSQL FTS/trigram search, bookmarks, media policy, iframe support, Alembic migrations. Keeps the proven FastAPI + SQLAlchemy async + Telethon + PostgreSQL core and `(channel_id, message_id)` identity.
- **vs TGFeed:** Replaces SQLite + per-channel tables + custom TCP daemon with PostgreSQL + Alembic + in-process worker; no custom RPC.
- **vs Telegram RSS:** Uses MTProto/Telethon instead of fragile `t.me/s/` scraping; supports full history, edits, media download, auth.
- **vs TG Archiver:** Avoids AGPL-3.0 and the 8-service stack (Redis, SeaweedFS, listener/processor/api/frontend/Caddy); keeps API + worker + Postgres only, local-disk media.

## 9. Operational Characteristics

- Single Linux server; no Kubernetes.
- Three containers; backups = database dump + media volume + session file.
- Upgrade = pull new image + run migrations + restart.
- Structured JSON logs to stdout (Docker-friendly).
