# TelegramFeed — Backup and Restore

## Overview

`./telegramfeed backup` creates a mode-`600` archive containing:
- PostgreSQL database (consistent `pg_dump -Fc`)
- Media files (`telegramfeed_media` volume)
- Telegram session directory (`telegramfeed_session` volume, SQLite + WAL)
- `.env` configuration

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
- Dumps the database, tars media and session volumes via helper containers, copies `.env`.
- Validates that every required component is present; **fails loudly** if any is omitted.
- Creates the archive, sets permissions to `600`, cleans up the temporary directory.
- Prints a summary (no secrets).

### Archive contents

```
db.dump          # PostgreSQL custom-format dump
media.tgz        # media volume tarball
session.tgz      # session volume tarball (SQLite session + WAL)
env.backup       # .env configuration (mode 600 inside archive)
```

## Restore

```bash
./telegramfeed restore backup-20261219-100000.tar.gz
```

### Behavior

1. Validates the archive is a readable gzip tarball.
2. Inspects contents; rejects unsafe paths and archive traversal (`..`, absolute paths).
3. Requires explicit `YES` confirmation before overwriting data.
4. Creates a safety backup of the current installation (if possible).
5. Stops API and Worker (keeps PostgreSQL available).
6. Restores PostgreSQL via `pg_restore --clean --if-exists --no-owner`.
7. Restores media files into the `telegramfeed_media` volume.
8. Restores the Telegram session into the `telegramfeed_session` volume (worker stopped, no
   concurrent writes).
9. Restores `.env` only if present in the archive (deliberate, validated procedure).
10. Recreates and starts services.
11. Verifies API readiness and Worker health before reporting success.
12. Reports success only when all required operations succeeded.

### Safety

- The original backup archive is **never deleted**.
- A safety backup is created before overwriting (unless services are down).
- If restore fails, clear recovery instructions are provided and the safety backup is preserved.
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
