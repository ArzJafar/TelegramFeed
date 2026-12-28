# TelegramFeed — Database Schema

**Database:** PostgreSQL 16+
**Migration tool:** Alembic (SQLAlchemy)
**Schema management:** Versioned migrations only — no ad hoc `CREATE TABLE` at runtime.

## 1. Design Principles

- Message identity is the composite `(channel_id, message_id)` — Telegram message IDs repeat across channels, so `message_id` alone is never a primary key.
- Every mutable row tracks `created_at` and `updated_at` (UTC, timezone-aware).
- All user-facing text is stored in original form; a separate normalized search column/vector is used for search without mutating the original.
- Read/unread and bookmark state is per user (schema is future-compatible for multi-user; MVP has a single admin).
- Sync state is tracked per channel so the worker knows where to resume.
- Soft handling of deletions: posts are marked rather than hard-deleted when Telegram reports them removed (where supported).

## 2. Entity Definitions

### users
Purpose: Application users/authentication accounts. MVP: a single administrator.

| Field | Type | Null | Key | Notes |
|-------|------|------|-----|-------|
| id | BIGINT | NO | PK | autoincrement |
| username | VARCHAR(255) | NO | UQ | unique login name |
| email | VARCHAR(255) | YES | UQ | optional email |
| password_hash | VARCHAR(255) | NO | | bcrypt/argon2 hash |
| role | VARCHAR(50) | NO | | default `admin`; future: `reader` |
| is_active | BOOLEAN | NO | | default true |
| created_at | TIMESTAMPTZ | NO | | default now |
| updated_at | TIMESTAMPTZ | NO | | default now |

Indexes: PK(id), UQ(username), UQ(email).

### roles (future-compatible)
Purpose: Role definitions for RBAC.

| Field | Type | Null | Key | Notes |
|-------|------|------|-----|-------|
| id | BIGINT | NO | PK | autoincrement |
| name | VARCHAR(50) | NO | UQ | e.g. `admin`, `reader` |
| description | TEXT | YES | | |

### user_roles (future-compatible)
Purpose: Many-to-many user-role assignment.

| Field | Type | Null | Key | Notes |
|-------|------|------|-----|-------|
| user_id | BIGINT | NO | FK | users.id |
| role_id | BIGINT | NO | FK | roles.id |

PK(user_id, role_id).

### categories
Purpose: User-defined channel groupings (Technology, AI, Business, ...).

| Field | Type | Null | Key | Notes |
|-------|------|------|-----|-------|
| id | BIGINT | NO | PK | autoincrement |
| name | VARCHAR(255) | NO | | category name |
| slug | VARCHAR(255) | NO | UQ | URL-safe name |
| description | TEXT | YES | | internal note |
| user_id | BIGINT | YES | FK | users.id (nullable = system/default) |
| created_at | TIMESTAMPTZ | NO | | default now |
| updated_at | TIMESTAMPTZ | NO | | default now |

Indexes: PK(id), UQ(slug), IX(name), IX(user_id).
Rule: Deleting a category detaches its channels by setting `channels.category_id = NULL`; it never deletes channels and does not assign them to a hardcoded/default category.

### channels
Purpose: Registered Telegram public channels.

| Field | Type | Null | Key | Notes |
|-------|------|------|-----|-------|
| id | BIGINT | NO | PK | surrogate autoincrement primary key (stable, not the Telegram ID) |
| telegram_id | BIGINT | YES | UQ | Telegram channel ID (stored as absolute, e.g. -100...) |
| title | VARCHAR(255) | NO | | channel display name |
| username | VARCHAR(255) | YES | UQ | Telegram public username, nullable |
| url | VARCHAR(512) | YES | | canonical t.me URL |
| category_id | BIGINT | YES | FK | categories.id |
| description | TEXT | YES | | user internal note |
| is_enabled | BOOLEAN | NO | | default true; toggles sync |
| sync_auto | BOOLEAN | NO | | default true; continuous sync on/off |
| sync_history_limit | INTEGER | NO | | default 200; initial messages to fetch |
| last_sync_at | TIMESTAMPTZ | YES | | last successful sync |
| last_sync_status | VARCHAR(50) | YES | | `ok`, `error`, `rate_limited` |
| last_sync_error | TEXT | YES | | last error message |
| synced_message_id | BIGINT | YES | | last message_id synced (resume point) |
| avatar_url | VARCHAR(1024) | YES | | channel avatar media path/url |
| source | VARCHAR(20) | NO | | `web` (public channels via tgfeed) or `mtproto` (Telethon/private); default `web` in migration, existing channels with posts remain `mtproto` |
| created_at | TIMESTAMPTZ | NO | | default now |
| updated_at | TIMESTAMPTZ | NO | | default now |

