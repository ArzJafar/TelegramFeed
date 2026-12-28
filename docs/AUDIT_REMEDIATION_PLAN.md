# Audit & Remediation Plan

Branch: `hardening/complete-audit-and-stabilization`
Started: 2026-12-28

This document tracks the independent hardening audit of TelegramFeed. Each finding
includes evidence (file/symbol), severity, remediation status, and verification.
Status values: `OPEN`, `IN_PROGRESS`, `FIXED`, `DEFERRED` (with reason), `BLOCKED`
(external credential/environment required).

## Phase 0 — Baseline & Inventory

- Branch verified clean except untracked `.perch/` (left untouched).
- Backend baseline: `133 passed, 4 skipped` with `backend/.venv/bin/pytest -q`.
- `vendor/tgfeed` pinned submodule at `7fd812b` (v1.2.6).
- Runtime defaults: `.env.example` / `setup.sh` generate `ENVIRONMENT=development`;
  Compose defaults `ENVIRONMENT=development`; production guards were not enforced.
- Existing tests use SQLite for most API/service tests and PostgreSQL-gated tests for
  migrations, worker lifecycle, and backup/restore (`TEST_DATABASE_URL`).

## Phase 1 — Critical Security

| ID | Finding | Evidence | Severity | Status |
|----|---------|----------|----------|--------|
| SEC-01 | SPA fallback path traversal: `FRONTEND_DIST / full_path` read arbitrary files | `backend/app/main.py` `spa_fallback` | Critical | FIXED |
| SEC-02 | CSP quoted origins (`'{origin}'`) produce invalid `frame-ancestors`; unvalidated origin values allow CSP injection | `backend/app/main.py` `CSPMiddleware` | High | FIXED |
| SEC-03 | Login/setup/Telegram verification endpoints have no brute-force rate limiting | `app/api/v1/auth.py`, `telegram.py` | High | FIXED |
| SEC-04 | First-run setup has a check-then-create race allowing multiple admins | `auth.py:setup`, `auth_service.py:create_admin` | High | FIXED |
| SEC-05 | Password change does not verify current password and does not invalidate existing sessions; session tokens stored in plaintext | `auth.py:update_me`, `user_service.py`, `models/user_session.py` | High | FIXED |
| SEC-06 | Production mode permits placeholder `SECRET_KEY`, wildcard origins, insecure defaults; installers generate `ENVIRONMENT=development` | `core/config.py`, `docker-compose.yml`, `.env.example`, `setup.sh` | High | FIXED |
| SEC-07 | Media MIME allowlist is weak (`application/*` downloaded; only svg/html forced to attachment; HTML/SVG MIME sniff risks) | `api/v1/media.py`, `media_backfill_service.py`, `telegram/sync.py` | High | FIXED |
| SEC-08 | Public preview silently retries direct without proxy, bypassing configured egress policy/privacy | `app/tgfeed/web_preview.py` | Medium | FIXED |
| SEC-09 | Telegram login flow logs out an existing authorized session and shares the live SQLite session file with the worker; `is_authorized` checks connection state not user authorization | `services/telegram_service.py` | High | FIXED |
| SEC-10 | Error messages from Telegram auth include raw external exception text; CORS production defaults include localhost origins | `telegram_service.py`, `main.py` | Medium | FIXED |
| SEC-11 | Unvalidated `sort`, date/query params; list limits unbounded on jobs/backfill endpoints | `api/v1/feed.py`, `search.py`, `sync.py`, `media.py` | Medium | FIXED |
| SEC-12 | Category delete reassigns channels to hardcoded category id `1`; PATCH silently ignores explicit nulls; category counts are always 0 | `api/v1/categories.py`, `category_service.py`, schemas | High | FIXED |

## Phase 2 — Backup, Restore, Installer & Ops Scripts

