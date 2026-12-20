# ADR-0003: Update safety (no Docker socket in the API, backup-before-update)

- **Status:** Proposed (Phase 6)
- **Date:** 2026-12-20

## Context

The product must support safe in-app or operator-driven updates. The current update path is the
CLI (`./telegramfeed update`), which rebuilds images, runs migrations, and restarts services without
dropping volumes. Exposing update operations from the public API would be dangerous if it required
the Docker socket or arbitrary commands/branches.

## Options considered

1. API-driven update with the Docker socket mounted into the API container.
2. Host-side/CLI updater (or a dedicated tightly-controlled updater) that the API can request via a
   narrow, authorized interface; no socket in the public API.
3. Manual operator updates only (no automation).

## Chosen

Option 2: never mount the Docker socket into the public API; updates run through a restricted,
host-side/CLI path (or a dedicated updater service) with administrator authorization, artifact
verification, a pre-update backup, maintenance handling, migration, restart, readiness verification,
and rollback/recovery guidance. The existing CLI update/backup/restore behavior (preserve volumes,
never prune, safety backup, validate archive, explicit confirmation) is the reference.

## Reason

Mounting the Docker socket into the web-facing API effectively grants root-equivalent host access
and expands the attack surface substantially. A narrow, authorized, audited update path preserves
automation without that risk.

## Trade-offs / risks

- In-app update UX is harder without a controlled host integration; a separate updater or CLI
  hand-off may be required.
- Rollback is only safe with backups and compatible migrations; destructive migrations need a
  recoverable strategy and explicit operator confirmation.

## Consequences

- Phase 6 must document the update architecture, permissions, backup/rollback, and the prohibition
  on socket-in-API and arbitrary commands/branches.
- The CLI update/restore safety behavior must be preserved and tested.

## Related

- docs/PROJECT_AUDIT.md §12.3
- telegramfeed (update/backup/restore), docker-compose.yml (volumes, migrate step)