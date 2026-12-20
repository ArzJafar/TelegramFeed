# Troubleshooting

Common issues and diagnostic steps. For deployment/installation details see `INSTALLATION.md`,
`DEPLOYMENT.md`, and `BACKUP_RESTORE.md`.

## Login: "Invalid credentials"

- Verify the username and password (the setup account is created by `./telegramfeed admin create`
  or the first-run setup; reset with `./telegramfeed admin reset-password`).
- Confirm the API/worker share the same database and that the session secret is stable
  (`SECRET_KEY`); changing it can invalidate sessions.
- Check `docker compose ps` and `./telegramfeed logs api` for errors.

## Media not appearing

Phase 0 verified: 348/439 posts have `media_type`, but historically the `media` table was empty,
0 posts had `media_file_id`, and `/data/media` was empty. Phase 2 adds a resumable historical media
backfill (ADR-0001) so such posts can be recovered without resetting sync cursors or re-syncing.

Checks:

- `GET /api/v1/feed` returns `media_type` but `media: null` for affected posts.
- `GET /api/v1/media/backfill/status` shows job counts by state (pending/downloaded/failed/unavailable/retry_scheduled).
- `GET /api/v1/media/backfill/jobs` lists recent jobs with errors and retry info.
- `docker compose exec db psql -U telegramfeed -d telegramfeed -c "SELECT count(*) FROM media;"`
  → number of recovered media rows.
- `docker compose exec api ls -la /data/media` → recovered files.
- Worker logs for media download errors; confirm `MEDIA_ENABLED=true`, size limits, and that the
  worker has the Telegram session/media volume.

Resolution:

1. Recovery is **automatic**: the API runs discovery on startup and the worker runs bounded discovery
   every 10 minutes. Existing installations with migration 0004 already applied begin recovering on
   the next start — no manual trigger and no re-run migration required. To force discovery now,
   call `POST /api/v1/media/backfill` (admin; idempotent; existing jobs are not duplicated).
2. Monitor `GET /api/v1/media/backfill/status` until `downloaded`/`failed`/`unavailable` counts
   stabilize and `pending` reaches 0. The feed shell shows a compact recovery status card
   (pending/processing/downloaded/failed/retryable + last activity).
3. Retry `failed`/`retry_scheduled` jobs (they are retried automatically with backoff; permanent
   failures are marked `unavailable`).
4. Media that is disabled, too large, missing on disk, or from an unavailable source shows an
   unavailable state in the feed.

Media that is disabled, too large, missing on disk, or from an unavailable source shows an
unavailable state in the feed.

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