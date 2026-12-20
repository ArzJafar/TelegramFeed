# Engineering Standards — TelegramFeed

*This document establishes permanent engineering rules that apply to every phase of TelegramFeed development. Read this document before starting every phase. Check compliance against it before completing every phase.*

---

## 1. Phase Start & Compliance

### 1.1 Before Starting a Phase
- Read `docs/ENGINEERING_STANDARDS.md` completely.
- Inspect `git status`, current branch, and recent commits.
- Verify the active branch is `feature/telegramfeed-next`.
- Verify `main` remains untouched.
- Never push, merge, or modify `main` without explicit permission.

### 1.2 During the Phase
- All frontend changes must pass `npm run typecheck`.
- All frontend changes must pass `npm run lint` (no new unexplained warnings).
- All frontend changes must pass `npm run build` (vue-tsc --noEmit && vite build).
- Relevant backend tests must pass (`pytest -v` in the backend directory).
- Documentation must be updated alongside implementation changes (README, CHANGELOG, PROJECT_AUDIT.md, phase-specific plans).
- git add after each completed milestone; each phase must have its own clearly identifiable commit.
- Keep the working tree clean before declaring a phase complete.

### 1.3 Phase Compliance Review
- Before declaring a phase complete, re-read `docs/ENGINEERING_STANDARDS.md` and verify all applicable conditions are satisfied.
- A phase is NOT complete if any mandatory check fails or is unverified.
- Never claim a phase is complete when mandatory checks are failing or unverified.

---

## 2. Definition of Done

A phase is complete ONLY when **all** applicable conditions below are satisfied.

### Functional quality
- All planned features are implemented.
- Acceptance criteria are met.
- No known critical bugs remain.
- Relevant regression tests pass.

### Frontend quality
- `npm run typecheck` passes.
- `npm run lint` passes without errors (no new unexplained warnings introduced).
- Accessibility has been reviewed.
- Responsive behavior has been tested (desktop, tablet, mobile).

### Production quality
- `npm run build` passes.
- Docker production images build successfully (`docker compose build --no-cache api worker`).
- Docker Compose configuration is valid.
- Production startup works.
- Database migrations work.
- Health checks work.
- API and worker operate correctly.

### Operational quality
- `./telegramfeed update` successfully updates an existing installation.
- Persistent database, media, and Telegram session data are preserved.
- Failure handling is safe.
- Backup and restore behavior is not broken.

### Project quality
- Documentation is updated (README, CHANGELOG, PROJECT_AUDIT.md, phase plans).
- No unfinished or abandoned implementation remains.
- Git working tree is clean.
- Changes are committed with meaningful messages.
- A final report is delivered.

### Validation Hierarchy
- A **local Vite build alone is NOT sufficient**.
- A **successful TypeScript check alone is NOT sufficient**.
- A **Docker build must actually succeed**.
- The update mechanism must be validated in a safe test environment.

---

## 2. Frontend Quality Standards

### TypeScript & Build
- `npm run typecheck` must pass with `vue-tsc --noEmit`.
- `npm run build` must pass (`vue-tsc --noEmit && vite build`).
- `<script>` and `<script setup>` tags must have `lang="ts"` attribute.
- All Vue Single File Components must have proper `<template>` closing tags.
- No `// @ts-ignore`, `// @ts-nocheck`, or `any` types to hide errors.

### Lint
- `npm run lint` must pass with minimal warnings.
- Pre-existing legacy warnings are documented in `docs/TECHNICAL_DEBT.md` (to be created).
- No invalid Vue template syntax (missing closing tags, unmatched elements).
- Accessibility issues must be fixed, not suppressed.
- Malformed templates must be fixed, not suppressed.

### Responsive & Accessibility
- Test responsive behavior at desktop (1180px+), tablet (720–1179px), and mobile (<720px) breakpoints.
- Verify Persian RTL layout with logical CSS properties (`margin-inline-start`, `inset-inline-start`).
- Verify English LTR layout.
- Verify dark theme and light theme contrast ratios.
- Verify keyboard focus states and visible focus rings.
- Verify screen-reader labels and ARIA labels.

---

## 3. Production Quality Standards

### Docker & Docker Compose
- `docker compose build --no-cache api worker` must succeed.
- `docker compose up` must start API and Worker successfully.
- `./telegramfeed update` must successfully update an existing installation.
- PostgreSQL data, media files, and Telegram session files must be preserved during updates.
- A failed update must not destroy the previous installation.
- Never run `docker compose down -v`, `docker volume prune`, or `docker system prune --volumes` against user data.

