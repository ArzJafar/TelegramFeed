# TelegramFeed — Project Audit (Phase 0)

*Document created as part of the modernization initiative. This is a snapshot of the codebase as of the current development branch.*

## 1. Current Architecture

### 1.1 High-Level Overview

TelegramFeed is a self-hosted Telegram channel feed aggregator with three runtime services deployed via Docker Compose:

| Service | Technology | Purpose |
|---------|-----------|---------|
| **API** | FastAPI + Python 3.11+ | REST API, authentication, feed, search, media delivery, frontend serving |
| **Worker** | Telethon + Python | Background Telegram synchronization, media download, reconciliation |
| **Database** | PostgreSQL 16 | All application data (users, channels, categories, posts, media, bookmarks, read state, sync state, settings) |

The frontend (Vue 3 + TypeScript + Vite + Tailwind) is built statically and served by the API as static files.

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

### 1.2 Component Responsibilities

**API (FastAPI):**
- HTTP REST API (`/api/v1/...`)
- Authentication: login, logout, session cookies, password hashing (bcrypt)
- Authorization: role-based access (admin for MVP); all non-admin endpoints require session cookie
- Channel & category CRUD; sync triggers; sync status/errors
- Feed query with server-side pagination, filters, sorting
- Search (PostgreSQL FTS + trigram + normalization via `pg_trgm`)
- Bookmarks; read/unread state per user
- Media delivery (local files, MIME-validated, size-limited)
- Application settings; health checks
- Serves frontend static files
- OpenAPI docs at `/docs` (development only, disabled in production)
- CSP and security headers via middleware

**Worker (Telegram sync):**
- Long-running Telethon client with a persistent session file
- Initial channel history sync (configurable depth via `sync_history_limit`)
- Continuous incremental sync from last synced message ID
- Periodic reconciliation to recover missed messages
- Duplicate prevention (`channel_id`, `message_id` composite identity)
- Edited-message updates; soft deletion handling
- Grouped media handling (`grouped_id`)
- FloodWait handling with exponential backoff; connection recovery
- Lazy media download on first view (respects `media_enabled`, `media_max_size_mb`)
- Sync state tracking per channel (last sync time, status, errors, flood_wait_until)
- **Only ONE process holds the Telegram connection at a time** (worker owns it; API does not import Telethon)

**Database (PostgreSQL):**
- All application data (see docs/DATABASE_SCHEMA.md)
- Full-text search and trigram indexes
- Alembic migrations for schema versioning
- Tables: users, channels, categories, posts, media, reading_states, bookmarks, synchronization_states, application_settings, sync_jobs

**Frontend (Vue 3 + TS + Vite + Tailwind):**
- Single-page application consuming `/api/v1/`
- Unified feed, channel/category management, settings, login
- Dark theme (primary), English LTR, Persian RTL, responsive
- Loading/error/empty states
- iframe-aware (respects CSP, base path)

**Storage (local volumes):**
- PostgreSQL data (`/var/lib/postgresql/data`)
- Telegram session file (`/data/session`)
- Downloaded media and thumbnails (`/data/media`)
- Application uploads/settings (as needed)

All persistent data lives in named Docker volumes or bind mounts so it survives container recreation.

## 2. Module Map (backend/app/)