Indexes: PK(id), UQ(username), UQ(telegram_id), FK(category_id).
Rule: `id` is a surrogate autoincrement, not the Telegram ID — the Telegram channel ID lives in `telegram_id`.

### posts
Purpose: Synchronized Telegram messages. Identity = (channel_id, message_id).

| Field | Type | Null | Key | Notes |
|-------|------|------|-----|-------|
| channel_id | BIGINT | NO | PK | FK channels.id |
| message_id | BIGINT | NO | PK | Telegram message ID |
| grouped_id | VARCHAR(100) | YES | IX | Telegram media-group id |
| sent_at | TIMESTAMPTZ | NO | IX | original message publish time (UTC) |
| content | TEXT | NO | | original message text/HTML, preserved unmodified |
| content_norm | TEXT | YES | IX | normalized copy for search |
| media_type | VARCHAR(50) | YES | | `photo`, `video`, `document`, `audio`, `voice`, `animation` |
| media_file_id | BIGINT | YES | FK | media.id ON DELETE SET NULL |
| views | INTEGER | NO | | default 0 |
| forwards | INTEGER | NO | | default 0 |
| replies | INTEGER | NO | | default 0 |
| is_edited | BOOLEAN | NO | | default false |
| edited_at | TIMESTAMPTZ | YES | | last edit time from Telegram |
| deleted_at | TIMESTAMPTZ | YES | | soft-delete marker |
| tg_link | VARCHAR(1024) | YES | | original Telegram post link |
| created_at | TIMESTAMPTZ | NO | | default now |
| updated_at | TIMESTAMPTZ | NO | | default now |

PK(channel_id, message_id). FK(channel_id) -> channels.id ON DELETE CASCADE; FK(media_file_id) -> media.id ON DELETE SET NULL.
Indexes: `(channel_id, sent_at)` composite, `sent_at`, `grouped_id`, `content_norm` (search; plus
PostgreSQL `pg_trgm` GIN index `ix_posts_content_norm_trgm`).

### media
Purpose: Metadata for downloaded Telegram media files.

| Field | Type | Null | Key | Notes |
|-------|------|------|-----|-------|
| id | BIGINT | NO | PK | autoincrement |
| file_id | VARCHAR(255) | NO | UQ | unique stored-file identifier |
| original_name | VARCHAR(512) | YES | | Telegram file name |
| mime_type | VARCHAR(100) | YES | | validated MIME type |
| size_bytes | BIGINT | NO | | file size |
| storage_path | VARCHAR(1024) | NO | | relative path under media volume |
| sha256 | VARCHAR(64) | YES | | deduplication hash |
| width | INTEGER | YES | | image/video width |
| height | INTEGER | YES | | image/video height |
| duration_sec | INTEGER | YES | | audio/video duration |
| thumbnail_path | VARCHAR(1024) | YES | | relative thumbnail path |
| source_url | VARCHAR(2048) | YES | | original Telegram CDN URL for web photos (retry source; never served to clients) |
| created_at | TIMESTAMPTZ | NO | | default now |

Indexes: PK(id), UQ(file_id), sha256 (dedup lookup), channel_id.
FK: `channel_id` -> channels.id ON DELETE SET NULL. Deleting a channel preserves media metadata as
an orphaned row (`channel_id = NULL`); file/volume cleanup is a separate retention concern.
Rule: No file is written without MIME validation and size-limit check.

### post_media
Purpose: Ordered media items per post (albums/galleries). Legacy `posts.media_file_id` remains as a
pointer to the first media item.

| Field | Type | Null | Key | Notes |
|-------|------|------|-----|-------|
| id | INTEGER | NO | PK | autoincrement |
| channel_id | BIGINT | NO | FK | part of composite FK to posts |
| message_id | BIGINT | NO | FK | part of composite FK to posts |
| position | INTEGER | NO | | 0-based order within the post |
| media_id | BIGINT | NO | FK | media.id ON DELETE CASCADE |

Constraints/indexes: UNIQUE(channel_id, message_id, position); FK(channel_id, message_id) ->
posts(channel_id, message_id) ON DELETE CASCADE; index on media_id.

### reading_states
Purpose: Per-user read/unread state per post.

| Field | Type | Null | Key | Notes |
|-------|------|------|-----|-------|
| user_id | BIGINT | NO | PK | FK users.id |
| channel_id | BIGINT | NO | PK | |
| message_id | BIGINT | NO | PK | |
| is_read | BOOLEAN | NO | IX | default false |
| updated_at | TIMESTAMPTZ | NO | | default now |

