# TelegramFeed — Technical Decisions

Record of important technical decisions. Each entry: context, options considered, chosen option, reason, trade-offs, date/status.

Decisions marked **[PENDING APPROVAL]** require user sign-off before implementation.

---

## D-001: Backend stack

**Context:** Choose the language/web framework/ORM for the backend API and worker.

**Options considered:**
1. Python + FastAPI + SQLAlchemy 2.x async + Pydantic v2 (preferred stack).
2. Python + Django + Django REST Framework.
3. Node.js + NestJS + Prisma/TypeORM.
4. Go + Gin/Ent.

**Chosen:** Option 1 — Python + FastAPI + SQLAlchemy 2.x async + Pydantic v2.

**Reason:** Matches the preferred stack; Telethon (Python) is the best-maintained Telegram client; FastAPI gives automatic OpenAPI; SQLAlchemy async + PostgreSQL is mature and well-supported; TG Reader (reference) validates this combination for Telegram reading.

**Trade-offs:** Python is not the fastest runtime, but the worker is I/O-bound (Telegram API + DB), so this is acceptable. Ties Telegram integration to Python.

**Date:** 2026-12-16 | **Status:** Accepted

---

## D-002: Database

**Context:** Choose the relational database.

**Options considered:**
1. PostgreSQL (preferred).
2. SQLite.
3. MySQL/MariaDB.

**Chosen:** Option 1 — PostgreSQL.

**Reason:** Required for full-text search (`to_tsvector`), trigram indexes (`pg_trgm`), JSONB (media metadata), and robust concurrency. Runs well on a single Linux server via Docker. SQLite (used by TGFeed) does not scale to concurrent web+worker access and lacks advanced search.

**Trade-offs:** Slightly heavier than SQLite; requires a dedicated container.

**Date:** 2026-12-16 | **Status:** Accepted

---

## D-003: Frontend stack

**Context:** Choose the frontend framework/build tool/styling.

**Options considered:**
1. Vue 3 + TypeScript + Vite + Tailwind CSS (preferred).
2. React + Next.js + Tailwind.
3. SvelteKit.

**Chosen:** Option 1 — Vue 3 + TypeScript + Vite + Tailwind CSS.

**Reason:** TG Reader validates Vue 3 + TS + Vite for this domain; Vite is fast and simple; Tailwind supports a custom dark/editorial design system; Vue's composition API fits small, focused components.

**Trade-offs:** None significant; Vue and React are both viable.

**Date:** 2026-12-16 | **Status:** Accepted

---

## D-004: Background processing

**Context:** How to run Telegram synchronization without blocking the API.

**Options considered:**
1. In-process async worker inside the FastAPI app (single process).
2. Separate worker process (same codebase, separate command).
3. Separate worker process + external queue (Redis/RabbitMQ).

**Chosen:** Option 2 — a separate worker process sharing the backend codebase, no external queue for MVP.

**Reason:** Keeps moving parts minimal (API + worker + Postgres). A separate process isolates long-running Telegram I/O from the API. An external queue is deferred until sync volume justifies it (TelegramFeed requirement: do not add Redis unless justified).

**Trade-offs:** Worker and API share the Telethon session file; access must be coordinated so only one process holds the Telegram connection at a time.

**Date:** 2026-12-16 | **Status:** Accepted

---

## D-005: Telegram client library

**Context:** Choose the Telegram API integration library.

**Options considered:**
1. Telethon (Python MTProto client).
2. Telethon via a separate daemon + custom RPC (TGFeed pattern).
3. Telegram web-preview scraping (`t.me/s/`, Telegram RSS pattern).
4. Official Bot API.

**Chosen:** Option 1 — Telethon directly, in-process/in-worker.

**Reason:** Telethon is actively maintained, supports public-channel iteration, message edits, grouped media, FloodWait handling, session persistence, and Docker/Linux. Web-preview scraping is too limited (recent messages only, no history). Bot API cannot read public-channel history. A separate daemon adds operational complexity without benefit.

**Trade-offs:** Requires a real Telegram API ID/Hash and interactive first-time authentication (phone code, optional 2FA). Session file must be protected.

**Date:** 2026-12-16 | **Status:** Accepted

---

## D-006: Message identity

**Context:** How to uniquely identify a Telegram message in the database.

**Options considered:**
1. `message_id` alone.
2. Composite `(channel_id, message_id)`.

**Chosen:** Option 2 — composite `(channel_id, message_id)`.

**Reason:** Telegram message IDs repeat across channels. TG Reader demonstrates the composite key correctly. TelegramFeed makes this the primary key of the posts table.

**Trade-offs:** Slightly more complex foreign keys; handled cleanly by SQLAlchemy/PostgreSQL.

**Date:** 2026-12-16 | **Status:** Accepted

---

## D-007: Media storage

**Context:** Where and how to store downloaded Telegram media.

**Options considered:**
1. Local disk (server volume) with configurable policy.
2. S3-compatible object storage (MinIO/SeaweedFS).
3. Do not download media; hotlink Telegram CDN.

**Chosen:** Option 1 — local disk with configurable size/retention/cleanup policy.