| ID | Finding | Evidence | Severity | Status |
|----|---------|----------|----------|--------|
| OPS-01 | Compose volume names in scripts assume `telegramfeed_media`; Compose default project prefix creates different names, so backup/restore can target missing volumes | `telegramfeed` volume_run/backup/restore, `docker-compose.yml` | Critical | FIXED |
| OPS-02 | Restore archive lists `./db.dump` but validator requires `^db\.dump$`; backups cannot be restored | `telegramfeed` `cmd_backup`/`cmd_restore` | Critical | FIXED |
| OPS-03 | Restore uses `compose cp ... telegramfeed-db:/...` (container name, not Compose service) | `telegramfeed` `cmd_restore` | Critical | FIXED |
| OPS-04 | Restore failure leaves API/worker stopped with no automatic recovery path | `telegramfeed` `cmd_restore` | High | FIXED |
| OPS-05 | Backups lack integrity checksums; media/session restore uses `rm -rf` without validating extracted directory shape | `telegramfeed` | Medium | FIXED |
| OPS-06 | Backup partial failure could still restart services without a trap; archive permissions/symlink handling insufficient | `telegramfeed` | Medium | FIXED |
| OPS-07 | `update` applies migrations without a pre-update database safety backup | `telegramfeed` `cmd_update` | Medium | FIXED |
| OPS-08 | Unused/broken `volume_run` helper; docs describe outdated compose/backup behavior | `telegramfeed`, docs | Low | FIXED |

## Phase 3 — Telegram, Sync & Media Pipeline

| ID | Finding | Evidence | Severity | Status |
|----|---------|----------|----------|--------|
| TG-01 | `_extract_media` uses `media.id` instead of the photo/document id and omits photo MIME type, producing empty `file_id`s | `app/telegram/message_normalizer.py` | Critical | FIXED |
| TG-02 | Sync uses `min_id` newest-first with a fixed limit, permanently skipping backlog older than the limit and never refreshing edited older messages | `app/telegram/sync.py` | High | FIXED |
| TG-03 | Rate-limit state writes nonexistent `SynchronizationState.last_sync_status`/`last_attempt_at` mismatch; errors can leave session dirty | `app/telegram/sync.py` `_mark_rate_limited` | High | FIXED |
| TG-04 | Media downloaded fully before size check | `sync.py`, `media_backfill_service.py` | Medium | FIXED |
| TG-05 | Read states hardcoded to `user_id=1` | `telegram/sync.py`, `tgfeed/sync.py` | Medium | FIXED |
| TG-06 | Backfill `has_pending_jobs` treats future-retry jobs as immediately pending, causing tight reschedule loops | `media_backfill_service.py` | Medium | FIXED |
| TG-07 | Backfill downloads explicit `application/*` types broadly; dangerous MIME list incomplete | `media_backfill_service.py` | High | FIXED |
| TG-08 | Worker exception handler marks jobs failed without honoring retry/backoff; unknown modes can be treated as reconcile | `worker/main.py` | Medium | FIXED |
| TG-09 | HTTP client per-request cleanup and preview fallback policy | `tgfeed/client.py`, `web_preview.py` | Low | FIXED |
| TG-10 | Telegram session/worker concurrency and web channel backlog limits | `telegram_service.py`, `tgfeed/sync.py` | Blocked (requires product decision/live Telegram) | OPEN |

## Phase 4 — Backend API, DB & Models

| ID | Finding | Evidence | Severity | Status |
|----|---------|----------|----------|--------|
| API-01 | Feed/search date query params typed `str` compared to datetime columns; `sort` uses arbitrary `getattr` | `api/v1/feed.py`, `search.py`, `feed_service.py`, `search_service.py` | High | FIXED |
| API-02 | Search normalizes punctuation-only queries to `%%` and returns the entire corpus | `telegram/normalizer.py`, `search_service.py` | High | FIXED |
| API-03 | Feed/search load all PostMedia links and all bookmarks for channels on a page; read states not scoped to page | `feed_service.py`, `search_service.py` | Medium | FIXED |
| API-04 | `/sync/status` omits channel `source`, always reporting default `mtproto`; category names not populated | `api/v1/sync.py` | Medium | FIXED |
| API-05 | Unbounded job list `limit` params; missing channel/category validation on create/update | `api/v1/sync.py`, `media.py`, `channels.py` | Medium | FIXED |
| API-06 | Settings UI writes DB settings that runtime never reads (env/config only) | `setting_service.py`, `settings.py`, docs | Medium | FIXED |
| API-07 | Model/migration drift: Integer vs BigInteger ids, default `source` mismatch (`web` DB vs `mtproto` model), `AuditEvent.meta` JSONB vs JSON, missing backfill unique constraint, no `0006` migration | `app/models/*`, `migrations/versions/*` | Medium | FIXED |
| API-08 | Category/channel delete and FK cleanup semantics; deleted channel leaves audit/media orphan expectations undocumented | services/routes | Medium | FIXED |
| API-09 | No audit logging for administrative/auth actions despite model | `app/models/audit_event.py` | Low | FIXED |

