# TelegramFeed — Development Roadmap

> **Implementation status:** Phase 0 (audit & foundation), Phase 1 (UI/UX redesign), and Phase 2
> (Feed Experience & Media Rendering) are complete. See `docs/PROJECT_AUDIT.md` §12.2/§15 for the
> Phase 0–8 mapping. M8 (full UI/UX polish), M9 (iframe hardening/CSP verified in deployment), and
> M10 (production readiness/security review) remain in progress. See the Phase B report for details.
>
> **Phase mapping:** the modernization brief defines Phase 0–8 (audit → UI/UX → feed/media → media cache → multi-user → advanced settings → updates → advanced features → production readiness), detailed in `docs/PROJECT_AUDIT.md` §12.2/§15. The M0–M10 milestones below are the earlier milestone plan; Phase 0 (audit & foundation) is complete. Phase 1 (UI/UX redesign) is complete. Phase 2 (feed experience & media rendering) is complete and approved.

Effort is expressed relatively: **S** (small), **M** (medium), **L** (large). These are estimates with explicit assumptions, not fixed dates.

---

## M0 — Research & Architecture (Phase A)

**Scope:** Reference research, repository inspection, product requirements, architecture, database design, API specification, security design, deployment plan, roadmap, documentation, approval gate.
**Dependencies:** None.
**Output:** All `docs/*` planning documents; repository structure; this roadmap.
**Acceptance criteria:** Phase A checklist (docs/RESEARCH.md...SECURITY.md...) complete; user approves plan.
**Tests:** None (planning only).
**Risks:** Scope creep; unverified technology assumptions.
**Effort:** M (Phase A).
**Gate:** User approval required before M1.

---

## M1 — Project Foundation

**Scope:**
- Repository structure (`backend/`, `frontend/`, `docs/`, `deploy/`, `scripts/`).
- Backend: FastAPI app, SQLAlchemy async engine, Alembic, Pydantic settings, logging, config.
- Frontend: Vue 3 + TS + Vite + Tailwind scaffold, API client, empty shell.
- Configuration: `.env.example`, Pydantic BaseSettings.
- Database connection; initial Alembic migration (users, channels, categories, posts, media, reading_states, bookmarks, sync_state, settings, audit).
- Docker Compose (api, worker, db), health checks, `.dockerignore`, `Dockerfile`.
- CI foundation: backend lint (ruff), backend tests, frontend type check, frontend build, Docker build.
- Basic `/health` and `/health/ready`.
**Dependencies:** M0 approved.
**Output:** Runnable but empty app; `docker compose up` starts services; health checks pass; CI passes on empty codebase.
**Acceptance criteria:** Fresh clone → `cp .env.example .env` → `docker compose up -d` → health checks pass; lint+tests pass in CI.
**Tests:** Skeleton test suites pass; Docker Compose config validation.
**Risks:** Docker/Node not available in this sandbox (validated in Phase B environment).
**Effort:** M.

---

## M2 — Authentication & Administration

**Scope:**
- Initial administrator setup (`/auth/setup`, guarded when users table empty).
- Secure login/logout, session cookie, password hashing (bcrypt/argon2).
- `/auth/me`, profile update.
- Protected API (session middleware); role-based admin guard.
- Application settings CRUD.
- Audit events for auth actions.
**Dependencies:** M1.
**Output:** Login works; unauthenticated requests to protected routes get 401; admin-only routes get 403 for non-admin.
**Acceptance criteria:** Admin can create account, log in, log out; session persists across browser refresh; settings editable.
**Tests:** Auth unit + API tests (login, logout, protected access, setup guard); no real Telegram.
**Risks:** Session cookie behavior in iframe (addressed in M9).
**Effort:** M.

---

## M3 — Telegram Integration

**Scope:**
- Telegram API_ID/API_HASH configuration.
- Telethon client wrapper with session persistence (`/data/session`).
- Connection management; single connection owner (worker).
- Public channel resolution by username, `t.me/`, `t.me/s/`, `@channelname`.
- Channel metadata fetch (title, username, avatar).
- FloodWait handling; retry/backoff; connection recovery.
- Credential validation endpoint.
**Dependencies:** M1, M2 (protected).
**Output:** Worker can connect to Telegram and resolve a public channel; sync status recorded.
**Acceptance criteria:** Valid API ID/Hash + channel resolves; invalid credentials give clear error; FloodWait triggers backoff.
**Tests:** Telethon mocks; no real Telegram account; FloodWait simulation.
**Risks:** First-time auth is interactive (phone code + 2FA) — documented, not automated.
**Effort:** M.

---

## M4 — Channel Management

**Scope:**
- Add/remove channels; enable/disable sync.
- Categories CRUD; move channels between categories.
- Manual sync trigger; sync status and error reporting per channel.
- Last successful sync time; `sync_auto`, `sync_history_limit`.
**Dependencies:** M2, M3.
**Output:** Channels list page; add-channel form; category management; sync status UI.
**Acceptance criteria:** Add a public channel; see metadata; toggle enable/disable; trigger manual sync; view errors.
**Tests:** Channel CRUD API tests; sync-status API; mock Telegram resolution.
**Risks:** Channel with no username; deleted/banned channels.
**Effort:** M.

---

## M5 — Message Synchronization

