# Upgrading

This document covers upgrading an existing TelegramFeed installation. Production updates are
currently performed with the management CLI (`./telegramfeed update`). An in-app update system is
planned for a later phase (ADR-0003); until then, use the CLI.

## Before updating

1. Back up: `./telegramfeed backup backup-<date>.tar.gz`. Backups include the database, media,
   Telegram session, and `.env`; protect them as secrets.
2. Review the release notes and any migration notes for the target version.
3. Ensure Docker Engine and Docker Compose v2 are installed and healthy.
4. Note the current version and any custom `.env`/settings changes.

## Update procedure

```sh
./telegramfeed update
```

The CLI rebuilds the backend image (which builds the frontend), runs migrations via the `migrate`
step, waits for the API/worker, and verifies readiness. It preserves Docker volumes and does not
run prune/destructive volume commands. If migrations or readiness fail, the update aborts and the
logs point to the failing stage; restore from a backup if data integrity is at risk.

## Migrations

- Schema changes use Alembic; the `migrate` service runs `alembic upgrade head` before the API/worker
  start (Compose gates on successful completion).
- Migrations are forward-only in normal operation. Back up before upgrading; some changes may not
  be automatically reversible. Restore from a backup if a downgrade is required.
- Do not edit applied migrations; create new ones.

## Rollback / recovery

- If an update fails or misbehaves, restore the pre-update backup:
  `./telegramfeed restore backup-<date>.tar.gz` (the CLI also creates a safety backup before
  restoring). This restores the database, media, session, and optionally `.env`, then restarts and
  verifies.
- Reverting the image tag/source is an alternative only when the schema is compatible; otherwise
  restore the backup. Never delete volumes to "fix" an update.
- Keep the previous image/tag available where possible.

## v1 upgrades

- v1 installs upgrade via the same CLI/update path; migrations are additive/backward-compatible
  where possible. Preserve the existing database/media/session volumes.
- Back up first. The `jafar`/admin account and data remain; credentials are unchanged unless you
  reset them.
- After upgrading, verify: `/api/v1/health/ready`, feed/search, channel sync, media (if applicable),
  and login.

## Configuration and secrets

- Keep `.env` and secrets consistent across updates. Restoring a backup can restore `.env`; note
  that changing `SECRET_KEY` invalidates sessions.
- Do not commit `.env` or secrets. Backups contain secrets; store them securely.

## In-app updates (planned)

A future phase may add administrator-facing update checks/apply with artifact verification,
pre-update backups, maintenance mode, migration/restart/readiness checks, and rollback guidance.
It must never mount the Docker socket into the public API or expose arbitrary commands/branches
(ADR-0003). Until then, the CLI is the supported update path.