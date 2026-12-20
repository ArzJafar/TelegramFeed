# Configuration

TelegramFeed is configured with environment variables (via `.env` / Docker Compose) for runtime
settings, with a small set of administrator-managed application settings stored in the database.
Secrets are never committed and are never returned by the settings list endpoint.

## Environment variables

Copy `.env.example` to `.env` and fill in values. Key variables:

| Variable | Purpose | Default |
|----------|---------|---------|
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | PostgreSQL credentials/database | `telegramfeed` / `change_me_in_production` / `telegramfeed` |
| `API_PORT` | Host port for the API | `8000` |
| `API_ID` / `API_HASH` | Telegram API credentials (my.telegram.org) | empty (set via setup/Telegram wizard) |
| `SESSION_NAME` | Telethon session file name | `telegramfeed_session` |
| `SECRET_KEY` | Session/signing secret (≥64 random chars recommended) | change-me default |
| `DATABASE_URL` | SQLAlchemy async PostgreSQL URL | compose-derived |
| `APP_BASE_PATH` | Sub-path deployment base | `/` |
| `PUBLIC_BASE_URL` | Public base URL | `http://localhost:8000` |
| `TRUSTED_EMBED_ORIGINS` | Comma-separated origins allowed to embed the app | empty |
| `CORS_ORIGINS` | Comma-separated CORS origins | empty |
| `ENVIRONMENT` | `development` or `production` (disables OpenAPI docs in production) | `development` |
| `SESSION_COOKIE_SAMESITE` | `Lax` or `None` | `Lax` |
| `MEDIA_ENABLED` | Download/serve media | `true` |
| `MEDIA_MAX_SIZE_MB` | Max media file size (MB) | `50` |
| `MEDIA_ROOT` | Media storage path (container) | `/data/media` |
| `SESSION_PATH` | Telegram session path (container) | `/data/session` |
| `SYNC_INTERVAL_SECONDS` | Automatic sync interval | `300` |
| `SYNC_HISTORY_LIMIT` | Max messages synced per channel per run | `200` |

Additional config fields (see `backend/app/core/config.py`) include `app_name`, `session_ttl_seconds`
(7 days), `media_retention_days` (optional), and `session_cookie_name`. Environment variable names
follow the field names (case-insensitive).

## Administrator-managed application settings

The settings API (`/api/v1/settings`, admin-only) stores key/value rows in `application_settings`.
Defaults are defined in `app/services/setting_service.py`:

- `app_name` = `TelegramFeed`
- `public_base_url` = `http://localhost:8000`
- `app_base_path` = `/`
- `trusted_embed_origins` = `` (empty)
- `media_enabled` = `true`
- `media_max_size_mb` = `50`
- `sync_interval_seconds` = `300`
- `sync_history_limit` = `200`

`api_id` and `api_hash` are stored as secrets via the Telegram setup flow and are excluded from the
list endpoint. Only whitelisted keys can be updated; unknown keys are rejected. Values are stored
as strings; the API does not enforce rich types beyond the whitelist.

## Note on duplication

Some values exist in both runtime configuration (env/`config.py`) and the admin settings table.
Keep them consistent; aligning precedence is a follow-up item. The worker/runtime primarily reads
the environment/config, while the admin settings table manages the listed keys.

## Security

- Set a strong `SECRET_KEY`; do not commit `.env`.
- Run with `ENVIRONMENT=production` in deployments (disables `/docs`).
- Restrict `TRUSTED_EMBED_ORIGINS`/`CORS_ORIGINS` to known origins.
- Backups include secrets (`.env`, Telegram session) and must be protected accordingly.