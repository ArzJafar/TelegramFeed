# TelegramFeed — Architecture

## 1. Overview

TelegramFeed is a self-hosted Telegram news reader with four runtime services deployed via Docker Compose:

1. **API** — FastAPI backend (REST API, authentication, feed, search, channel/category management, media delivery).
2. **Worker** — background synchronization process: public channels via the tgfeed sidecar, private/MTProto channels via Telethon; posts/media upsert, reconciliation, media download.
3. **tgfeed** — unmodified upstream Go sidecar (vendored git submodule at `vendor/tgfeed`) exposing public-channel web preview as RSS/JSON over HTTP inside the Compose network only.
4. **Database** — PostgreSQL (users, channels, categories, posts, post_media, media, bookmarks, read state, sync state, settings, audit).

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
  |            |
  | - web sync |
  | - mtproto  |
  | - reconcile|
  | - Media DL |
  +--+------+--+
     |      |
     |      +--------------------------+
     |                                 | HTTP (internal network)
     | Telegram session (volume)       v
     |                          +-------------+
     |                          |   tgfeed    |
     |                          | (Go, :8080) |  no published host port
     |                          +------+------+
     |                                 | HTTPS (public web preview)
     |                                 v
     |                          +-------------+
     |                          | t.me / CDN  |
     |                          +-------------+
     v
  +-------------------+
  |   Telegram API    |
  | (MTProto, private |
  |  channels only)   |
  +-------------------+
```

Public channels (`source = "web"`) need no Telegram account/session; private/invite channels
(`source = "mtproto"`) use Telethon when API credentials are configured.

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

### Worker (sync)
- Dispatches each channel based on `channels.source`.
- **Web path** (`source = "web"`): calls `GET {TGFEED_URL}/telegram/channel/{username}?format=rss&cache_ttl=0` with `httpx` (`trust_env=False`), parses RSS with `defusedxml`, allow-list sanitizes post HTML, fills `content_norm`, upserts posts by `(channel_id, message_id)`, and downloads gallery photos from Telegram CDN hosts into `MEDIA_ROOT`. It never imports or touches the Telethon client or credentials. Concurrency is bounded (≤3) with error isolation and backoff so one failing channel does not block others.
- **MTProto path** (`source = "mtproto"`): long-running Telethon client with a persistent session file, configurable history sync, incremental updates, edit detection, grouped media, FloodWait handling, and media backfill.
- Periodic reconciliation dispatches web channels through the web path and MTProto channels through Telethon.
- Existing read/bookmark state, views/forwards/replies, and dropped posts are preserved across web syncs; `is_edited` is set only when content/links actually change.
- Sync state tracking per channel (last sync time, status, errors); web failures record a visible `last_sync_error` and recover on a later sync.
- Only ONE process holds the Telegram connection at a time (worker owns it; API does not open Telethon).

### tgfeed (public web preview)
- Built unmodified from the pinned `vendor/tgfeed` submodule; runs as `65534:65534`, internal port `8080`, no host port mapping.
- Exposes `GET /telegram/channel/{username}?format=rss&cache_ttl=0` (and JSON) by reading Telegram's public web preview.
- `UNSUPPORTED_MESSAGE_HTML` is configured to `<p>TGFEED_UNSUPPORTED</p>`; TelegramFeed converts that marker into a short "open in Telegram" note with a link while keeping the post.
- Errors from tgfeed (e.g. HTTP 500) are returned as JSON `{"error": ...}` and surfaced by the worker.
- Upstream limit: ~20 newest posts per fetch, no pagination or media backfill for older pages.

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
        +---- source == "web" --------------------------------+
        |                                                      |
        |  GET tgfeed /telegram/channel/{user}?format=rss      |
        |  parse defusedxml, extract trailing image-gallery    |
        |  sanitize HTML allowlist -> content/content_norm     |
        |  download CDN photos (HTTPS-only allowlist) ->       |
        |    media + post_media (retry failed on next sync)    |
        |  upsert posts by (channel_id, message_id)            |
        |  log possible gap if no id <= synced_message_id      |
        |  bound concurrency <=3; error isolation per channel  |
        |                                                      |
        +---- source == "mtproto" ----------------------------+
        |                                                      |
        |  Telethon get_entity -> metadata upsert              |
        |  Telethon iter_messages(min_id=last_synced_id, N)    |
        |  normalize grouped media, content, timestamps        |
        |  upsert posts + media links + reading_state          |
        |  FloodWait backoff; continue to next channel         |
        v
  Update channel sync state (last_sync_at, status, error)
```

