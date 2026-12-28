# TelegramFeed — API Specification

**Base path:** `/api/v1/` (configurable via `APP_BASE_PATH` for subpath deployment).
**Style:** REST over JSON.
**Auth:** Server-side session cookie (`session_id`, HttpOnly, SameSite).
**Docs:** OpenAPI 3 via FastAPI (`/docs`, guarded in production).
**Errors:** Consistent envelope (see § Errors).

All timestamps are ISO 8601 UTC. Pagination is server-side; no endpoint returns an unbounded list.

---

## 1. Conventions

### Pagination
List endpoints accept:
- `page` (int, ≥1, default 1)
- `page_size` (int, 1–200, default 50)

Response envelope:
```json
{
  "items": [...],
  "total": 123,
  "page": 1,
  "page_size": 50,
  "pages": 3
}
```

### Sorting
`sort` parameter: field name, optionally prefixed `-` for descending. Default `-sent_at`.
Example: `sort=-sent_at` or `sort=title`.

### Filtering
Query parameters per endpoint (see below). Multiple filters AND-ed.

### Dates
`start_date` / `end_date` as ISO 8601 (e.g. `2026-01-01` or `2026-01-01T00:00:00Z`).

### Errors envelope
```json
{
  "error": {
    "code": "validation_error",
    "message": "Human-readable message",
    "details": null
  }
}
```
HTTP status reflects the error category (400, 401, 403, 404, 409, 429, 500).

---

## 2. Authentication

| # | Method | URL | Purpose | Auth |
|---|--------|-----|---------|------|
| A1 | POST | `/auth/login` | Create session (verify credentials) | None |
| A2 | POST | `/auth/logout` | Destroy current session | Session |
| A3 | GET | `/auth/me` | Return current user | Session |
| A4 | POST | `/auth/setup` | First-time admin creation (no existing users) | None (guarded) |
| A5 | GET | `/auth/status` | Public setup-required status | None |
| A6 | PATCH | `/auth/me` | Update email and/or password (password requires `current_password`) | Session |

**Login request body:** `{ "username": "...", "password": "..." }`
**Login response:** `{ "user": { "id", "username", "role" } }`
**Setup:** Only allowed when `users` table is empty; creates the first admin. Afterwards returns 403.
Password changes require `current_password`, rotate the session cookie, and invalidate all other sessions.
Auth and administrative mutations (category/channel CRUD, sync/backfill triggers, settings updates,
Telegram setup/connect lifecycle) are recorded in `audit_events` without secrets.

---

## 3. Users (MVP: self only)

| # | Method | URL | Purpose | Auth |
|---|--------|-----|---------|------|
| U1 | GET | `/users/me` | Current user profile | Session |
| U2 | PATCH | `/users/me` | Update own profile/password | Session |

Future: full user CRUD (multi-user, post-MVP).

---

## 4. Channels

| # | Method | URL | Purpose | Auth |
|---|--------|-----|---------|------|
| C1 | GET | `/channels` | List channels (with category, sync state) | Session |
| C2 | POST | `/channels` | Add a channel | Session (admin) |
| C3 | GET | `/channels/{id}` | Channel detail + sync state | Session |
| C4 | PATCH | `/channels/{id}` | Update (category, note, enable/disable, auto-sync, history limit) | Session (admin) |
| C5 | DELETE | `/channels/{id}` | Remove channel, posts/state, detach media & sync-job history | Session (admin) |
| C6 | POST | `/channels/{id}/sync` | Trigger manual synchronization | Session (admin) |
| C7 | GET | `/channels/{id}/sync-status` | Sync state, last attempt, errors | Session |

**C2 request body:**
```json
{
  "username": "@channelname",       // or public t.me/ or t.me/s/ URL
  "category_id": 1,
  "description": "user note",
  "sync_auto": true,
  "sync_history_limit": 200
}
```
Public usernames/links are normalized and default to `source = "web"` (tgfeed; no Telegram
credentials needed). Private/invite links (`t.me/+...`, `joinchat`, `/c/`) remain `source =
"mtproto"` and are resolved via Telethon when Telegram is configured. Response includes `source`.

**C2 response:** channel object including `sync_state`.

**C2/C4 validation:** `category_id` must reference an existing category (otherwise 400). Explicit
`null` is rejected (422) for non-nullable fields (`title`, `is_enabled`, `sync_auto`,
`sync_history_limit`); explicit null clears nullable `category_id`/`description`.

**C5 delete semantics:** deletes the channel's posts (and their `post_media`, `reading_states`,
`bookmarks`), sync state, and media-backfill jobs. Historical `media` rows and `sync_jobs` history
are preserved with `channel_id = NULL`. See `docs/DATABASE_SCHEMA.md`.

---

## 5. Categories

| # | Method | URL | Purpose | Auth |
|---|--------|-----|---------|------|
| CAT1 | GET | `/categories` | List categories | Session |
| CAT2 | POST | `/categories` | Create category | Session (admin) |
| CAT3 | PATCH | `/categories/{id}` | Rename / update description | Session (admin) |
| CAT4 | DELETE | `/categories/{id}` | Delete category; channels are detached (`category_id = NULL`) | Session (admin) |

