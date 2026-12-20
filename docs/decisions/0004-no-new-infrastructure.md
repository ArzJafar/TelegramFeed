# ADR-0004: Preserve single-server Compose; no new infrastructure by default

- **Status:** Accepted (constraint)
- **Date:** 2026-12-20

## Context

TelegramFeed is a self-hosted single-server product deployed with Docker Compose (API + worker +
PostgreSQL, plus named volumes for DB/media/session). The product vision explicitly values easy
installation, updates, backups, and simplicity, and warns against unnecessary complexity.

## Options considered

1. Add Redis, Elasticsearch, MinIO, or Kubernetes now.
2. Keep the single-server Compose stack and add capacity only with demonstrated need.

## Chosen

Option 2. Keep the current Compose topology and PostgreSQL as the datastore/search engine.
Introduce new infrastructure only with a documented, measured need (e.g., search scaling, queued
work distribution, object storage) and a corresponding migration/upgrade plan.

## Reason

The current stack meets the product requirements for personal/small-team/self-hosting use, is easy
to back up and update, and avoids operational overhead. Adding distributed infrastructure early
would increase complexity and failure modes without clear user benefit.

## Trade-offs / risks

- Very large deployments or heavy search/media workloads may eventually need scaling; this ADR
  defers that decision until measured.
- Media cache retention/cleanup (Phase 3) stays in-process/simple rather than introducing object
  storage unless needed.

## Consequences

- Phases must not silently add services/dependencies; any new infrastructure requires an ADR and
  documentation.
- Performance work (Phase 8) should optimize the existing stack first.

## Related

- docs/PROJECT_AUDIT.md §10, §12
- docker-compose.yml