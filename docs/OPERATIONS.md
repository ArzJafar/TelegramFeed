# TelegramFeed — Operations

Operational reference for running TelegramFeed in production.

## Stack

| Service | Container | Purpose |
|---------|-----------|---------|
| tgfeed | `telegramfeed-tgfeed` | Internal-only public web-preview reader (RSS); no published port |
| db | `telegramfeed-db` | PostgreSQL 16 |
| migrate | (one-off) | Alembic schema migrations |
| api | `telegramfeed-api` | FastAPI backend (serves API + frontend) |
| worker | `telegramfeed-worker` | Background sync (tgfeed for public web channels, Telethon for private MTProto) |

Volumes:
- `telegramfeed_db_data` — PostgreSQL data
- `telegramfeed_media` — downloaded media
- `telegramfeed_session` — Telethon session file

Only port `API_PORT` (default `8000`) is published. PostgreSQL and tgfeed (`8080`) are not
exposed to the host or LAN.

## Management CLI

Use `./telegramfeed` from the project directory:

```bash
./telegramfeed status      # version, containers, health, migration revision
./telegramfeed start       # start all services
./telegramfeed stop        # stop services (data preserved)
./telegramfeed restart     # recreate containers to apply changed .env
./telegramfeed logs [svc]  # all logs; svc: api | worker | tgfeed | db | migrate
./telegramfeed doctor      # full diagnostics (never prints secrets)
./telegramfeed update      # init submodule, rebuild images (incl. tgfeed), migrate, recreate services
./telegramfeed backup      # mode-600 archive (DB + media + session + config)
./telegramfeed restore <file>   # restore (requires YES confirmation)
```

## Update procedure

```bash
./telegramfeed update
```

1. Initializes the `vendor/tgfeed` submodule if it is missing.
2. Verifies the current installation (DB running).
3. Builds new application images (including tgfeed).
4. Ensures PostgreSQL is healthy.
5. Runs required migrations.
6. Recreates tgfeed, API, and Worker using the new images.
7. Waits for API readiness.
8. Verifies Worker health.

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
config keys, container states, submodule presence, API health/readiness, database readiness,
**actual applied migration revision** (queried from the database, not the source tree), volume
mounts, media directory, session directory, worker health, tgfeed health on its internal port, port
conflicts, and version. Empty `API_ID`/`API_HASH` is reported as optional (private channels only)
and is not an issue. Returns non-zero if issues are found.

## Backup

```bash
./telegramfeed backup [file]
```

Creates a mode-`600` archive with PostgreSQL (pg_dump -Fc), media, Telegram session (SQLite + WAL),
and `.env`. Stops tgfeed/API/Worker during the archive to protect against concurrent session/media
writes. Fails loudly if any component is missing.

## Restore

```bash
./telegramfeed restore <file>
```

Requires `YES` confirmation. Creates a safety backup first, stops tgfeed/API/Worker (keeps
PostgreSQL up), restores PostgreSQL via pg_restore, restores media and session into their volumes,
restores `.env` only if present in the archive, recreates services, and verifies readiness before
reporting success. The original backup is never deleted.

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
./telegramfeed logs          # all services
./telegramfeed logs tgfeed   # public-channel sidecar
./telegramfeed logs api      # API only
./telegramfeed logs worker   # Worker only
./telegramfeed logs db       # PostgreSQL only
```

Logs are structured and never contain credentials, tokens, phone numbers, or session data.

## Public channels, tgfeed, and proxy

- Public channels (`source = "web"`) are fetched from the internal tgfeed service using its REST
  endpoint with `format=rss&cache_ttl=0`. tgfeed is built from the unmodified `vendor/tgfeed`
  submodule and runs as a non-root user on port 8080 inside the Compose network only.
- If `t.me` or Telegram CDN photo downloads require a proxy, set `HTTPS_PROXY` in `.env` and run
  `./telegramfeed restart`. If the proxy runs on the host, use `host.docker.internal` (or the host
  gateway IP), **not** `127.0.0.1`.
- If tgfeed is down, web channel syncs fail with a visible `last_sync_error` and retry on later
  sync cycles; existing posts stay available. When tgfeed recovers, syncs succeed and clear the
  error.
- Known limits: about 20 newest posts per fetch with no pagination; history grows forward from the
  first sync; `SYNC_HISTORY_LIMIT` does not apply; possible gaps after downtime are logged as a
  warning. Photos download into `MEDIA_ROOT` and failed downloads retry on the next web sync.

## Data safety

Never run `docker system prune`, `docker builder prune`, or `docker volume rm` on TelegramFeed
volumes unless you intend to lose data. Use `./telegramfeed backup` before any maintenance.
