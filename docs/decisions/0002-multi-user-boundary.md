# ADR-0002: Phased multi-user boundary (preserve v1, isolate per-user state)

- **Status:** Proposed (Phase 4)
- **Date:** 2026-12-20

## Context

TelegramFeed currently models a single administrator. `users.role` defaults to `admin`,
`reading_states`/`bookmarks` are per-user (`user_id` in the composite PK), but the worker hardcodes
`user_id=1` when seeding read state, channels are global (no ownership), and there are no
user-management endpoints or granular permissions. A full RBAC/org rollout in one step would risk
v1 data and compatibility.

## Options considered

1. Big-bang multi-user: add ownership/subscriptions, RBAC, and UI in one phase.
2. Phased approach: additive per-user schema and data isolation first, keep the single-admin
   operational path, then add roles/global-vs-personal channels and UI in a later phase.
3. Remain single-user indefinitely.

## Chosen

Option 2, matching the documented phase plan: Phase 4 introduces additive migrations, per-user
state isolation, global vs personal channels, and strict query-level authorization; the existing
single-admin install keeps working. RBAC roles (ADMIN/EDITOR/READER) and user management UI are
introduced in that phase, not retroactively rewritten in earlier phases.

## Reason

Additive, backward-compatible migrations and query-level scoping reduce the risk of losing v1
data or breaking existing installs. It also lets each step be tested and reverted independently.

## Trade-offs / risks

- Some duplication between global channel records and user subscriptions must be modeled carefully
  to avoid duplicate sync/downloads (one canonical channel/message collection).
- Hardcoded `user_id=1` must be replaced by an explicit actor/context once multi-user lands;
  during the transition it remains an MVP single-admin default.

## Consequences

- Phase 4 must include cross-user isolation tests and a v1-upgrade migration path.
- Earlier phases must not assume single-user in a way that blocks per-user columns (e.g., avoid
  dropping or rewriting `user_id` FKs).

## Related

- docs/PROJECT_AUDIT.md §8, §13
- app/models/reading_state.py, bookmark.py, user.py, sync.py (`user_id=1`)