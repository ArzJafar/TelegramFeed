# Contributing to TelegramFeed

Thank you for considering a contribution to TelegramFeed.

## How to contribute

1. Fork the repository and create a feature branch from `main`.
2. Implement your change, following the coding conventions below.
3. Add or update tests for the change.
4. Run lint, type checks, and tests locally.
5. Open a pull request against `main` with a clear description.
6. Keep `main` stable — do not force-push or rewrite shared history.

## Coding conventions

- **Backend (Python):** type hints, PEP 8 naming, small focused modules, ruff lint + format, docstrings on public functions, Alembic migrations for schema changes.
- **Frontend (TypeScript/Vue):** strict TypeScript, Vue 3 Composition API, Tailwind CSS, component props typed, composables for business logic.
- **Commits:** Conventional Commits (`feat:`, `fix:`, `docs:`, `chore:`, `test:`, `refactor:`).
- **Documentation:** keep `docs/` in sync with any API, schema, or architecture change.
- **Security:** never commit secrets, credentials, Telegram session files, `.env`, or local data. Secrets go in environment variables only.

## Local development

1. Copy `.env.example` to `.env` and fill in values.
2. `docker compose up -d` to start PostgreSQL (and API/worker once implemented).
3. Run backend tests: `pytest` (see backend README/tooling once implemented).
4. Run frontend tests and type check: `npm run test` / `vue-tsc --noEmit` (once implemented).
5. Run linters: `ruff check` (backend), `eslint` (frontend).

## Pull requests

- Link to the related issue or milestone.
- Include test coverage for new behavior.
- Update documentation if behavior, API, or schema changes.
- A maintainer will review; CI must be green before merge.

## Code of conduct

Be respectful and constructive. TelegramFeed is an open-source project maintained for self-hosters and organizations.
