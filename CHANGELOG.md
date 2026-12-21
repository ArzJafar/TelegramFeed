# Changelog

All notable changes to TelegramFeed are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/), and this project
adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Phase 2 — Feed Experience & Media Rendering (2026-12-20)

#### Media retrieval & historical recovery (ADR-0001)
- Added `app/models/media_backfill_job.py` and migration `0004_media_backfill`: `media_backfill_jobs` table with states `pending`, `processing`, `downloaded`, `failed`, `unavailable`, `retry_scheduled`, plus lease/concurrency control.
- Added `app/services/media_backfill_service.py`: resumable, idempotent, lease-aware backfill with **automatic discovery** governed by a durable settings marker (`media_backfill_last_discovery_at`, `media_backfill_discovery_version`). Runs on API startup and periodically in the worker (bounded, idempotent, no duplicate jobs, no full-DB scan per cycle). Dedupes media by Telegram `file_id`, handles documents, re-downloads files missing from disk, and never downloads unsafe inline types (HTML/SVG).
- Hardened `app/telegram/sync.py` update path to (re)link media on existing posts and record errors instead of swallowing them; fixed media lookup by Telegram `file_id` (was incorrectly using the int PK).
- Worker (`app/worker/main.py`): handles `media_backfill` jobs, recovers stale backfill + sync leases on restart, runs bounded auto-discovery periodically, and enqueues a `media_backfill` SyncJob when pending jobs exist.
- API: `POST /api/v1/media/backfill` (discover + enqueue), `GET /api/v1/media/backfill/status` (stats by state), `GET /api/v1/media/backfill/jobs` (recent jobs), `GET /api/v1/media/{file_id}/meta` (public-facing media metadata excluding internal `storage_path`). Media served only to authenticated users; HTML/SVG served as `attachment` (never inline).
- Added missing media config vars to `app/core/config.py`: `media_download_concurrency`, `media_backfill_batch_size`, `media_backfill_max_attempts`, `media_backoff_base_seconds`, `media_backoff_max_seconds`, `media_backfill_discovery_interval_seconds` plus a startup `model_validator` validating required auth/media/host settings.
- Retry policy distinguishes FloodWait (deferred), temporary network failures (bounded exponential backoff with jitter), and permanent failures (message unavailable, unsupported MIME, size limit, missing metadata — no infinite retry). Downloads use an atomic temp-file + `os.replace` pattern (sync worker and backfill service) to avoid corrupt partial files on crash.

#### Media rendering
- `frontend/src/components/MessageCard.vue`: image (click-to-expand lightbox, `width`/`height` + `aspect-ratio` for zero layout shift), video (native player with expand-to-lightbox button via `Icon external`), audio/voice (native player with duration), documents (safe download link, no inline embedding of dangerous formats), read/unread badge, bookmark toggle, open-in-Telegram. `openLightbox` detects image vs video from `mime_type` and passes `type` through `lightboxItems`.
- `frontend/src/components/MediaLightbox.vue`: full-size image viewer plus `<video>` (controls, preload metadata, `loadeddata`/error handlers) with prev/next navigation, keyboard (Escape/arrows), close, loading and error states, accessible labels.
- `frontend/src/components/MediaRecoveryStatus.vue`: compact recovery status card (pending/processing/downloaded/failed/retryable counts + last activity) added to `DigestPanel`, using the existing RTL/dark-light design system.
- `frontend/src/stores/mediaRecovery.ts` + API client methods for backfill status/jobs/trigger.
- Loading, empty, and error states for media (missing, download-failed, unavailable).
- RTL/LTR, dark/light theme, responsive media presentation preserved from Phase 1.

#### Media security
- Media served only to authenticated users via `GET /api/v1/media/{file_id}`.
- Path-traversal prevention (`_resolve_safe_path`), MIME validation, size limits, `Content-Disposition: inline`, safe filenames; no absolute filesystem paths exposed; no arbitrary file-serving endpoint; HTML/SVG not auto-executed.

#### Tests
- Backend: 22 new tests in `tests/test_media_backfill.py` covering automatic discovery/idempotency, durable marker, claiming with lease, stale-lease recovery, download success/failure, FloodWait retry, unavailable messages, retry exhaustion, missing disk file re-download, dangerous MIME rejection, document download, sync insert/update media linking, media API auth (401/404), backoff jitter range, and media metadata endpoint. Full suite: 83 passed, 4 skipped.
- Frontend: MessageCard (image/video/audio/document/read/bookmark), MediaLightbox (hide/show, counter, navigation, error), and MediaRecoveryStatus (badges, last activity, loading, error) tests; 21 total, all pass.
- `vue-tsc --noEmit`, ESLint (0 errors), and `npm run build` pass.

### Phase 1 — UI/UX redesign (2026-12-20)
- Added the v2 shell (`AppRail`, `TopBar`, `DigestPanel`, `MobileTabBar`, `App.vue` grid), theme/direction persistence, and a standalone guest layout.
- Added the canonical `styles/tf.css` design system, numeric surface scale, focus/reduced-motion states, and fixed tokens.
- Added `CommandPalette` (Ctrl/Cmd+K, debounced search, channel jump), single `Toast`/`useToast`, and dynamic digest (unread total, top channels, catch-up, page-scoped mark-all).
- Integrated `FeedView` into the shell (removed duplicate rail/old page wrapper, added fetch/filter/pagination/shortcuts/palette wiring), and removed old `Sidebar`/`TopBar`.
- Added `docs/PHASE1_COMPLETION.md`; frontend build/typecheck/lint and 11 unit tests pass, 6/6 viewport and functional browser checks pass. Feed card/media rebuild deferred to Phase 2.

### Phase 0 — Audit & foundation (2026-12-20)
- Added `docs/PROJECT_AUDIT.md` verified findings (media backfill root cause, auth/settings/sync/deployment gaps) and ADRs `docs/decisions/0001–0004`.
- Added `docs/development.md`, `docs/configuration.md`, `docs/troubleshooting.md`, `docs/upgrading.md`.
- Recorded baseline verification (backend 46 passed/3 skipped, frontend 11 tests, lint 0 errors/483 warnings, typecheck/build/compose/script checks, GreenCI doctor/list). Full `greenci run` deferred to the pre-push gate.

### Fixed
- Backend: resolved Ruff TRY300/RUF100 findings and unified safe Telethon client disconnect in `app/telegram_cli.py`
- CI: declared `pydantic-settings` in runtime dependencies; backup/restore workflow installs full runtime + test deps
- CI: added migration validation, infra (Docker Compose + script + image build), and frontend (lint/typecheck/build) jobs

### Added
- Backend: real PostgreSQL backup/restore round-trip test
- Backend: validate dump archive before destructive restore
- CI: vulnerability scan (`pip-audit`) on backend dependencies

## [v1] - 2026-12-19

First stable checkpoint (commit `39f5d29`, tagged `v1`). Production-readiness work: Telegram sync
normalization fix (`mime_type`), surrogate channel IDs, media DTO, worker scheduler, readiness probe,
Docker Compose with migrate/wait/gate, setup.sh installer, `telegramfeed` management CLI, CSP/iframe
headers, RTL + Persian (Vazirmatn), Vue 3 frontend, media player, and CI hardening.

[Unreleased]: https://github.com/ArzJafar/TelegramFeed/compare/v1...HEAD
[v1]: https://github.com/ArzJafar/TelegramFeed/releases/tag/v1
