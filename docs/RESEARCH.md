# TelegramFeed — Reference Project Research

This document summarizes research on existing open-source Telegram feed/reader projects.
These projects are **reference material only**. TelegramFeed is built independently from the ground up; no code, UI assets, branding, or documentation is copied from them.

## 1. Reference Projects

| # | Project | Repository | License | Language/Stack | Primary Role |
|---|---------|------------|---------|----------------|--------------|
| 1 | TGFeed | github.com/righttechsoft/tgfeed | MIT | Python, Telethon, uv, SQLite, web.py | Self-hosted Telegram channel aggregator with web UI |
| 2 | TG Reader | github.com/xin0907/tg-reader | MIT | FastAPI, SQLAlchemy async, Telethon, PostgreSQL, Vue 3 + Element Plus | Personal Telegram broadcast-channel reader |
| 3 | Telegram RSS | github.com/dev-ansung/telegram-rss | MIT | Cloudflare Workers, TypeScript, React, shadcn/ui, Tailwind | Telegram-to-RSS edge bridge |
| 4 | TG Archiver | github.com/osintukraine/tg-archiver | AGPL-3.0 | Python/FastAPI, PostgreSQL, Redis, SeaweedFS, Next.js, Caddy | Self-hosted Telegram channel archiver |

## 2. Per-Project Findings

### 2.1 TGFeed — righttechsoft/tgfeed (MIT)

**What it does well:**
- Self-hosted aggregator with a web UI for browsing downloaded Telegram channel messages.
- Full-text search using PostgreSQL trigram indexes (substring matching).
- Channel grouping, read tracking, bookmarks, ratings, media download.
- Telegraph integration (downloads and embeds telegra.ph articles).
- Optional full channel-history download.
- FloodWait handling via daemon RPC errors.

**Features worth learning from:**
- `(channel_id, message_id)` message identity.
- Grouped-media handling (`grouped_id`).
- Content hash / media hash deduplication columns.
- Per-message read, bookmark, rating, anchored, hidden flags.
- Telegram API ID/Hash setup flow (`setup_creds.py`).

**Architectural decisions:**
- Telethon runs inside a separate daemon (`tg_daemon.py`) accessed via a custom TCP RPC protocol (`tg_client.py`). The web app talks to the daemon, not to Telethon directly.
- SQLite database with one table per channel (`channel_*`) — an anti-pattern that does not scale and complicates queries across channels.
- Raw SQL `ALTER TABLE` migrations (`DatabaseMigration`) instead of a migration framework.

**Limitations / risks:**
- SQLite + per-channel tables = poor concurrency and hard cross-channel queries.
- No authentication (single-user, local).
- No background worker model integrated with a web framework; daemon and web are separate processes with custom RPC.
- MIT license — reusable as reference, but code not copied.

**What TelegramFeed could implement better:**
- PostgreSQL instead of SQLite; Alembic migrations instead of raw ALTER.
- Single FastAPI process with an in-process worker (no custom TCP daemon).
- Authentication and multi-tenant-ready schema from the start.
- Proper background sync worker with retry/backoff.

### 2.2 TG Reader — xin0907/tg-reader (MIT)

**What it does well:**
- Clean match to TelegramFeed's preferred stack: FastAPI, SQLAlchemy 2.x async, Pydantic, Telethon, PostgreSQL.
- Vue 3 + TypeScript + Vite + Element Plus frontend.
- `(channel_id, message_id)` composite primary key — correctly avoids cross-channel message-ID collisions.
- Lazy image download through `/images/{channel_id}/{message_id}.jpg` (downloads on first view, not up front).
- Read/unread tracking via a `message_status` table.
- `grouped_id` column for grouped media.
- On-demand sync endpoint (`POST /channel/sync-telegram`) with `min_id` pagination from the last synced message.
- HTML rendering of Telegram message entities via Telethon's `html.unparse`; plain-text fallback.
- `FloodWaitError` handling and a minimal inter-request throttle.
- Docker Compose with `pg_isready` healthcheck and `depends_on: condition: service_healthy`.

**Features worth learning from:**
- Channel resolution via `client.get_entity` and broadcast-megagroup filtering.
- Message import with insert-or-update (upsert) semantics.
- `normalize_channel_id` handling (`-100` prefix for supergroups/channels).
- Image served as static files from a volume.

**Architectural decisions:**
- Async SQLAlchemy (`asyncpg`) engine and session.
- Telethon client created once and reused (`_get_telegram_client`), protected by locks.
- Sync triggered on-demand by the frontend; no automatic background worker.
- Frontend and backend are separate containers; frontend build passes `VITE_API_BASE`.

