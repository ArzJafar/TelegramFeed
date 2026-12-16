# TelegramFeed — Testing Strategy

## 1. Goals

- Verify backend business logic, API contracts, and database behavior without a real Telegram account.
- Verify frontend components, stores, API integration, user flows, RTL/LTR, and responsiveness.
- Validate Docker Compose deployment, migrations, backup/restore, and upgrades.
- CI runs without private Telegram credentials (Telegram integration is tested with mocks; optional real-account integration tests are opt-in).

## 2. Test Levels

| Level | Scope | Tooling | Telegram needed? |
|-------|-------|---------|------------------|
| Unit | Pure functions, normalization, validation | pytest (backend), Vitest (frontend) | No |
| Service | Business logic with mocked DB/Telegram | pytest | No (mocks) |
| API | Full HTTP endpoints, auth, pagination, errors | pytest (httpx/AsyncClient) | No |
| DB | Migrations, schema, indexes, constraints | pytest + Alembic offline/online | No |
| Auth | Login, logout, session, RBAC | pytest | No |
| Telegram integration | Telethon wrapper, FloodWait, dedup, edits | pytest with Telethon mocks | No (mocked) |
| Component | Vue components, props, events | Vitest + Vue Test Utils | No |
| Store | Pinia stores, state persistence | Vitest | No |
| API integration (frontend) | Service layer against mocked API | Vitest + MSV/vi.mock | No |
| User flow | End-to-end critical paths | Playwright (optional, post-MVP) | No |
| RTL/LTR | Direction, layout in Persian/English | Vitest + CSS checks | No |
| Responsive | Breakpoint behavior | Playwright / Vitest | No |
| Deployment | Compose config, health checks, migrations | shell + pytest | No |
| Fresh install / upgrade / backup-restore | Compose up, alembic, dump/restore | shell scripts | No |

## 3. Backend Testing

### 3.1 Unit tests
- Persian text normalization (ی/ي, ک/ك, ZWNJ, digits, punctuation/whitespace).
- Search query normalization.
- Media MIME validation and size limits.
- Settings, config loading.
- Utility functions (dates, encoding).

### 3.2 Service tests
- Feed query construction with filters/sorting/pagination.
- Search ranking (FTS + trigram).
- Bookmark and read-state transitions.
- Channel CRUD business rules (category reassignment on delete).
- Sync import/upsert logic (dedup, edits, grouped media) with in-memory message dicts.

### 3.3 API tests
- Every endpoint from docs/API_SPECIFICATION.md.
- Auth required / 401, admin required / 403.
- Validation errors (400), conflict (409), not found (404).
- Pagination envelope shape; sort/filter behavior.
- Error response envelope consistency.

### 3.4 Database tests
- Alembic migrations apply cleanly on empty and existing DB.
- Upgrade/downgrade of sample revisions.
- Indexes exist; unique constraints enforced; cascade deletes.
- Composite PK `(channel_id, message_id)`.

### 3.5 Authentication tests
- Login success/failure; password hashing; session creation/invalidation.
- Logout invalidates session.
- `/auth/setup` guard (only when no users).
- Protected routes return 401 without session.

### 3.6 Telegram integration tests (mocked)
- Telethon client wrapper connect/disconnect.
- Channel resolution by username/URL.
- `iter_messages` paging with `min_id`.
- FloodWaitError → backoff/retry.
- Connection recovery.
- Message normalization (grouped_id, content, timestamps).
- No real phone number, API ID, or Hash in tests.

### 3.7 Synchronization tests (mocked)
- Initial backfill; continuous from last id.
- Duplicate prevention.
- Edited-message upsert.
- Delected-message soft handling.
- Reconciliation recovers missed messages.
- Sync state persistence (last_sync_at, status, error).

### 3.8 Search tests
- PostgreSQL FTS + trigram ranking.
- Persian queries match normalized content.
- Original content not mutated.

## 4. Frontend Testing

### 4.1 Component tests
- Message card (read state, bookmark, media, link).
- Channel sidebar; category list.
- Filter bar; sort control.
- Search input; empty/loading/error states.
- Login form; settings form.

### 4.2 Store tests
- Auth store (login/logout/user).
- Feed store (pagination, filters, items).
- Channel/category stores.

### 4.3 API integration tests
- Service functions call `/api/v1/` endpoints (mocked).
- Request/response shape matches Pydantic schemas.
- Error handling from API responses.

### 4.4 User-flow tests (Vitest or Playwright)
- Log in → add channel → sync → view feed → mark read → bookmark → search.
- Category create/rename/delete; move channel.

### 4.5 RTL/LTR tests
- `dir=rtl` applied for Persian; `dir=ltr` for English.
- Layout mirrors correctly (sidebar position, text alignment).
- Vazirmatn font applied for Persian.

### 4.6 Responsive tests
- Sidebar collapses below breakpoint.
- Feed stacks on mobile.

## 5. Deployment Testing

- `docker compose config` validates.
- Health checks pass for api/db/worker.
- `alembic upgrade head` applies on fresh DB.
- Fresh install test (compose up → health → setup → login).
- Upgrade test (new image + migrations + restart).
- Backup and restore test (pg_dump + volumes).
- No secrets in built images (`.env`, session excluded).

## 6. Test Data & Secrets

- No real Telegram credentials, phone numbers, or session files in tests.
- Tests use environment variables with dummy values.
- An optional `tests/integration_telegram.sh` may run against a real account only when explicitly opted in (excluded from CI).

## 7. CI Execution

Backend: `ruff check`, `ruff format --check`, `pytest`.
Frontend: `npm run lint`/`eslint`, `vue-tsc --noEmit`, `npm run test`, `npm run build`.
Docker: `docker compose config`, image build.
Security: `pip-audit` or `safety`; Dependabot.

## 8. Acceptance Criteria

- CI green on every PR (lint + tests + builds).
- Backend unit + service + API coverage ≥ 80% on critical paths (auth, feed, sync, search).
- Frontend components + stores tested.
- No test requires a real Telegram account by default.
- Deployment tests pass on a clean Linux host with Docker.

## 2b. Real PostgreSQL & Worker Lifecycle (M10)

When `TEST_DATABASE_URL` is set, `tests/test_pg_integration.py` migrates a fresh PostgreSQL
database via Alembic and runs the full API flow (setup/login/category/feed/Persian search/
read/bookmark) against it, asserting the schema is migrated. `tests/test_worker_lifecycle.py`
verifies the sync-job queue: a pending job moves to a terminal status when the worker processes
it, and a subsequent pass ("restart") consumes a newly enqueued job. Both run in the `backend`
CI job against a PostgreSQL service container, and a dedicated `backup-restore` job validates
`pg_dump`/`pg_restore` into a fresh database (>=10 tables).

`tests/test_iframe_csp.py` (M9) verifies CSP `frame-ancestors` (default `'none'`/DENY vs a
trusted origin) and CORS origin parsing.