---

## 6. Feed

| # | Method | URL | Purpose | Auth |
|---|--------|-----|---------|------|
| F1 | GET | `/feed` | Unified paginated feed | Session |

**Query params:** `page`, `page_size`, `sort`, `channel_id`, `category_id`, `start_date`, `end_date`, `is_read`, `bookmarked`, `search`.

**Response item:**
```json
{
  "channel_id": -100123,
  "message_id": 456,
  "grouped_id": null,
  "sent_at": "2026-01-01T12:00:00Z",
  "content": "...",
  "content_preview": "...",
  "media_type": "photo",
  "media": { "file_id", "original_name", "mime_type", "size_bytes", ... } | null,
  "media_items": [ /* ordered album/gallery items */ ],
  "media_list": [ /* alias of media_items */ ],
  "views": 100,
  "forwards": 5,
  "replies": 2,
  "is_read": false,
  "is_bookmarked": false,
  "tg_link": "https://t.me/channel/456",
  "channel": { "id", "title", "username", "source", "category": {...} }
}
```

---

## 7. Search

| # | Method | URL | Purpose | Auth |
|---|--------|-----|---------|------|
| S1 | GET | `/search` | Full-text search posts | Session |

**Query params:** `q`, `channel_id`, `category_id`, `start_date`, `end_date`, `is_read`, `page`, `page_size`, `sort`.

Search uses PostgreSQL FTS + trigram over normalized content; query is passed through the Persian normalization layer. Punctuation-only queries with no normalized content return an empty result set (`items: []`, `total: 0`, `pages: 0`). Invalid `sort`/date parameters return 422. Returns the same paginated envelope as `/feed`.

---

## 8. Posts (read/unread, bookmarks)

| # | Method | URL | Purpose | Auth |
|---|--------|-----|---------|------|
| P1 | PATCH | `/posts/read` | Batch mark read/unread | Session |
| P2 | POST | `/posts/bookmark` | Bookmark a post | Session |
| P3 | DELETE | `/posts/bookmark` | Unbookmark a post | Session |

**P1 body:** `{ "posts": [{"channel_id":..,"message_id":..}], "is_read": true }`
**P2 body:** `{ "channel_id":.., "message_id":.. }`

---

## 9. Media

| # | Method | URL | Purpose | Auth |
|---|--------|-----|---------|------|
| M1 | GET | `/media/{file_id}` | Serve stored media file | Session |

Media delivered with validated `Content-Type`; `Content-Disposition: inline` for images/video, `attachment` for documents/audio. Path traversal blocked (file_id maps to stored relative path only).

---

## 10. Synchronization

| # | Method | URL | Purpose | Auth |
|---|--------|-----|---------|------|
| SY1 | GET | `/sync/status` | Global sync overview (per-channel states) | Session (admin) |
| SY2 | POST | `/sync/reconcile` | Trigger full reconciliation | Session (admin) |

---

## 11. Settings

| # | Method | URL | Purpose | Auth |
|---|--------|-----|---------|------|
| ST1 | GET | `/settings` | List application settings | Session (admin) |
| ST2 | PATCH | `/settings/{key}` | Update a setting | Session (admin) |

Runtime-configurable keys (validated on PATCH; unknown keys return 400, invalid values 422):
`trusted_embed_origins`, `media_enabled`, `media_max_size_mb` (1–10240),
`sync_interval_seconds` (60–604800), `sync_history_limit` (1–10000).
Values stored in the database override the env/config baseline at runtime; `{"value": null}` clears
the override and re-inherits the baseline. See `docs/configuration.md` for precedence details.

---

## 12. Health

| # | Method | URL | Purpose | Auth |
|---|--------|-----|---------|------|
| H1 | GET | `/health` | Liveness | None |
| H2 | GET | `/health/ready` | Readiness (DB + worker reachable) | None |

---

## 13. Error Cases (common)

| Code | HTTP | Meaning |
|------|------|---------|
| `auth_required` | 401 | Missing/invalid session |
| `forbidden` | 403 | Insufficient role / setup already done |
| `not_found` | 404 | Resource does not exist |
| `validation_error` | 400 | Invalid request body/params |
| `conflict` | 409 | Duplicate (e.g. channel already added) |
| `rate_limited` | 429 | Too many requests |
| `sync_error` | 502 | Telegram sync failed (see `last_sync_error`) |
| `internal_error` | 500 | Unexpected server error |

---

## 14. Security Notes

- Session cookie: `HttpOnly`, `SameSite=Lax` (standalone); `SameSite=None; Secure` only when behind HTTPS and explicitly configured for cross-site iframe.
- `TRUSTED_EMBED_ORIGINS` limits which origins may embed; CSP `frame-ancestors` mirrors it.
- CORS restricted to explicit origins (no wildcard with credentials).
- Telegram API ID/Hash and session never returned by any endpoint.
- No endpoint exposes phone numbers, session strings, or auth codes.