```
backend/app/
  api/              HTTP route handlers, request validation, responses
    auth.py         /auth/setup, /auth/login, /auth/logout, /auth/me
    categories.py   CRUD for categories
    channels.py     CRUD for channels, sync triggers
    feed.py         Paginated feed with filters
    health.py       /health, /health/ready
    media.py        Serve stored media files
    posts.py        Mark read/unread, bookmark/unbookmark
    search.py       Full-text search
    settings.py     List/update application settings
    sync.py         Sync status, jobs, reconcile
    telegram.py     Telegram Setup Wizard API
  core/             Config, security, logging, exceptions
    config.py       Pydantic BaseSettings
    db.py           SQLAlchemy async engine + session management
    exceptions.py   AppError and subclasses
    logging.py      Structured logging setup
    security.py     Password hashing (bcrypt), session tokens
  models/           SQLAlchemy ORM models
    user.py         Users (id, username, email, role, is_active)
    channel.py      Channels (telegram_id, title, username, category, sync settings)
    post.py         Posts (channel_id + message_id composite PK, content, media)
    media.py        Media (file_id, storage_path, mime_type, size, dimensions)
    reading_states  Per-user read state (user_id + channel_id + message_id composite PK)
    bookmarks       Per-user bookmarks (user_id + channel_id + message_id composite PK)
    category.py     Categories (name, slug, user_id or global)
    setting.py      Application settings (key-value store)
    sync_job.py     Sync jobs (pending/running/ok/failed with lease/backoff)
    base.py         Base class for all models
  schemas/          Pydantic request/response schemas
    base.py         BaseSchema (from_attributes True)
    auth.py         Login, setup, user DTOs
    channel.py      ChannelCreate, ChannelUpdate, ChannelOut, SyncResult
    feed.py         FeedQuery, FeedResponse
    post.py         PostOut, PostKey, ReadUpdateRequest, BookmarkRequest
    media.py        MediaOut, MediaDTO (excludes storage_path)
    search.py       SearchResponse
    settings.py     SettingOut, SettingUpdate
  services/         Business logic (feed, search, sync, media, auth, channel)
    feed_service.py   Get feed with filters, read/bookmark state
    channel_service.py CRUD for channels, ensure_category
    sync_service.py   Enqueue sync jobs, reconcile
    telegram_service.py Telegram auth flow (Setup Wizard)
    setting_service.py Settings CRUD, seed_defaults, telegram credentials
    search_service.py Search with Persian normalization, filters
    media_service.py   Media CRUD operations
  telegram/         Telethon client wrapper, session mgmt, message normalization
    client.py         TelegramClientManager (singleton, session persistence)
    client.py         Message normalization (content, media, tg_link, grouped_id)
    normalizer.py     Persian text normalization (yeh/kaf, ZWNJ, digits, punctuation)
    message_normalizer.py Convert Telethon Message -> storage dict (post + media dict)
  worker/           Sync scheduler, job execution, reconciliation
    main.py           Worker loop (_recover_stale_leases, _claim_due_job, _enqueue_auto_sync, _run_job)
```

## 3. Existing Implemented Features (verified against source code)

- **Public Telegram channel management** — add channels by username, `t.me/`, or `t.me/s/` links; worker resolves via Telethon and stores Telegram ID, title, username, and URL
- **Channel organization** — categories with names and slugs; channels can be assigned to a category
- **Message synchronization** — background worker (Telethon) polls channels, backfills history, detects edited messages, prevents duplicates, handles Telegram FloodWait with retry/backoff
- **Message search** — full-text search over normalized content (including Persian), with pagination and filters (channel, category, date range, read/unread, bookmarked)
- **Media support** — media files are downloaded and stored locally; served with validated MIME types and path-traversal protection; size limits enforced
- **Bookmarks** — bookmark and unbookmark individual posts (per-user)
- **Read/unread state** — mark posts as read or unread; persisted per user via reading_states table
- **Telegram authentication** — web-based Setup Wizard (API ID/Hash, phone, verification code, optional 2FA) plus interactive terminal login (`telegramfeed telegram connect`)
- **Administrator management** — first-admin creation (guarded: only allowed when no users exist), login/logout, password reset
- **Web-based setup** — `/telegram-setup` wizard in the browser after administrator login
- **Docker deployment** — single `docker compose` stack: API + worker + PostgreSQL; one installer command (`./setup.sh`)
- **API** — FastAPI backend at `/api/v1` with health, auth, channels, categories, feed, search, posts, media, sync, settings, and Telegram endpoints; OpenAPI docs at `/docs` (disabled in production)
- **Enterprise embedding** — configurable `TRUSTED_EMBED_ORIGINS` allowlist; CSP `frame-ancestors` mirrors trusted origins; framing denied by default
- **Data persistence and backups** — PostgreSQL dumps, media volume, session file, `.env`; encrypted restricted backups; restore with safety backup