**Limitations / risks:**
- No authentication or authorization (single-user by design).
- No categories; channels are a flat list.
- No background/continuous sync — user must trigger sync manually.
- No full-text search; keyword filtering is a simple `ILIKE` substring.
- No bookmarks.
- CORS configured as `allow_origins=["*"]` with credentials — insecure for production/iframe use.
- Media is downloaded to local disk on demand with no cleanup or size policy.
- Persian/RTL not addressed.
- No iframe embedding considerations (CSP, base path, trusted origins).

**What TelegramFeed could implement better (adopted patterns, not copied code):**
- Keep the FastAPI + SQLAlchemy async + Telethon + PostgreSQL stack.
- Keep `(channel_id, message_id)` identity and `grouped_id`.
- Keep lazy on-demand image download but add a configurable media policy (size limits, cleanup, MIME validation).
- Add authentication, categories, background worker, PostgreSQL FTS + trigram search with Persian normalization, bookmarks.
- Replace wildcard CORS with explicit trusted origins; add CSP for iframe embedding.
- Add Alembic migrations.

### 2.3 Telegram RSS — dev-ansung/telegram-rss (MIT)

**What it does well:**
- Turns any public Telegram channel into an RSS 2.0 / JSON / HTML feed.
- Runs on Cloudflare Workers (edge-cached, near-zero ops cost).
- Clean React + shadcn/ui + Tailwind web reader with dark/light mode.
- Handles `t.me/`, `t.me/s/`, `@username`, and `web.telegram.org` URL forms.
- Edge caching (`cacheTtl`) protects Telegram from rate limiting.

**Architectural decisions:**
- No Telegram API credentials, no MTProto, no login. Parses the public Telegram web preview page (`t.me/s/<channel>`) with Cheerio.
- Dual-mode: HTML for browsers, RSS/XML and JSON for feed readers.
- Client-side search (in-memory) over the current channel's posts.

**Limitations / risks (critical for TelegramFeed):**
- Relies on Telegram's **web preview**, which only exposes a small window of recent messages (typically the most recent ~10–20). No full history, no backfill.
- No MTProto API access, so no channel metadata beyond the preview, no edit/delete tracking, no reliable grouped-media, no media download (only hotlinked images).
- Requires a public username; internal `-100` channel IDs are rejected.
- Dependent on Telegram's web HTML structure, which can change without notice (fragile parsing).
- No authentication, no read/unread, no bookmarks, no multi-channel unified feed.
- Not self-hostable on a normal Linux server (Cloudflare Workers-specific).

**What TelegramFeed should NOT adopt:**
- Web-preview parsing as the primary Telegram integration. TelegramFeed uses MTProto via Telethon for reliable, full-history, authenticated access to public channels.

### 2.4 TG Archiver — osintukraine/tg-archiver (AGPL-3.0)

**What it does well:**
- Real-time archiving via Telegram folder monitoring.
- Media storage with SHA-256 deduplication.
- PostgreSQL full-text search with stemming (Russian/English).
- RSS/Atom/JSON feed generation.
- Backfill and gap detection, forward-chain tracking, topic classification, translation.
- Clear service separation (listener, processor, API, frontend, Caddy).

**Architectural decisions:**
- Redis Streams as the message queue between listener and processor.
- SeaweedFS (S3-compatible) for media object storage.
- Caddy as a single reverse-proxy entry point routing `/api`, `/media`, and static.
- Alembic-style SQL migrations applied by a one-shot `db-migrate` container.
- JWT auth with admin email/password.

**Limitations / risks:**
- **AGPL-3.0 copyleft license** — TelegramFeed targets Apache 2.0 / permissive licensing, so AGPL code cannot be adopted and the project must avoid AGPL dependencies.
- Heavy infrastructure: PostgreSQL + Redis + SeaweedFS + 3 app services + Caddy + optional Prometheus. Contradicts TelegramFeed's goal of minimal moving parts on a single server.
- Complex `.env` with dozens of settings; high operational overhead.
- Media stored in object storage rather than local disk (more moving parts).

**What TelegramFeed should NOT adopt:**
- AGPL-3.0 licensed code.
- Redis, SeaweedFS/MinIO, or a multi-service split unless requirements justify it.
- TelegramFeed keeps media on local disk with a configurable retention/cleanup policy.

## 3. Feature Comparison Matrix