PK(user_id, channel_id, message_id). FKs cascade.
Indexes: PK composite, (user_id, is_read) for unread-count queries.

### bookmarks
Purpose: Per-user bookmarked posts.

| Field | Type | Null | Key | Notes |
|-------|------|------|-----|-------|
| user_id | BIGINT | NO | PK | FK users.id |
| channel_id | BIGINT | NO | PK | |
| message_id | BIGINT | NO | PK | |
| created_at | TIMESTAMPTZ | NO | | default now |

PK(user_id, channel_id, message_id). FKs cascade.

### synchronization_states
Purpose: Detailed per-channel sync telemetry.

| Field | Type | Null | Key | Notes |
|-------|------|------|-----|-------|
| channel_id | BIGINT | NO | PK | FK channels.id |
| last_attempt_at | TIMESTAMPTZ | YES | | last sync attempt |
| last_success_at | TIMESTAMPTZ | YES | | last successful sync |
| last_error | TEXT | YES | | last error message |
| error_count | INTEGER | NO | | default 0 |
| messages_fetched | INTEGER | NO | | default 0 |
| messages_inserted | INTEGER | NO | | default 0 |
| messages_updated | INTEGER | NO | | default 0 |
| flood_wait_until | TIMESTAMPTZ | YES | | resume after this time |

PK(channel_id). FK(channel_id) -> channels.id ON DELETE CASCADE.

### application_settings
Purpose: Key-value application configuration.

| Field | Type | Null | Key | Notes |
|-------|------|------|-----|-------|
| key | VARCHAR(255) | NO | PK | setting name |
| value | TEXT | YES | | setting value (JSON where structured) |
| description | TEXT | YES | | |
| updated_at | TIMESTAMPTZ | NO | | default now |

PK(key).

### audit_events
Purpose: Security-relevant action log (login, logout, channel add/remove, settings change).

| Field | Type | Null | Key | Notes |
|-------|------|------|-----|-------|
| id | BIGINT | NO | PK | autoincrement |
| user_id | BIGINT | YES | FK | users.id (nullable for system events) |
| action | VARCHAR(100) | NO | | e.g. `login`, `channel_add` |
| target | VARCHAR(255) | YES | | target entity |
| meta | JSONB | YES | | additional context (no secrets) |
| ip_address | VARCHAR(64) | YES | | |
| created_at | TIMESTAMPTZ | NO | | default now |

PK(id). FK(user_id) ON DELETE SET NULL. Indexes: action, created_at, user_id.
`meta` is `JSONB` on PostgreSQL and JSON on SQLite test databases; it must never contain secrets
(passwords, API hashes, session tokens). Audit rows are retained if a user is deleted (`user_id`
becomes NULL). Recorded actions include auth setup/login/failure/logout/profile changes,
category/channel mutations, sync/reconcile/backfill triggers, settings updates, and Telegram
setup/connection lifecycle.

### sync_jobs
Purpose: Durable worker job queue decoupling API requests from Telegram synchronization.

| Field | Type | Null | Key | Notes |
|-------|------|------|-----|-------|
| id | BIGINT | NO | PK | autoincrement |
| channel_id | BIGINT | YES | FK | channels.id ON DELETE SET NULL (added in migration 0006) |
| mode | VARCHAR(50) | NO | | `manual`, `reconcile`, `auto`, `media_backfill` |
| status | VARCHAR(50) | NO | | `pending`, `running`, `ok`, `failed` |
| requested_by | VARCHAR(255) | YES | | |
| error | TEXT | YES | | |
| attempts | INTEGER | NO | | default 0 |
| max_attempts | INTEGER | NO | | default 5 |
| run_after | TIMESTAMPTZ | YES | | retry backoff eligibility time |
| lease_until / lease_owner | TIMESTAMPTZ / VARCHAR(255) | YES | | worker lease |
| created_at / started_at / finished_at | TIMESTAMPTZ | NO / YES / YES | | |

Indexes: `(status, created_at)`, `(run_after, status)`.

### media_backfill_jobs
Purpose: Resumable lease-aware queue for historical media recovery of MTProto channels.

