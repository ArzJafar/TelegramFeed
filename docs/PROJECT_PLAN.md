# TelegramFeed — Project Plan

**Product:** TelegramFeed — A self-hosted Telegram news reader and feed aggregator.
**Tagline:** Your Personal News Stream.
**Repository:** https://github.com/ArzJafar/TelegramFeed
**License preference:** Apache License 2.0 (subject to dependency and compatibility review).
**Current status:** Phase A (research, architecture, planning). Not yet implemented.

---

## 1. Product Vision

TelegramFeed is a self-hosted Telegram news and content aggregation platform. Its primary purpose is to collect posts from public Telegram channels, store and organize them, and present them in a clean, searchable, unified news-reader interface.

The system runs on an organizational server, preferably via Docker Compose, and supports two access modes:

1. Standalone web application through its own URL.
2. Embedded inside existing enterprise software through an iframe.

TelegramFeed is independent of WordPress, Gravity Forms, or any CRM/ERP platform. It installs on a normal Linux server without a complex infrastructure stack and is designed to be installable, understandable, and maintainable by other developers.

---

## 2. Target Users

- Teams and organizations that follow many public Telegram channels and want a unified news reader.
- Self-hosters who want data sovereignty and do not want to rely on cloud feed readers.
- Enterprise integrators who need to embed a news-reading widget inside an internal portal via iframe.

---

## 3. Scope

### In scope (MVP — first release)

- Public Telegram channels only (by username, `t.me/`, `t.me/s/`, `@channelname`).
- Add/remove/enable-disable channels; assign category; internal note; manual sync.
- Background message synchronization with initial configurable history and continuous updates.
- Duplicate prevention via `(channel_id, message_id)` identity.
- Edited-message updates; deleted-message handling where supported.
- Grouped media handling; correct timestamps.
- Unified chronological feed with server-side pagination.
- Filter by channel, category, date, read/unread state; search message text/channel name/category.
- Bookmarks; mark read/unread; open original Telegram post; view media.
- Categories: create, rename, delete, move channels between categories.
- PostgreSQL full-text search + trigram, with Persian text-normalization layer.
- Media: photos/videos/documents/audio/voice/animated/grouped; local storage; lazy download; configurable size/retention policy.
- Authentication: initial administrator setup, secure login, password hashing, sessions, logout, protected routes, role-based authorization.
- Dark theme (primary), English LTR and Persian RTL support, responsive layout.
- Docker Compose deployment: API + worker + PostgreSQL; health checks; volumes; migrations; non-root where practical.
- Iframe embedding support: CSP `frame-ancestors`, `APP_BASE_PATH`, `TRUSTED_EMBED_ORIGINS`, reverse-proxy friendly.
- Security: secret management, input validation, XSS/CSRF/SQLi/SSRF mitigations, security headers, no credential logging.
- CI/CD: GitHub Actions (lint, tests, builds, dependency checks).
- Documentation: README, architecture, database, API, security, deployment, roadmap, decisions, testing, UI/UX, contributing.

### Out of scope (future — documented, not implemented in MVP)

- Private-channel access (requires user bot/membership; explicitly not bypassed).
- RSS/Atom/web sources.
- Multi-user support beyond a single administrator (schema is future-compatible).
- SSO/OIDC.
- AI summarization, translation, semantic search.
- Notifications, analytics, OPML import/export.
- Redis/RabbitMQ/MinIO/S3 as required infrastructure (added only if justified).
- Elasticsearch or separate search service.

---

## 4. Functional Requirements (Summary)

| ID | Requirement |
|----|-------------|
| F1 | Add/remove/enable-disable public Telegram channels by username or URL. |
| F2 | Organize channels into user-configurable categories. |
| F3 | Background sync: initial history + continuous + periodic reconciliation. |
| F4 | Duplicate prevention; edited-message updates; grouped media. |
| F5 | Unified chronological feed with server-side pagination. |
| F6 | Filter by channel/category/date/read-unread; full-text search. |
| F7 | Bookmarks; read/unread toggle; original Telegram link; media preview. |
| F8 | Authentication: admin setup, login, sessions, logout, protected routes. |
| F9 | Persian RTL + English LTR UI; dark theme; responsive. |
| F10 | Iframe embedding with CSP and trusted origins. |
| F11 | Docker Compose deploy; PostgreSQL + media + session persistence. |

---

## 5. Non-Functional Requirements

| Category | Requirement |
|----------|-------------|
| Deployment | Docker Compose on a standard Linux server; three services max (API, worker, Postgres). |
| Security | No secrets in images/commits; hashed passwords; scoped sessions; CSP; input validation; no credential logging. |
| Performance | Server-side pagination; lazy media; index-supported search and feed queries. |
| Reliability | Retry/backoff; FloodWait handling; connection recovery; sync status tracking. |
| Maintainability | Alembic migrations; typed code; documented decisions; conventional commits. |
| Accessibility | RTL/LTR first-class; high-contrast dark theme; loading/error/empty states. |
| Observability | Structured logging; health checks; sync status and error reporting. |