**Reason:** Single-server simplicity; no extra infrastructure (TG Archiver's SeaweedFS is overkill for MVP). Hotlinking (Telegram RSS) is fragile and depends on Telegram CDN availability.

**Trade-offs:** Disk usage must be managed; media is tied to the server.

**Date:** 2026-12-16 | **Status:** Accepted

---

## D-008: Search

**Context:** Full-text search implementation.

**Options considered:**
1. PostgreSQL full-text search (`to_tsvector`/`ts_rank`) + `pg_trgm` trigram indexes.
2. Elasticsearch / OpenSearch / Meilisearch.
3. Simple `ILIKE` substring search.

**Chosen:** Option 1 — PostgreSQL FTS + trigram, no separate search service.

**Reason:** Meets the requirement of not introducing a separate search service unless justified. PostgreSQL FTS handles ranking; trigram handles substring/Persian-ish matching. A normalization layer (Persian character variants, digits, ZWNJ) preserves original content while improving search.

**Trade-offs:** Persian FTS requires careful normalization and possibly custom dictionary/config; verified as feasible but needs testing.

**Date:** 2026-12-16 | **Status:** Accepted

---

## D-009: Authentication & sessions

**Context:** Initial authentication model.

**Options considered:**
1. Server-side sessions (cookie-based) with password hashing (bcrypt/argon2).
2. JWT access/refresh tokens.
3. No authentication (single-user, TG Reader pattern).
4. SSO/OIDC.

**Chosen:** Option 1 — server-side sessions, bcrypt/argon2 password hashing, single admin for MVP, schema future-compatible for multi-user.

**Reason:** Simplest secure model for a self-hosted single-admin app; works reliably inside iframes when cookies are SameSite=Lax/None+Secure as appropriate; avoids JWT statelessness/revocation complexity. SSO deferred to post-MVP.

**Trade-offs:** Session state is server-side (scales vertically, fine for single server). Multi-user and SSO are post-MVP.

**Date:** 2026-12-16 | **Status:** Accepted

---

## D-010: License

**Context:** Choose the project license.

**Options considered:**
1. Apache License 2.0 (product preference).
2. MIT License (existing repository LICENSE).
3. AGPL-3.0 (TG Archiver — rejected due to copyleft).

**Chosen:** **[PENDING APPROVAL]** Apache License 2.0.

**Reason:** Product identity states Apache 2.0 preference; permissive and organization-friendly. Existing repository carries an MIT LICENSE with no application code; switching is reasonable but must be confirmed because it changes the licensing of the skeleton.

**Trade-offs:** Apache 2.0 includes an explicit patent grant and requires NOTICE handling; slightly more verbose than MIT.

**Date:** 2026-12-16 | **Status:** Pending approval

---

## D-011: Iframe embedding security

**Context:** How to allow secure embedding in enterprise software.

**Options considered:**
1. Disable authentication for embedded mode (rejected — insecure).
2. Wildcard trusted origins (rejected — insecure).
3. Explicit `TRUSTED_EMBED_ORIGINS`, CSP `frame-ancestors`, scoped cookies, `APP_BASE_PATH`, reverse-proxy friendly.

**Chosen:** Option 3.

**Reason:** Keeps authentication enforced; no wildcard origins; documents SameSite/cookie limitations; works behind Nginx/Traefik.

**Trade-offs:** Embedding parent must be on a listed origin; cross-site cookie behavior varies by browser.

**Date:** 2026-12-16 | **Status:** Accepted

---

## D-012: Repository language / directory layout

**Context:** Monorepo layout for backend, frontend, docs, deployment.

**Chosen:** Single repository with `backend/`, `frontend/`, `docs/`, `deploy/`, `scripts/`, plus root `docker-compose.yml`, `Dockerfile`, `.env.example`, `.dockerignore`, `Makefile`.

**Reason:** Conventional, easy to navigate, keeps related docs and deployment together. Conforms to the proposed structure in the requirements.

**Date:** 2026-12-16 | **Status:** Accepted

---

## D-013: Migration tool

**Context:** How to manage database schema evolution.

**Options considered:**
1. Alembic (SQLAlchemy's official migration tool).
2. SQLAlchemy `create_all` / `init_db` (TG Reader pattern).
3. Raw SQL migration scripts.

**Chosen:** Option 1 — Alembic.

**Reason:** Versioned, reproducible migrations; supports autogenerate and explicit migrations; essential for upgrades on existing installations. TG Reader's `init_db` create-all is inadequate for production upgrades.

**Trade-offs:** Adds a dependency and migration files to maintain.

**Date:** 2026-12-16 | **Status:** Accepted

---

## D-014: License

**Context:** Choose the project license.

**Options considered:**
1. MIT License (existing repository LICENSE).
2. Apache License 2.0 (original product preference).
3. AGPL-3.0 (TG Archiver — rejected due to copyleft).

**Chosen:** Option 1 — MIT License.

**Reason:** The existing repository carries an MIT LICENSE and the project owner explicitly instructed to keep the MIT license for now and not change it without permission. Apache 2.0 remains a future preference to revisit if desired.

**Trade-offs:** MIT is more permissive and shorter than Apache 2.0; Apache 2.0 offers an explicit patent grant. Current choice follows the owner's instruction.

**Date:** 2026-12-16 | **Status:** Accepted (MIT kept per owner instruction)


---
