# TelegramFeed — Backup and Restore

## Overview

`./telegramfeed backup` creates a mode-`600` archive containing:
- PostgreSQL database (consistent `pg_dump -Fc`)
- Media files (`telegramfeed_media` volume)
- Telegram session directory (`telegramfeed_session` volume, SQLite + WAL)
- `.env` configuration
- `manifest.sha256` checksum manifest for the components above

Backups contain secrets (including the Telegram session file) and must be treated as secrets.

`./telegramfeed restore` restores all of the above and requires explicit confirmation.

## Backup

```bash
./telegramfeed backup
# -> backup-20261219-100000.tar.gz (mode 600)

./telegramfeed backup my-backup.tar.gz
```

### Behavior

- Creates a secure temporary directory (mode `700`).
- Stops API and Worker so the Telegram session (SQLite + WAL) and media are not concurrently
  written. PostgreSQL stays up for the consistent `pg_dump`.
- Resolves the actual Compose volume names (including project-prefixed volumes) instead of
  assuming unprefixed names.
- Dumps the database, tars media and session volumes via helper containers, copies `.env`.
- Validates that every required component is present; **fails loudly** if any is omitted.
- Writes the archive atomically (`*.partial.*` then rename), sets permissions to `600`, and
  restarts the stopped services via an EXIT trap even when a step fails.
- Computes SHA-256 checksums for all components into `manifest.sha256`.
- Cleans up the temporary directory and prints a summary (no secrets).

### Archive contents

```
db.dump          # PostgreSQL custom-format dump
media.tgz        # media volume tarball
session.tgz      # session volume tarball (SQLite session + WAL)
env.backup       # .env configuration (mode 600 inside archive)
manifest.sha256  # SHA-256 checksums for the four files above
```

## Restore

```bash
./telegramfeed restore backup-20261219-100000.tar.gz
```

### Behavior

1. Validates the archive is a readable gzip tarball.
2. Inspects contents; rejects unsafe paths, traversal (`..`, absolute paths), symlinks,
   duplicate entries, and unexpected member names. Legacy archives with `./`-prefixed members
   are accepted.
3. Requires explicit `YES` confirmation before overwriting data.
4. Creates a safety backup of the current installation when PostgreSQL is running; aborts before
   changing data if that safety backup fails.
5. Verifies `manifest.sha256` checksums and validates nested media/session tarballs (expected
   top-level directory, no traversal or symlinks) before touching live data. Legacy archives
   without a manifest print a warning and skip checksum verification.
6. Stops API and Worker (keeps PostgreSQL available).
7. Ensures PostgreSQL is running, copies the dump into the `db` Compose service, validates it
   with `pg_restore -l`, then restores via `pg_restore --clean --if-exists --no-owner`.
8. Restores media files into the resolved media volume using staging + replacement.
9. Restores the Telegram session into the resolved session volume (worker stopped, no
   concurrent writes, files chmod `600`).
10. Restores `.env` only if present in the archive (deliberate, validated procedure).
11. Recreates and starts services.
12. Verifies API readiness and Worker health before reporting success.
13. Reports success only when all required operations succeeded.
14. On failure after services were stopped, attempts to restart the existing stack and prints
    the safety backup and recovery command.

### Safety

- The original backup archive is **never deleted**.
- A safety backup is created before overwriting (unless services are down).
- If restore fails after data modification starts, existing services are restarted automatically
  (when possible), and clear recovery instructions with the safety backup are printed. The
  safety backup is preserved.
- Missing archive components cause an abort (no silent partial restore).

### If restore fails

1. Do not delete the original backup or the safety backup.
2. Restore the safety backup: `./telegramfeed restore safety-backup-....tar.gz`
3. Re-run migrations: `./telegramfeed update`
4. Verify: `./telegramfeed doctor`

## Backup security

- Store backups off-host with access restrictions.
- Verify restore quarterly.
- Treat the archive as a secret: it contains the Telegram session file and database credentials.
- Never email or upload backups to untrusted locations.