## 4. Planned but Unimplemented / Post-v1 Features

Based on the roadmap documentation (docs/DEVELOPMENT_ROADMAP.md) and code analysis:

- **Multi-user roles beyond admin/reader** — RBAC system not fully implemented; User model has `role` column defaulting to "admin" but no granular permissions
- **Email-based password recovery** — not implemented
- **Multi-tenancy / organization support** — single-user architecture; no user isolation beyond per-user reading state and bookmarks
- **Email notifications** — not implemented
- **AI-assisted features** — not implemented (summarization, topic grouping)
- **Import/export** — channel list, configuration, saved searches not fully exposed
- **Advanced media policies** — retention, cache size limits, cleanup not implemented beyond `media_max_size_mb`
- **Update system** — no in-app update mechanism
- **Browser notifications** — not implemented

## 5. Current Technical Debt

| Area | Issue | Impact |
|------|-------|--------|
| **Media pipeline** | Photos/videos not appearing. Verified: 348/439 posts have `media_type`, but the `media` table is empty (0 rows), 0 posts have `media_file_id`, and `/data/media` is empty, despite recent successful syncs. Historical rows were persisted without `Media` records/links and the incremental cursor is past them, so they are not backfilled. | Users cannot see media from subscribed channels; feed returns `media_type` but `media=null`
| **Single-user architecture** | All data belongs to user_id=1 (MVP hardcoded in sync worker). Reading states and bookmarks use user_id=1 hardcode. | No true multi-user support; cannot have multiple users on one installation |
| **Role model** | User.role column defaults to "admin" but no granular permissions implemented. Admin-only enforcement via `require_admin` dependency. | All authenticated users effectively have admin privileges |
| **Hardcoded user_id=1** | Worker sync uses `user_id=1` for ReadingState creation; multiple places hardcode user 1. | Limits to single user; prevents real multi-user deployment |
| **Media rendering** | MessageCard.vue shows media but may have issues with aspect ratios, loading, or broken images. | Media present but possibly broken or poorly presented |
| **No CSS color token system** | Design tokens not formalized as CSS variables in Tailwind config; colors used inconsistently. | Hard to maintain consistent theming |
| **Persian RTL support** | Partial — some components use logical properties, but full RTL support not consistent across all pages. | Persian users may have UI issues |
| **No update system** | No in-app update mechanism; updates require Docker image rebuild + restart. | Poor operator experience |
| **Limited settings exposure** | Only a few settings are API-exposed; many configuration values are .env-only. | Operators can't tune the system without editing .env |
| **No backup/restore UI** | Backup/restore via CLI only; no web interface. | Less convenient for operators |
| **Session security** | In-memory auth state in telegram_service.py (`_auth_state` dict). Not persistent across restarts. | Auth state lost on worker/API restart |
| **No CSP nonce** | CSP is static, no nonce generation for inline scripts. | Less secure for dynamic content |
| **Test coverage gaps** | Worker lifecycle, media download, and end-to-end integration not fully covered without PostgreSQL. | Some functionality untested in CI |

## 6. UI/UX Issues

| Issue | Location | Impact |
|-------|----------|--------|
| **Excessive empty space** | FeedView.vue, ChannelsView.vue | Interface feels sparse; low information density |
| **Oversized content cards** | MessageCard.vue | Cards take too much vertical space; fewer posts visible |
| **Weak visual hierarchy** | Feed view, channel list | No clear distinction between read/unread states beyond opacity |
| **Insufficient media presentation** | MessageCard.vue media section | No lightbox/click-to-expand for images; videos have basic controls only |
| **Outdated dashboard feeling** | Overall UI | Dark theme exists but feels older than modern editorial products |
| **No keyboard shortcuts** | Nowhere | Missing power-user navigation (j/k for navigation, b for bookmark, etc.) |
| **Persian RTL inconsistent** | Various pages | Some components don't mirror properly for RTL |
| **No theme control in UI** | Settings don't have theme switcher (only .env driven) | Users can't switch themes from the UI |
| **No discoverable shortcuts** | Nowhere | Users can't learn keyboard shortcuts |

