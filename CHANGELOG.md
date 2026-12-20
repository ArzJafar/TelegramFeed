# Changelog

All notable changes to TelegramFeed are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/), and this project
adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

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