### Phase 4 implementation notes

- Validation: feed/search schemas and routes use `datetime` query parameters and the shared
  `SORT_QUERY_PATTERN`; invalid sort/date values return 422. Punctuation-only search queries
  normalize to empty and return an empty result set.
- Query scoping: feed/search relation loading (`post_media`, `reading_states`, `bookmarks`,
  channels/categories/media) is restricted to the exact `(channel_id, message_id)` keys on the
  current page.
- Models/migrations: shared `BigInt` variant keeps PostgreSQL `BIGINT` while allowing SQLite
  autoincrement in tests; migration `0006` adds `sync_jobs.channel_id` FK (`ON DELETE SET NULL`),
  converts `audit_events.meta` to `JSONB` on PostgreSQL, and adds missing indexes. Migration
  `0002` downgrade now refuses to drop unmappable (`telegram_id IS NULL`) channels.
- Deletion: deleting a channel removes its posts/read state/bookmarks/post-media/sync-state and
  backfill jobs, detaches media and sync-job history (`channel_id = NULL`), and is documented in
  `docs/DATABASE_SCHEMA.md`. Deleting a category detaches channels (`category_id = NULL`).
- Settings: runtime-configurable keys (`trusted_embed_origins`, `media_enabled`,
  `media_max_size_mb`, `sync_interval_seconds`, `sync_history_limit`) are validated on update,
  stored as DB overrides over the env/config baseline, and applied immediately in the API and at
  the start of each worker loop. Setting a value to `null` clears the override.
- Audit: auth/admin actions record `audit_events` rows without secrets (login failures, setup,
  logout, profile/password changes, category/channel CRUD, sync/backfill triggers, settings
  updates, Telegram setup/connection lifecycle).
- Verification: `backend/tests/test_backend_phase4.py` plus full backend suite
  (`167 passed, 4 skipped`) and `ruff check app migrations tests` clean.

## Phase 5 — Frontend

| ID | Finding | Evidence | Severity | Status |
|----|---------|----------|----------|--------|
| FE-01 | External avatar URLs are rejected by `safeAvatarUrl` while CSP `img-src` blocks them, leaving Telegram avatars blank | `utils/media.ts`, `components/ui/Avatar.vue`, `main.py` | Medium | OPEN |
| FE-02 | Password/profile update UI and API contract need current-password flow | `stores/auth.ts`, `pages/SettingsView.vue`, `api/client.ts` | Medium | OPEN |
| FE-03 | Load-more/filter race/footer state issues; duplicate per-channel/category requests | `stores/feed.ts`, feed components/pages | Medium | OPEN |
| FE-04 | Dead/unused components (`MessageCard.vue`, `ui/Dialog.vue` vs `base/BaseDialog.vue`, `SampleView.vue`) and duplicate Vazirmatn font assets | `frontend/src` | Low | OPEN |
| FE-05 | Frontend tests/typecheck/lint/build baseline and regressions | `frontend/package.json` | — | OPEN |

## Phase 6 — Performance, Docs, Testing, Release

| ID | Finding | Evidence | Severity | Status |
|----|---------|----------|----------|--------|
| PERF-01 | Feed/search query amplification and missing composite indexes | services, migrations | Medium | OPEN |
| DOC-01 | SECURITY/configuration/backup docs must match implemented behavior and limitations | `docs/*` | Medium | OPEN |
| TEST-01 | Add regression tests for each fixed finding; run backend/frontend suites and isolated backup/restore checks where tools are available | `backend/tests`, `frontend/src` | — | OPEN |
| REL-01 | Update CHANGELOG, clean working tree, phase commits, final delivery report with blocked external items | repo | — | OPEN |

## Blocked / Environment-Required Items

- Live Telegram MTProto login/verification, flood-wait behavior, and real channel sync
  require operator credentials and are not exercised here.
- Docker-image build / real Compose backup-restore rehearsal requires a Docker daemon and
  is performed only in an isolated disposable project (never against live volumes).
- CI dependency scanning and external PostgreSQL integration tests require
  `TEST_DATABASE_URL`/CI services not present in this environment unless available.