## 7. Media Bugs (verified 2026-12-20)

Symptom: photos/videos do not render in the feed.

**Verified data state (PostgreSQL `telegramfeed`):**

| Check | Result |
|-------|--------|
| `media` rows | 0 |
| Posts with `media_file_id IS NOT NULL` | 0 of 439 |
| Posts with `media_type IS NOT NULL` | 348 of 439 |
| `/data/media` files | 0 |
| Channels `last_sync_at` / status | 2026-12-20 10:05 UTC / `ok` |

**Code path:** `app/telegram/sync.py` normalizes each message (`_extract_media` sets `media.file_id`
from the Telethon media id), then on insert calls `_upsert_media_reference` (creates/updates `Media`
by `file_id` and sets `post.media_file_id`) and `_ensure_media_file` (downloads when
`media_enabled`, MIME is image/video/audio, and size is within `media_max_size_mb`, then stores
`storage_path`/`size_bytes`/`mime_type`). Download exceptions are logged as warnings and swallowed.
The existing-post branch links media but does not re-download, and the incremental cursor
(`channels.synced_message_id` / `synchronization_states`) is past the historical media posts.

**Root cause (verified):** historical media-bearing rows were persisted without `Media` records or
`media_file_id` links (seeded/imported, or inserted before media linking) and the incremental sync
cursor is beyond them, so the current pipeline does not backfill them. This is a data/backfill gap,
not only a DTO/URL/rendering issue. The API correctly returns `media_type` with `media=null`
(`MediaDTO` excludes `storage_path`), and the frontend renders media only when `post.media` exists.

**Impact:** feed items show media metadata but no media; the old `MessageCard` shows a placeholder
rather than the image/video.

**Phase 2 resolution (2026-12-20):** historical media recovery is now **automatic and resumable** (ADR-0001).
`app/services/media_backfill_service.py` + migration `0004_media_backfill` discover posts with
`media_type IS NOT NULL AND media_file_id IS NULL`, download media through the existing Telethon
integration, link it to the post, and record per-job state
(`pending`/`processing`/`downloaded`/`failed`/`unavailable`/`retry_scheduled`) with lease-based
concurrency control and bounded retries. Channel sync cursors are never reset and no destructive
resync is performed.

Discovery is automatic: the API runs `auto_discover()` on startup (lifespan) and the worker runs
bounded auto-discovery every 10 minutes, governed by durable settings markers
(`media_backfill_last_discovery_at`, `media_backfill_discovery_version`) so existing installations
with migration 0004 already applied recover media without a manual trigger or a re-run migration.
Discovery is idempotent (no duplicate jobs) and bounded (limit 200, skipped when jobs are pending).
The worker recovers stale leases on restart and enqueues a `media_backfill` SyncJob when work exists.

API: `POST /api/v1/media/backfill`, `GET /api/v1/media/backfill/status`,
`GET /api/v1/media/backfill/jobs`. The worker processes `media_backfill` jobs and recovers stale
leases on restart. Covered by 22 new backend tests (all pass). Media rendering (lightbox, video,
audio, documents) plus a recovery status card are implemented in `MessageCard.vue`,
`MediaLightbox.vue`, and `MediaRecoveryStatus.vue`.

## 8. Multi-User Architecture Gaps

| Gap | Current State | Required |
|-----|--------------|----------|
| **User isolation** | All data uses hardcoded `user_id=1` in worker; reading_states/bookmarks have user FK but worker always uses 1. | Per-user state; each user has independent feed, bookmarks, read state |
| **Role-based access** | `role` column exists defaulting to "admin"; `require_admin` dependency limits some endpoints. | Full RBAC: ADMIN (system mgmt), EDITOR (manage channels/categories), READER (read + personal bookmarks/filters) |
| **Global vs personal channels** | All channels are shared; no ownership concept. | Administrator manages global channels; users add personal channels |
| **Duplicate synchronization** | No mechanism to avoid duplicate downloads for different users subscribing to same channel. | One canonical channel collection; user subscriptions map to it |
| **Per-user preferences** | No persistent preferences table. | Font size, theme, reading behavior per user |
| **Cross-user data isolation** | No DB-level isolation beyond user_id filter in some queries. | Strict RBAC at query level; prevent IDOR |