---

## 6. MVP Definition

The MVP is a single-administrator, self-hosted Telegram public-channel news reader deployable via Docker Compose, with:

- Auth (admin login), channel + category management, background sync, unified paginated feed, search, bookmarks, read/unread, media display, dark RTL/LTR UI, iframe-ready embedding, health checks, and CI.

Success criteria: a non-developer can run `git clone`, `cp .env.example .env`, `docker compose up -d`, complete Telegram authentication, add a channel, and read posts in the web UI.

---

## 7. Major Risks

| Risk | Mitigation |
|------|------------|
| Telegram API rate limits / FloodWait | Exponential backoff, request throttling, sync status tracking, respect Telegram ToS. |
| Public-channel access restrictions | Document clearly; only public channels; no bypassing access controls. |
| Telegram session file exposure | Store session outside image in a volume; never log/commit it; restrict file permissions. |
| Web-preview fragility | Use MTProto (Telethon), not `t.me/s/` scraping, as primary integration. |
| Persian search quality | Normalization layer + PostgreSQL `pg_trgm`; test with real Persian samples. |
| Iframe cookie/auth issues | Document SameSite/ CSP limits; do not disable auth; recommend same-site or proxy deployment. |
| License compatibility | Apache 2.0 target; review all dependencies; avoid AGPL. |
| Environment lacks Docker/Node in this sandbox | Phase A produces docs + structure; implementation validated in a proper environment. |

---

## 8. Development Milestones

M0 — Research & Architecture (this phase) → approval gate.
M1 — Project Foundation (repo structure, backend/frontend foundation, config, DB, migrations, Docker Compose, health checks, CI).
M2 — Authentication & Administration (admin setup, login, sessions, protected API, settings).
M3 — Telegram Integration (credentials, Telethon client, session persistence, channel resolution, metadata).
M4 — Channel Management (add/remove/enable-disable, categories, manual sync, sync status/errors).
M5 — Message Synchronization (initial history, background worker, updates, reconciliation, dedup, edits, retries).
M6 — Unified Feed (feed API, pagination, chronological sort, filters, cards, original links, read/unread).
M7 — Search, Bookmarks & Media (search, Persian normalization, bookmarks, media metadata/display/storage policy).
M8 — UI/UX Completion (dark theme, responsive, RTL/LTR, loading/error/empty states, accessibility).
M9 — Enterprise Integration (iframe, CSP, base path, reverse proxy, secure embedding docs).
M10 — Production Readiness (security review, tests, Docker prod config, backup/restore, upgrade, docs, release).

Each milestone includes scope, tasks, dependencies, output, acceptance criteria, tests, risks, and relative effort (see docs/DEVELOPMENT_ROADMAP.md).

---

## 9. Acceptance Criteria (MVP)

- [ ] Fresh `docker compose up -d` starts API, worker, and PostgreSQL; health checks pass.
- [ ] Admin can create account, log in, and access protected API.
- [ ] Admin can add a public Telegram channel and trigger a sync; sync status and errors visible.
- [ ] Synced messages appear in a unified paginated feed, newest first.
- [ ] Feed supports channel/category/date/read-unread filters and full-text search (incl. Persian).
- [ ] Messages can be bookmarked and marked read/unread.
- [ ] Original Telegram link and media previews work.
- [ ] UI is dark-themed, responsive, and supports English LTR and Persian RTL.
- [ ] App can be embedded in an iframe with CSP/trusted-origins config.
- [ ] No secrets committed; session and media data persist across container recreation.
- [ ] CI runs lint + tests + builds without private Telegram credentials.
- [ ] Alembic migrations apply cleanly on fresh and existing databases.

---

## 10. Phase A Output Checklist

- [x] Repository inspected (empty skeleton: README, MIT LICENSE, Python .gitignore).
- [x] Four reference projects studied; feature matrix documented (docs/RESEARCH.md).
- [x] Technology choices justified (docs/DECISIONS.md).
- [x] Product scope and MVP defined (this document).
- [x] Architecture designed (docs/ARCHITECTURE.md).
- [x] Database schema designed (docs/DATABASE_SCHEMA.md).
- [x] API specification prepared (docs/API_SPECIFICATION.md).
- [x] Telegram integration strategy defined.
- [x] Synchronization strategy defined.
- [x] Media, search, Persian RTL/LTR strategy defined.
- [x] Security model and iframe approach documented (docs/SECURITY.md).
- [x] Docker deployment documented (docs/DEPLOYMENT.md).
- [x] Repository structure proposed.
- [x] Testing strategy prepared (docs/TESTING_STRATEGY.md).
- [x] CI/CD strategy prepared.
- [x] Milestones defined (docs/DEVELOPMENT_ROADMAP.md).
- [x] Risks and open questions documented.
- [ ] Application feature implementation NOT started (Phase A only).

**Next step:** Request user approval to begin Phase B (implementation).