**Scope:**
- Initial history sync (configurable limit).
- Continuous incremental sync from last `message_id`.
- Periodic reconciliation for missed messages.
- Duplicate prevention `(channel_id, message_id)`.
- Edited-message updates (upsert).
- Deleted-message soft handling.
- Grouped media (`grouped_id`).
- Correct timestamps (UTC).
- Retry + FloodWait handling; sync state tracking.
**Dependencies:** M3, M4.
**Output:** Background worker keeps enabled channels synced; posts table populated; sync state accurate.
**Acceptance criteria:** New messages appear after sync; edits reflected; no duplicates; worker recovers after restart; rate limits respected.
**Tests:** Sync unit tests (dedup, edits, grouped media, backfill, reconciliation, FloodWait); no real Telegram.
**Risks:** Telegram rate limits; message ID gaps.
**Effort:** L.

---

## M6 — Unified Feed

**Scope:**
- Feed API with server-side pagination, chronological sort.
- Filters: channel, category, date, read/unread.
- Message cards: channel avatar/name, category, time, content, media preview, read state, bookmark, Telegram link.
- Original Telegram link; open in new tab.
- Read/unread state per post.
**Dependencies:** M2, M4, M5.
**Output:** Feed page; paginated list; filter controls; message card component.
**Acceptance criteria:** Paginated feed loads; filters work; sorting newest-first; read/unread toggles; link opens Telegram.
**Tests:** Feed API pagination/filter tests; component tests for cards.
**Risks:** Large feed queries — index on `sent_at`; keyset pagination considered.
**Effort:** M.

---

## M7 — Search, Bookmarks & Media

**Scope:**
- Full-text search (PostgreSQL FTS + `pg_trgm`) over normalized content.
- Persian normalization layer (ی/ي, ک/ك, ZWNJ, Arabic/Persian digits, punctuation/whitespace); original content preserved.
- Filters: channel, category, date range, read/unread.
- Bookmarks add/remove/list.
- Media metadata; media display; lazy download; storage policy (size limit, retention, cleanup).
**Dependencies:** M5, M6.
**Output:** Search page; bookmarks page/toggle; media viewer; media settings.
**Acceptance criteria:** Search returns ranked results incl. Persian queries; bookmarks persist; media displays with size/retention policy.
**Tests:** Search tests with Persian samples; bookmark API; media validation tests.
**Risks:** Persian FTS quality — requires real-world tuning; media disk usage.
**Effort:** L.

---

## M8 — UI/UX Completion

**Scope:**
- Full dark editorial theme (primary); light theme deferred.
- English LTR + Persian RTL at the design-system level (not isolated CSS fixes).
- Responsive layout (sidebar collapses on mobile).
- Loading, error, empty states.
- Accessibility: focus management, contrast, ARIA, keyboard navigation.
- Vazirmatn font (SIL OFL) for Persian + Latin.
**Dependencies:** M6, M7.
**Output:** Polished reading experience matching Feedly/Inoreader direction (reference only, not copied).
**Acceptance criteria:** RTL layout correct for Persian; responsive on mobile; WCAG-AA contrast; no broken states.
**Tests:** RTL tests; responsive layout tests; accessibility smoke tests.
**Risks:** RTL CSS complexity; font licensing verified (SIL OFL OK).
**Effort:** M.

---

## M9 — Enterprise Integration (iframe)

**Scope:**
- `PUBLIC_BASE_URL`, `APP_BASE_PATH`, `TRUSTED_EMBED_ORIGINS` settings.
- CSP `frame-ancestors` configuration.
- CORS restricted to explicit origins.
- Cookie SameSite handling (Lax standalone / None; Secure cross-site).
- Reverse proxy support (Nginx/Traefik); subpath deployment.
- Secure embedding documentation + limitations (third-party cookies, HTTPS).
**Dependencies:** M2, M8.
**Output:** App embeds in trusted iframe; auth still required; docs for enterprise admins.
**Acceptance criteria:** Embed works from listed origin; blocked from unlisted origin (CSP); no auth bypass.
**Tests:** CSP/header tests; base-path routing tests.
**Risks:** Third-party cookie blocking in some browsers — documented limitation.
**Effort:** M.

---

## M10 — Production Readiness

**Scope:**
- Security review (checklist in docs/SECURITY.md).
- Automated tests (backend + frontend) passing in CI.
- Docker production configuration; non-root; resource limits.
- Backup and restore procedure tested.
- Upgrade procedure tested.
- Documentation review (README, deployment, operations).
- Release preparation (tag, CHANGELOG).
**Dependencies:** M1–M9.
**Output:** Production-ready release; release notes.
**Acceptance criteria:** Fresh-install + upgrade + backup/restore tests pass; security checklist complete; CI green.
**Tests:** Full test suite; deployment tests (fresh install, upgrade, backup/restore).
**Risks:** Last-minute security findings.
**Effort:** L.

---

## Milestone Summary

| Milestone | Focus | Effort | Depends |
|-----------|-------|--------|---------|
| M0 | Research & Architecture (approval gate) | M | — |
| M1 | Foundation | M | M0 |
| M2 | Authentication & Administration | M | M1 |
| M3 | Telegram Integration | M | M1 |
| M4 | Channel Management | M | M2, M3 |
| M5 | Message Synchronization | L | M3, M4 |
| M6 | Unified Feed | M | M2, M4, M5 |
| M7 | Search, Bookmarks & Media | L | M5, M6 |
| M8 | UI/UX Completion | M | M6, M7 |
| M9 | Enterprise iframe Integration | M | M2, M8 |
| M10 | Production Readiness | L | M1–M9 |

**Total:** ~10 milestones; M5, M7, M10 are Large. Actual duration depends on team size and Telegram API rate-limit iteration.

**Future (post-MVP, documented not planned):** RSS/web sources, multi-user, SSO/OIDC, AI summarization, translation, semantic search, notifications, analytics, OPML, external object storage.