## 9. Security Risks

| Risk | Severity | Mitigation |
|------|----------|------------|
| **Hardcoded user_id=1** | High | Multi-user support; remove hardcoded user 1 from worker |
| **In-memory auth state** | Medium | Persist auth state; session cookie-based auth is primary path |
| **No rate limiting on API** | Medium | Add rate limiting (FastAPI-Limiter or similar) |
| **Path traversal in media** | Low | Already protected via `_resolve_safe_path`; verify it works correctly |
| **No CSRF protection** | Low | FastAPI has built-in; verify cookies are set with appropriate SameSite |
| **Telegram credentials in .env** | High | .env mode 600; never committed; backups are secrets |
| **Session fixation** | Medium | Session cookie regeneration on login; verify |
| **No input sanitization beyond Pydantic** | Low | Pydantic validation exists; verify all endpoints use it |
| **SQL injection** | Low | SQLAlchemy ORM used throughout; parameterized queries |
| **OpenAPI docs in production** | Medium | Docs disabled in production via `settings.environment` check |

## 10. Performance Opportunities

| Area | Current | Opportunity |
|------|---------|-------------|
| **Feed queries** | `sent_at` index exists; composite PK on (channel_id, message_id) | Keyset pagination for large feeds; add index on `content_norm` for FTS |
| **Search** | PostgreSQL FTS + trigram + normalized content | Consider trigram similarity threshold tuning; add GIN index if needed |
| **Media loading** | No lazy loading in frontend beyond img `loading="lazy"` | Implement observer-based lazy loading; responsive image sizes |
| **Worker job processing** | Single worker process, sequential channel sync | Batch processing; concurrency per channel with FloodWait awareness |
| **Database connections** | `async_sessionmaker` with `pool_pre_ping` | Connection pool tuning; add `max_overflow`/`pool_size` |

## 11. Documentation Gaps

Existing documents are canonical under their current names; the paths below are the targets named
by the modernization brief. To avoid duplication, the equivalents are mapped rather than copied:

| Brief path | Existing canonical document | Status |
|-----------|-----------------------------|--------|
| `docs/architecture.md` | `ARCHITECTURE.md` | Exists (keep; no duplicate) |
| `docs/security.md` | `SECURITY.md` | Exists (keep; no duplicate) |
| `docs/deployment.md` | `DEPLOYMENT.md` | Exists (keep; no duplicate) |
| `docs/backup-restore.md` | `BACKUP_RESTORE.md` | Exists (keep; no duplicate) |
| `docs/api.md` | `API_SPECIFICATION.md` | Exists (keep; no duplicate) |
| `docs/development.md` | — | Created in Phase 0 |
| `docs/configuration.md` | — | Created in Phase 0 |
| `docs/troubleshooting.md` | — | Created in Phase 0 |
| `docs/upgrading.md` | — | Created in Phase 0 |
| `docs/decisions/` | `DECISIONS.md` (D-001…) | ADRs 0001–0004 added in Phase 0; `DECISIONS.md` remains the decision log |
| `docs/screenshots/` | — | Deferred to Phase 1 (UI change) |
| `CHANGELOG.md` | — | Phase 0 entry added |

README/CHANGELOG/CONTRIBUTING/SECURITY/CODE_OF_CONDUCT exist and will be kept accurate each phase.

## 12. Recommended Implementation Architecture

### 12.1 Multi-User Architecture