Only the worker talks to tgfeed/Telegram. The API triggers syncs via an endpoint that enqueues a job
the worker polls. Sync jobs record `pending -> running -> ok|error/failed` with errors visible on
the channel and in the UI.

Public-channel limits: tgfeed returns only the newest ~20 posts (no pagination). `sync_history_limit`
does not apply to web channels; after downtime or a busy period older posts may be skipped and the
worker logs a `possible gap` warning. A fork of tgfeed could add a `before=` parameter (scraper URL,
request parameters, cache key) to page backward; TelegramFeed keeps the submodule unmodified.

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
  services/     business logic (feed, search, sync, media, auth, media backfill)
  repositories/ data access (DB queries, transaction boundaries)
  telegram/     Telethon/MTProto client wrapper, session mgmt, message normalization
  tgfeed/       tgfeed HTTP client, RSS parser/sanitizer, CDN photo downloader, web sync
  worker/       sync scheduler, job execution, dispatch, reconciliation
```

Telegram-specific logic lives in `backend/app/telegram/` and `backend/app/worker/`, never leaking into feed presentation or API response building.

## 5. Source-provider abstraction

The feed/service layer is built around a `Post` domain model with per-channel `source` metadata.
`web` (public web preview via tgfeed) and `mtproto` (Telethon, private/invite and legacy channels)
are implemented behind the same `SyncService` stats contract and `(channel_id, message_id)` identity.
Public channels default to `web`; existing channels with posts stay `mtproto` after migration 0005;
private/invite links remain `mtproto`. Posts can carry an ordered `post_media` list (albums/galleries)
while the legacy `posts.media_file_id` pointer is retained.

## 6. Deployment Architecture

```
docker-compose.yml services:

  tgfeed:    build ./vendor/tgfeed (unmodified submodule), user 65534:65534, internal :8080, healthcheck, no ports
  db:        postgres:16-alpine, volume db_data
  migrate:   backend Dockerfile entrypoint, runs alembic upgrade head
  api:       backend Dockerfile, depends_on db (healthy) + migrate, volume media + session
  worker:    backend Dockerfile (worker entrypoint), depends_on db + migrate + api + tgfeed, volume media + session, HTTPS_PROXY passthrough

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
- tgfeed HTML is sanitized server-side with a small allowlist (http/https links only, unknown tags
  unwrapped so text survives). Web photos are only downloaded from allowlisted HTTPS Telegram CDN
  hosts (`*.telesco.pe`, `*.telegram-cdn.org`, `*.cdn-telegram.org`), redirects are re-validated,
  size limits are enforced while streaming, files are verified by image magic bytes, and they are
  served locally through the API (no hotlinking; CSP `img-src 'self'`).
- tgfeed has no published host port and no internet-facing role.
- No credentials, tokens, or phone numbers in logs.

## 8. Why This Architecture (vs references)

- **vs TG Reader:** Adds auth, categories, background worker, PostgreSQL FTS/trigram search, bookmarks, media policy, iframe support, Alembic migrations. Keeps the proven FastAPI + SQLAlchemy async + Telethon + PostgreSQL core and `(channel_id, message_id)` identity.
- **vs TGFeed:** Replaces SQLite + per-channel tables + custom TCP daemon with PostgreSQL + Alembic + in-process worker; no custom RPC.
- **vs Telegram RSS:** Integrates the unmodified tgfeed sidecar for public-channel reading with no Telegram credentials, while retaining optional Telethon/MTProto for private channels and full-history workflows; imposes the same newest-page limits transparently.
- **vs TG Archiver:** Avoids AGPL-3.0 and the 8-service stack (Redis, SeaweedFS, listener/processor/api/frontend/Caddy); keeps API + worker + Postgres only, local-disk media.

## 9. Operational Characteristics

- Single Linux server; no Kubernetes.
- Four containers (tgfeed, db, api, worker); backups = database dump + media volume + session file + `.env`.
- Upgrade = initialize submodule if needed + rebuild images (including tgfeed) + run migrations + restart.
- Structured JSON logs to stdout (Docker-friendly).