### Migration & Data Preservation
- Database migrations must execute in the correct order.
- PostgreSQL data must be preserved during updates.
- Media files must be preserved during updates.
- Telegram session files must be preserved during updates.
- API and Worker must restart correctly after update.
- Health checks must pass after update.

---

## 4. Backend Quality Standards

### Tests
- Run `pytest -v` in the backend directory.
- 46 tests pass, 4 skipped (require PostgreSQL).
- No new test failures introduced by phase changes.
- Migration tests must pass.

### API & Worker
- API and Worker must operate correctly after phase changes.
- Health checks must pass.
- No runtime errors or crashes.

---

## 4. Documentation Standards

### Required Documents
- `README.md` — must always describe the actual current implementation.
- `CHANGELOG.md` — must be updated during every phase.
- `PROJECT_AUDIT.md` — must be kept current with phase corrections and decisions.
- Phase-specific implementation plans must be in `docs/PHASE*.md`.
- `ENGINEERING_STANDARDS.md` — must be created and maintained (this document).
- `docs/screenshots/` — screenshots of significant UI changes.

### Documentation Rules
- README must always describe the actual current implementation.
- Never document a planned feature as implemented.
- Document new environment variables.
- Document every database migration that changes user-facing behavior.
- Document new API endpoints and permissions.
- Include real commands that work.
- Maintain English as the primary language of project documentation.

### Git & Commits
- All completed phases must be committed.
- Use Conventional Commits: `feat:`, `fix:`, `refactor:`, `docs:`, `test:`, `chore:`, `perf:`, `security:`.
- One dedicated commit per phase (or per meaningful milestone).
- Keep the working tree clean before declaring a phase complete.
- Never include `.env`, secrets, Telegram session data, database files, or generated sensitive data in commits.
- The actual updater must be validated safely (test on a disposable installation if real user data is at risk).
- User data must be preserved during updates.

---

## 5. Technical Debt Tracking

### Lint Warning Tracking
- Create `docs/TECHNICAL_DEBT.md` to track pre-existing lint warnings.
- Separate warnings into categories:
  - Pre-existing warnings (existing before this phase).
  - Warnings introduced by this phase (must be fixed).
  - Accessibility problems (must be fixed).
  - Type safety problems (must be fixed).
  - Unused code and imports.
  - Maintainability problems.
  - Actual bugs or potentially incorrect behavior.

### Gradual Cleanup Plan
- Future phases must progressively reduce the warning count.
- Do not indiscriminately disable ESLint rules.
- Do not use broad suppressions (`/* eslint-disable */`).
- Do not hide warnings or errors to obtain a passing build.

### Known Issues
- Document any remaining known issues in `docs/KNOWN_ISSUES.md`.
- Distinguish between: actually tested, inspected but not executed, and not yet verified.

---

## 6. Update Safety Standards

### Update Workflow
- The actual update workflow must be tested safely.
- Use a disposable test installation if real user data is at risk.
- Verify: database preservation, media preservation, Telegram session preservation.
- Migrations must execute correctly.
- API and Worker must restart successfully.
- Health checks must pass.

### Rollback
- If automatic rollback is not safely implemented, document this and design a safe improvement.
- Never claim rollback exists unless verified.
- Never overwrite `.env` or delete persistent Docker volumes during an update.

---

## 7. Git & Branch Standards

### Branch Discipline
- All development must happen on `feature/telegramfeed-next`.
- Never modify `main`.
- Never push to GitHub without explicit permission.
- Never merge without explicit permission.
- Never rewrite or delete existing commits.
- Start every phase by inspecting `git status`, current branch, and recent commits.

### Commit Discipline
- Create a dedicated commit after each completed phase.
- Use meaningful commit messages (Conventional Commits).
- Keep the working tree clean before declaring a phase complete.
- Never discard existing work.

---

## 7. Final Stop Condition

### Phase Completion
Phase 1 is complete ONLY when **all** applicable conditions of Section 2 (Definition of Done) are satisfied.

### Stop Condition
After completing Phase 1, STOP.
Do not start Phase 2.
Do not implement media downloading, media cache management, multi-user support, or unrelated features.
Do not push to GitHub.
Wait for explicit approval.

### Report
After completing Phase 1, deliver a final report including:
- Whether the file `docs/ENGINEERING_STANDARDS.md` exists.
- Whether all required standards are covered.
- Any missing rules and what was added.
- Whether the file is tracked by Git.
- The commit hash containing the final document.
- Current branch and working tree status.
- Confirmation that nothing was pushed.
- Any remaining issues.

---

*These standards apply to every future phase. Before starting any phase, read this document completely. Before completing any phase, check compliance against it.*