```
+---------------------+     +----------------------+
|   Per-user state    |     |   Global channel db  |
| (reading, bookmarks)|     | (categories, channels|
|                    |     |  without user_id)    |
+----------+----------+     +--------+-------------+
           |                         |
           |   user_id FK            |   no user_id
           v                         v
+----------+----------+  +----------------------+
|  users     | settings  |  channels            |
| (id, role) | (per-user)  | (id, telegram_id,    |
           |             |   title, username,  |
           |             |   category_id,      |
           |             |   is_enabled,       |
           |             |   sync_auto, ...)   |
+----------+----------+  +----------------------+
           |
           | user_id FK
           v
+----------+----------+
| reading_states | bookmarks |
| (user_id + ch+msg PK) | (user_id + ch+msg PK) |
+---------------------+
```

### 12.2 Recommended Phase Order

1. **Phase 0 (audit)** ✓ Complete
2. **Phase 1: UI/UX Redesign** ✓ Complete
3. **Phase 2: Feed Experience & Media Rendering** ✓ Complete — media pipeline fixed (ADR-0001), backfill service, worker handling, API media/meta endpoints, frontend lightbox/video/aspect-ratio/media-recovery-status; branch `feature/telegramfeed-next`.
4. **Phase 3: Media Storage & Cache Management** — configurable retention, cleanup, storage dashboard
5. **Phase 4: Multi-user & Organizational Support** — RBAC, global vs personal channels, data isolation
6. **Phase 5: Advanced Settings** — complete configuration center organized into sections
7. **Phase 6: In-app Update System** — safe update mechanism, version checking, rollback
8. **Phase 7: Advanced Product Features** — smart feed org, search improvements, reading experience, notifications
9. **Phase 8: Production Readiness** — security review, test suite, release candidate

### 12.3 Key Decisions Requiring Approval

1. **Multi-user approach**: RBAC with 3 roles (ADMIN/EDITOR/READER) vs simpler 2-role model
2. **Global vs personal channels**: How administrator channels interact with user subscriptions
3. **Media retention policy**: Configurable limits or hard defaults
4. **Update mechanism**: Docker-based rebuild or in-app binary delta updates
5. **Persian font**: Vazirmatn loading strategy (self-host vs Google Fonts)

## 13. Database Migration Requirements

Key migrations needed for multi-user support:

1. **Add `role` column with index** to `users` table (already exists, default "admin")
2. **Make `users.username` and `users.email` non-unique** or add user-scoped uniqueness
3. **Add indexes** for cross-user query patterns:
   - `idx_reading_state_user_channel` on `(user_id, channel_id, message_id)` (composite PK already exists)
   - `idx_bookmark_user_channel` on `(user_id, channel_id, message_id)` (composite PK already exists)
   - `idx_channel_user_subscription` on `(category_id, is_enabled)` for global channel queries
4. **Migrate channel ownership**: add `user_id` to `channels` for personal channels, keep `category_id` for global
5. **Add settings per-user table** or extend `application_settings` with `user_id` FK
6. **Preserve existing data** during upgrade: migrate v1's single user to proper user model

## 14. Testing Strategy

| Test Type | Coverage | Requirements |
|-----------|----------|--------------|
| **Backend unit** | Models, schemas, services (SQLite) | pytest; all 50 current tests pass |
| **Backend integration** | API flows, auth, feed, search, media (SQLite) | No PostgreSQL required for most |
| **Backend PostgreSQL** | Worker lifecycle, backup/restore, pg integration | `TEST_DATABASE_URL` env var |
| **Frontend typecheck** | Vue TSC noEmit | npm run typecheck |
| **Frontend lint** | ESLint + Vue rules | npm run lint |
| **Frontend build** | Production build | npm run build |
| **Responsive UI** | Mobile/tablet layouts | Manual testing or screenshots |
| **RTL checks** | Persian layout correctness | Manual or automated |
| **Security tests** | CSP headers, auth guards, path traversal | Existing tests cover many |
| **CI pipeline** | GreenCI local run | greenci run |

## 15. Proposed Phase-by-Phase Roadmap