| Feature | TGFeed | TG Reader | Telegram RSS | TG Archiver | TelegramFeed (planned) |
|---|---|---|---|---|---|
| Public Telegram channels | Yes | Yes | Yes (web preview) | Yes | Yes (MTProto) |
| Channel add / remove / enable-disable | Yes | Partial | N/A | Yes | Yes |
| Categories / channel grouping | Yes | No | No | Yes | Yes |
| Background / continuous sync | Yes (daemon) | No (on-demand) | N/A (edge fetch) | Yes | Yes |
| Full history backfill | Yes | Optional | No | Yes | Yes (configurable) |
| Duplicate prevention | Content/media hash | `(channel_id,message_id)` PK | N/A | Yes | Composite PK + dedup |
| Edited-message updates | Yes | Upsert on re-sync | No | Yes | Yes |
| Read/unread tracking | Yes | Yes | No | Yes | Yes |
| Bookmarks | Yes | No | No | No | Yes |
| Full-text search | Trigram (PG) | ILIKE substring | Client-side | PostgreSQL FTS | PostgreSQL FTS + trigram |
| Persian text normalization | No | No | No | Russian/English only | Yes (planned) |
| Media download | Yes | Lazy on-demand | No (hotlink) | Yes (SHA-256 dedup) | Yes, configurable policy |
| Authentication | No | No | No | JWT | Yes (sessions, roles) |
| Multi-user | No | No | No | Planned | MVP: single admin; extensible |
| Iframe embedding | No | No | N/A | Via Caddy | Yes (CSP, base path, trusted origins) |
| RTL / Persian UI | No | No | No | No | Yes |
| Docker Compose | No | Yes | No (Workers) | Yes (8 services) | Yes (3 services) |
| License | MIT | MIT | MIT | AGPL-3.0 | Apache 2.0 (pending) |

## 4. Main Lessons Learned

1. **Use MTProto (Telethon), not web previews.** Telegram RSS shows that `t.me/s/` parsing is fragile and limited to recent messages. TelegramFeed authenticates via Telethon for reliable full-history public-channel access.
2. **Message identity must be `(channel_id, message_id)`**, never `message_id` alone. TG Reader demonstrates this correctly; message IDs repeat across channels.
3. **PostgreSQL + SQLAlchemy async + Alembic** is a solid, well-maintained foundation. TG Reader confirms the stack works; TelegramFeed adds Alembic (TG Reader uses `init_db` create-all).
4. **Keep infrastructure minimal.** TG Archiver's 8-service stack (Redis, SeaweedFS, listener/processor/api/frontend/Caddy) is operationally heavy. TelegramFeed targets API + worker + PostgreSQL only, with local-disk media.
5. **Lazy media download beats upfront download.** TG Reader downloads images only on first view. TelegramFeed adopts this and adds a configurable size/retention policy.
6. **Authentication and iframe security matter from day one.** TG Reader has no auth and wildcard CORS. TelegramFeed designs sessions, protected routes, restrictive CSP (`frame-ancestors`), and explicit trusted origins.
7. **Avoid per-channel tables and raw SQL migrations.** TGFeed's SQLite `channel_*` tables and `ALTER TABLE` migrations are hard to maintain. TelegramFeed uses PostgreSQL + Alembic.
8. **License compatibility matters.** TG Archiver is AGPL-3.0; TelegramFeed targets Apache 2.0 and must not incorporate AGPL code.

## 5. What TelegramFeed Will Not Adopt (from references)

- Web-preview scraping as the primary Telegram source (Telegram RSS).
- Custom TCP daemon + RPC between web and Telegram client (TGFeed).
- Per-channel database tables and raw `ALTER TABLE` migrations (TGFeed).
- Redis, RabbitMQ, Kafka, MinIO/SeaweedFS as required infrastructure (TG Archiver).
- AGPL-3.0 licensed code or assets (TG Archiver).
- Wildcard CORS with credentials (TG Reader).
- Copying any source code, UI assets, branding, or documentation verbatim.

## 6. Technology Capabilities Verified (Primary Sources)

- **Telethon**: actively maintained Python MTProto client; supports public-channel iteration (`iter_messages`), `FloodWaitError`, session files, proxy. Compatible with Docker and Linux. [docs.telethon.dev](https://docs.telethon.dev)
- **PostgreSQL full-text search + `pg_trgm`**: built-in FTS (`to_tsvector`, `ts_rank`) and trigram indexes for substring/Persian-ish search. No separate search service needed for MVP. [postgresql.org docs]
- **FastAPI + SQLAlchemy 2.x async + Pydantic v2**: current, well-maintained Python web stack with auto OpenAPI. [fastapi.tiangolo.com, sqlalchemy.org]
- **Vue 3 + TypeScript + Vite + Tailwind CSS**: modern frontend stack with strong ecosystem. [vuejs.org, vitejs.dev, tailwindcss.com]
- **Vazirmatn font**: open-source SIL Open Font License, suitable for Persian RTL and Latin. [github.com/rastikerdar/vazirmatn]
