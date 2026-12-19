# TelegramFeed — Operations

Operational reference for running TelegramFeed in production.

## Stack

| Service | Container | Purpose |
|---------|-----------|---------|
| db | `telegramfeed-db` | PostgreSQL 16 |
| migrate | (one-off) | Alembic schema migrations |
| api | `telegramfeed-api` | FastAPI backend (serves API + frontend) |
| worker | `telegramfeed-worker` | Background Telegram sync (Telethon) |

Volumes:
- `telegramfeed_db_data` — PostgreSQL data
- `telegramfeed_media` — downloaded media
- `telegramfeed_session` — Telethon session file

Only port `API_PORT` (default `8000`) is published. PostgreSQL is not exposed to the host or LAN.

## Management CLI

Use `./telegramfeed` from the project directory:

```bash
./telegramfeed status      # version, containers, health, migration revision
./telegramfeed start       # start all services
./telegramfeed stop        # stop services (data preserved)
./telegramfeed restart     # recreate containers to apply changed .env
./telegramfeed logs        # all logs; logs <svc> for one service
./telegramfeed doctor      # full diagnostics (never prints secrets)
./telegramfeed update      # rebuild images, migrate, recreate API/Worker
./telegramfeed backup      # mode-600 archive (DB + media + session + config)
./telegramfeed restore <file>   # restore (requires YES confirmation)
```

## Update procedure

```bash
./telegramfeed update
```

1. Verifies the current installation (DB running).
2. Builds new application images.
3. Ensures PostgreSQL is healthy.
4. Runs required migrations.
5. Recreates API and Worker using the new images.
6. Waits for API readiness.
7. Verifies Worker health.

Volumes are preserved. No images or build cache are pruned. If migration fails, the update is
reported as failed and the database may be partially migrated — restore from a backup.

Migration compatibility: reverting an application image does **not** reverse a database migration.
There is no automatic rollback of applied migrations. Test updates against a restored backup before
applying to production data.

## Doctor diagnostics

```bash
./telegramfeed doctor
```

Checks Docker/Compose, daemon permissions, Compose validity, `.env` presence/permissions, required
config keys, container states, API health/readiness, database readiness, **actual applied migration
revision** (queried from the database, not the source tree), volume mounts, media directory, session
directory, worker health, port conflicts, and version. Returns non-zero if issues are found.

## Backup

```bash
./telegramfeed backup [file]
```

Creates a mode-`600` archive with PostgreSQL (pg_dump -Fc), media, Telegram session (SQLite + WAL),
and `.env`. Stops API/Worker during the archive to protect against concurrent session writes. Fails
loudly if any component is missing.

## Restore

```bash
./telegramfeed restore <file>
```

Requires `YES` confirmation. Creates a safety backup first, stops API/Worker (keeps PostgreSQL up),
restores PostgreSQL via pg_restore, restores media and session into their volumes, restores `.env`
only if present in the archive, recreates services, and verifies readiness before reporting success.
The original backup is never deleted.

## Version and migration revision

```bash
./telegramfeed status
```

Shows the application version and the **actual applied migration revision** (from the
`alembic_version` table), alongside the source-tree migration head. These may differ if migrations
have not been applied.

## Reverse proxy (TLS / subpath)

Run behind Nginx or Traefik for TLS:
- Terminate TLS at the proxy; forward `X-Forwarded-Proto` and `X-Forwarded-Host`.
- Set `APP_BASE_PATH` for subpath deployment (e.g. `/news/`).
- For cross-site iframe embedding over HTTPS, set `SESSION_COOKIE_SAMESITE=None` and configure
  `TRUSTED_EMBED_ORIGINS`.

## Logs

```bash
./telegramfeed logs        # all services
./telegramfeed logs api    # API only
./telegramfeed logs worker # Worker only
./telegramfeed logs db     # PostgreSQL only
```

Logs are structured and never contain credentials, tokens, phone numbers, or session data.

## Data safety

Never run `docker system prune`, `docker builder prune`, or `docker volume rm` on TelegramFeed
volumes unless you intend to lose data. Use `./telegramfeed backup` before any maintenance.