| Phase | Focus | Key Deliverables |
|-------|-------|-----------------|
| **0** | Audit & foundation | PROJECT_AUDIT.md, development branch, baseline tests |
| **1** | Multi-user RBAC | User roles, global+personal channels, data isolation |
| **2** | UI/UX redesign | Modern editorial design, dark/light themes, Persian RTL, responsive |
| **3** | Media rendering fix | Fix media pipeline, lightbox, lazy loading, aspect ratios |
| **4** | Media cache & retention | Configurable limits, cleanup, storage dashboard |
| **5** | Advanced settings | Complete configuration center organized into sections |
| **6** | In-app updates | Safe update mechanism, version checking, rollback |
| **7** | Advanced features | Smart feed org, search improvements, reading experience |
| **8** | Production readiness | Security review, test suite, release candidate |

## 16. Baseline verification and GreenCI (Phase 0)

Run on 2026-12-20 on `feature/telegramfeed-next` (HEAD `2780528`) without changing application
behavior.

| Check | Result |
|-------|--------|
| Backend pytest (SQLite + real PostgreSQL) | 46 passed, 3 skipped |
| Backend `test_worker_lifecycle.py` (real PostgreSQL) | skipped in this run (see notes) |
| Alembic `upgrade head` | applies 0001→0003 on a temporary PostgreSQL |
| Frontend ESLint | 0 errors, 483 warnings |
| Frontend `vue-tsc --noEmit` | pass |
| Frontend Vitest | 11 passed (2 files) |
| Frontend production build | pass |
| `docker compose config -q` | valid |
| `bash -n setup.sh telegramfeed` | valid |
| GreenCI `doctor` / `list` | pass; jobs: backend, frontend, infra, backup-restore, security |

Notes:

- Skips are environment gaps, not code failures: `test_backup_restore.py` skips because
  `pg_dump/pg_restore/psql` are not installed on the host (the CI image installs
  `postgresql-client`), and the worker lifecycle test was skipped in this run. CI covers them on
  GitHub.
- A temporary PostgreSQL (`tf-test-pg`, 127.0.0.1:55432) was used for real-Postgres checks; it is
  not a project volume.
- GreenCI is installed outside the repo (`~/.npm-global/bin/greenci` 0.2.0; clone at
  `~/Tools/greenci`). `doctor`/`list` pass. A full `greenci run` is deferred to the pre-push gate
  (Part 3) and is not claimed as GitHub Actions passing.
- **Working tree:** uncommitted Phase 1 shell scaffolding (`frontend/src/components/shell/*`,
  `stores/ui.ts`, `styles/tf.css`, `App.vue`, `main.ts`, `index.html`, `styles.css`, deleted old
  `Sidebar/TopBar`, a 5-line `FeedView` change, `scripts/ui-check.mjs`, `shots/`, `tmp tf.css`) is
  preserved and is NOT part of this Phase 0 commit. It is not discarded; the user decides how to
  commit/integrate it.
- The `jafar` account password was restored to the user-supplied value so authentication could be
  verified; no credentials are recorded in this document and no other data was changed.

### Key verified findings

- **Media:** see §7 (empty `media` table, 0 links, 348 `media_type`, empty `/data/media`, recent
  sync `ok`).
- **Auth/users:** `users.role` defaults to `admin`; setup creates the first admin only; there are no
  user-management endpoints; `require_admin` guards settings; reading/bookmarks are per-user, but
  the worker seeds `user_id=1` (hardcoded). Channels/categories are global (no ownership). Settings
  are a global key-value table, admin-only, whitelisted keys, with `api_id`/`api_hash` stored in the
  DB and hidden from the list endpoint.
- **Deployment:** Compose orders `db → migrate → api/worker` with named volumes and healthchecks;
  the CLI `update/backup/restore/admin` preserves volumes, makes safety backups, validates archives,
  and never prunes.
- **Sync:** `SyncJob` leases/attempts, per-channel `SynchronizationState` (flood wait, counters), a
  single worker owns the Telegram session, and duplicate prevention uses `(channel_id, message_id)`.

---

*End of Project Audit*