| Field | Type | Null | Key | Notes |
|-------|------|------|-----|-------|
| id | BIGINT | NO | PK | autoincrement |
| channel_id | BIGINT | NO | FK | channels.id ON DELETE CASCADE |
| post_message_id | BIGINT | NO | | Telegram message ID |
| status | VARCHAR(50) | NO | | `pending`, `processing`, `downloaded`, `failed`, `unavailable`, `retry_scheduled` |
| attempts / max_attempts | INTEGER | NO | | default 0 / 5 |
| error | TEXT | YES | | |
| run_after / lease_until | TIMESTAMPTZ | YES | | scheduling/lease |
| lease_owner | VARCHAR(255) | YES | | |
| media_id | BIGINT | YES | FK | media.id ON DELETE SET NULL |
| created_at / started_at / finished_at | TIMESTAMPTZ | NO / YES / YES | | |

Indexes: unique `(channel_id, post_message_id)` (`uq_media_backfill_jobs_channel_message`),
`(status, run_after)`, plus `channel_id` and `post_message_id` indexes.

## 3. Constraints & Business Rules

1. `(channel_id, message_id)` is the only stable post identity — never renumbered.
2. A channel's `username` is unique when present; channels without usernames can still be added by internal ID.
3. Deleting a category does NOT delete its channels; it sets `channels.category_id = NULL`.
4. Deleting a channel removes its posts (and cascade rows: `post_media`, `reading_states`,
   `bookmarks`), `synchronization_states`, and `media_backfill_jobs`. Historical `media` rows and
   `sync_jobs` history are preserved with `channel_id = NULL` (FK `ON DELETE SET NULL`).
5. Read/unread and bookmark rows exist per user; MVP creates exactly one admin user.
6. Media files are validated by MIME type and size before being written; no executable MIME types allowed.
7. `content` holds sanitized HTML for storage/rendering (web posts are allow-list sanitized on the
   server); `content_norm` holds the normalized search text.
8. `channels.source` selects the sync path: `web` uses tgfeed and never touches the Telethon client;
   `mtproto` uses Telethon. Web media IDs are deterministic (`web:{channel}:{message}:{position}`).
8. FloodWait: worker pauses the channel until `flood_wait_until`, then retries.

## 4. Indexes Summary (feed & search performance)

- `posts(channel_id, message_id)` — PK
- `posts(sent_at DESC)` — feed chronological ordering
- `posts(grouped_id)` — grouped media
- `posts(content_norm)` with `pg_trgm` / GIN — search
- `reading_states(user_id, is_read)` — unread counts
- `reading_states(user_id, channel_id, message_id)` — PK
- `channels(username)` — channel lookup
- `channels(category_id)` — category filtering
- `synchronization_states(channel_id)` — PK
- `categories(user_id)`, `categories(name)` — filtering/list
- `audit_events(created_at)`, `audit_events(user_id)`, `audit_events(action)` — retention/audit queries
- `sync_jobs(status, created_at)`, `sync_jobs(run_after, status)` — worker polling
- `media_backfill_jobs(status, run_after)` + unique `(channel_id, post_message_id)` — backfill queue

## 5. Entity-Relationship Diagram (Mermaid)

```mermaid
erDiagram
    users ||--o{ user_roles : has
    roles ||--o{ user_roles : assigned_to
    categories ||--o{ channels : contains
    users }o--|| categories : owns (nullable/system)
    channels ||--o{ posts : publishes
    channels ||--o{ synchronization_states : tracked_by
    channels ||--o{ media : owns_media
    posts }o--|| media : references
    posts ||--o{ reading_states : read_by
    posts ||--o{ bookmarks : bookmarked_by
    users ||--o{ reading_states : tracks
    users ||--o{ bookmarks : bookmarks
    users ||--o{ audit_events : triggers
```

### Relationship notes

- `users` — `roles`: many-to-many via `user_roles`.
- `categories` — `channels`: one category has many channels; a channel belongs to zero or one category.
- `channels` — `posts`: one channel publishes many posts (composite FK).
- `channels` — `synchronization_states`: one-to-one sync telemetry.
- `posts` — `media`: zero or one media per post (grouped media shares `grouped_id`).
- `posts` — `reading_states` / `bookmarks`: per-user state; composite key includes user.

## 6. Migrations

- Initial migration creates all tables/indexes (admin is created via the setup flow, not hard-coded).
- Migration 0005 adds `channels.source` (`web`/`mtproto`, default `web`, check constraint) and
  ordered `post_media`; migration 0006 aligns ORM/migration drift (`sync_jobs.channel_id` FK,
  `audit_events.meta` JSONB on PostgreSQL, missing indexes).
- Each subsequent schema change = a new Alembic revision with `upgrade`/`downgrade`.
- Migrations run at startup (one-shot) or via `alembic upgrade head` before the API serves requests.
- No `create_all` / `init_db` at runtime in production.
