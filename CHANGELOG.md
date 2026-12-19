# Changelog

All notable changes to TelegramFeed are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/), and this project
adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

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
