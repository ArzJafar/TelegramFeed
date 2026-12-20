# Troubleshooting

Common issues and diagnostic steps. For deployment/installation details see `INSTALLATION.md`,
`DEPLOYMENT.md`, and `BACKUP_RESTORE.md`.

## Login: "Invalid credentials"

- Verify the username and password (the setup account is created by `./telegramfeed admin create`
  or the first-run setup; reset with `./telegramfeed admin reset-password`).
- Confirm the API/worker share the same database and that the session secret is stable
  (`SECRET_KEY`); changing it can invalidate sessions.
- Check `docker compose ps` and `./telegramfeed logs api` for errors.

## Media not appearing (verified issue)

Phase 0 verified: 348/439 posts have `media_type`, but the `media` table is empty (0 rows), 0 posts
have `media_file_id`, and `/data/media` is empty, despite recent successful syncs. Historical rows
were persisted without `Media` records/links and the incremental sync cursor is past them.

Checks:

- `GET /api/v1/feed` returns `media_type` but `media: null` for affected posts.
- `docker compose exec db psql -U telegramfeed -d telegramfeed -c "SELECT count(*) FROM media;"`
  → expect 0 until backfilled.
- `docker compose exec api ls -la /data/media` → empty.
- Worker logs for media download errors; confirm `MEDIA_ENABLED=true`, size limits, and that the
  worker has the Telegram session/media volume.

Resolution: Phase 2 adds a resumable backfill (ADR-0001) for posts with media but no link, and
hardens insert/update paths. Until then, such posts render as text/placeholder. Media that is
disabled, too large, missing on disk, or from an unavailable source shows an unavailable state.

## Synchronization not progressing

- `./telegramfeed logs worker`; check channel sync status/last error and `FloodWait` delays.
- Confirm Telegram API credentials and a valid session (`/data/session`).
- Ensure the worker can reach Telegram and the database; a single worker owns the session.
- Manual sync: use the API/CLI sync action; check `sync_jobs`/status.

## Database / migrations

- Ensure PostgreSQL is healthy (`docker compose ps db`, `pg_isready`).
- Apply migrations: `docker compose run --rm migrate` or `alembic upgrade head`.
- Back up before schema changes. Do not edit applied migrations; create a new one.
- If `migrate` fails, the API/worker should not start (Compose gate); inspect logs and restore from
  a backup if needed.

## Containers / health

- `docker compose ps` — check `db`, `migrate`, `api`, `worker` states.
- Health: `curl /api/v1/health` and `/api/v1/health/ready` (ready checks the database).
- Logs: `./telegramfeed logs api` / `logs worker` / `docker compose logs`.
- The API serves the built frontend; ensure the frontend was built/baked into the image.

## Backup / restore

- Use `./telegramfeed backup [file]` and `./telegramfeed restore <file>`; restore makes a safety
  backup and validates the archive before restoring.
- Backups include the database, media, Telegram session, and `.env`; protect them as secrets.
- Never drop volumes or prune volumes during normal operations.

## Frontend / tooling

- `npm run typecheck` / `npm run lint` / `npm run build` from `frontend/`.
- Backend: `ruff check`, `ruff format --check`, `pytest` (see `development.md`).
- GreenCI local runs have documented limitations (permissions, environments, OIDC, some caching,
  OS differences); a local pass is not a substitute for GitHub Actions after a push.

## Logs and diagnostics

- Structured logs are configured in `app/core/logging.py`; container logs via
  `docker compose logs` or the CLI.
- Never log passwords, tokens, verification codes, or session data.