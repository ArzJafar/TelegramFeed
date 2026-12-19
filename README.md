# TelegramFeed

**Your Personal News Stream.**

A self-hosted Telegram news reader and feed aggregator with a modern web interface.

TelegramFeed collects posts from public Telegram channels, stores and organizes them, and presents them in a clean, searchable, unified news-reader interface — so you can follow many Telegram channels without opening Telegram itself.

## Status

**Phase B — Implementation (in progress).** Core backend, database schema/migrations, API, authentication, channels/categories, background sync (worker), feed/search, media delivery, and a Vue 3 frontend are implemented and covered by tests.

See `docs/DEVELOPMENT_ROADMAP.md` for milestone status. Environment note: PostgreSQL and Docker are required for full runtime/integration; this sandbox lacks them, so backend tests use an in-process SQLite fixture and Alembic is validated in PostgreSQL offline mode.

## Product

- Public Telegram channel aggregation (by username, `t.me/`, `t.me/s/`, `@channelname`).
- Channel + category management, background synchronization, duplicate prevention.
- Unified chronological feed with server-side pagination, filters, and full-text search (incl. Persian).
- Bookmarks, read/unread tracking, media previews, original Telegram links.
- Authentication (admin setup, login, sessions), protected routes.
- Dark editorial theme with English LTR and Persian RTL support; responsive layout.
- Iframe embedding for enterprise portals (CSP `frame-ancestors`, trusted origins, base path).
- Docker Compose deployment: API + worker + PostgreSQL.

## Quick Installation

The installer generates a mode-`600` `.env` automatically, so you can start without editing any
secret file:

```bash
git clone git@github.com:ArzJafar/TelegramFeed.git
cd TelegramFeed
chmod +x setup.sh telegramfeed
./setup.sh
```

`setup.sh` will:
1. Check prerequisites (Docker/Podman, ports).
2. Generate `.env` (secrets included) — never commit it.
3. Start PostgreSQL, API and worker, and wait for `/api/v1/health/ready`.

Then complete Telegram authentication and create the admin account:

```bash
./telegramfeed telegram setup   # API ID / API Hash from https://my.telegram.org/apps
./telegramfeed admin create     # administrator username + password
./telegramfeed start
```

Open `http://localhost:8000` (port is `API_PORT` in `.env`, default `8000`).

The API binds only to `127.0.0.1`/compose port `8000`; PostgreSQL is **not** exposed to the host.

## Planned Installation (legacy)

```bash
cp .env.example .env   # fill in API_ID, API_HASH, SECRET_KEY, ...
docker compose up -d --build
```

Then complete Telegram authentication (API ID/Hash from my.telegram.org, phone code, optional 2FA), create the administrator account, and add channels.

Full setup instructions are in `docs/DEPLOYMENT.md`.

## Documentation

| Document | Path |
|----------|------|
| Project Plan | docs/PROJECT_PLAN.md |
| Research & Reference Comparison | docs/RESEARCH.md |
| Architecture | docs/ARCHITECTURE.md |
| Database Schema | docs/DATABASE_SCHEMA.md |
| API Specification | docs/API_SPECIFICATION.md |
| Security | docs/SECURITY.md |
| Deployment | docs/DEPLOYMENT.md |
| Development Roadmap | docs/DEVELOPMENT_ROADMAP.md |
| Technical Decisions | docs/DECISIONS.md |
| Testing Strategy | docs/TESTING_STRATEGY.md |
| UI/UX Specification | docs/UI_UX_SPECIFICATION.md |
| Contributing | CONTRIBUTING.md |

## License

MIT License (as present in the repository). License preference for the product is Apache License 2.0 subject to owner review; per owner instruction, MIT is currently kept and unchanged. See docs/DECISIONS.md D-014.

This project is built independently from the ground up; existing repositories are research references only and no code is copied.

## Repository

https://github.com/ArzJafar/TelegramFeed

## Contact / Issues

Report bugs and feature requests via GitHub issues. See CONTRIBUTING.md for the contribution workflow.
