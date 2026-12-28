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
| `API_ID` / `API_HASH` | Optional Telegram API credentials (my.telegram.org) for private MTProto channels only | empty (set via setup/Telegram wizard) |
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
| `SYNC_HISTORY_LIMIT` | Max messages synced per channel per MTProto run (ignored for public web channels) | `200` |
| `TGFEED_URL` | Internal URL of the tgfeed sidecar (never publish `8080` to the host) | `http://tgfeed:8080` |
| `HTTPS_PROXY` | Optional HTTP(S) proxy for tgfeed (`t.me`) and worker CDN photo downloads | empty |

Additional config fields (see `backend/app/core/config.py`) include `app_name`, `session_ttl_seconds`
(7 days), `media_retention_days` (optional), and `session_cookie_name`. Environment variable names
follow the field names (case-insensitive).

### Public channels (tgfeed), private channels (Telethon), and proxy

- **Public channels** are added by username or public `t.me/` / `t.me/s/` link and default to
  `channels.source = "web"`. The worker fetches them through the internal tgfeed sidecar at
  `GET {TGFEED_URL}/telegram/channel/{username}?format=rss&cache_ttl=0`; no `API_ID`/`API_HASH` or
  Telethon session is required.
- **Private/invite links** (`t.me/+...`, `joinchat`, `/c/`) remain `source = "mtproto"` and require
  the optional Telegram credentials and login.
- **Proxy note:** `HTTPS_PROXY` is passed to both tgfeed and the worker. If your proxy runs on the
  host, configure a container-reachable address such as `http://host.docker.internal:PORT` (or the
  host gateway IP). `127.0.0.1` inside a container refers to the container itself, not the host.
  On Linux, `host.docker.internal` may need an `extra_hosts` mapping or the bridge gateway IP.
- **Limits:** tgfeed's public web preview returns only the newest ~20 posts per request and has no
  pagination. New channels start with the newest ~20 posts and history grows as new posts arrive;
  `SYNC_HISTORY_LIMIT` is ignored for web channels. After downtime or a busy period, posts older
  than the current page can be missed; the worker logs a `possible gap` warning when a fetch has no
  message ID at or below the stored `synced_message_id`. Missing photos retry on the next web sync
  (the Telegram media backfill service skips web channels). See README for the `before=` fork note.

## Administrator-managed application settings

The settings API (`/api/v1/settings`, admin-only) exposes a small whitelist of runtime-configurable
settings stored as key/value rows in `application_settings`. Other configuration values remain
environment/`.env`-only and are not editable through this API.

Runtime-configurable keys (validated on `PATCH`; invalid values return 422):

| Key | Validation | Default (from config) |
|-----|------------|-----------------------|
| `trusted_embed_origins` | Comma-separated `http(s)://host[:port]` origins (no wildcards/paths) | `TRUSTED_EMBED_ORIGINS` (empty) |
| `media_enabled` | boolean (`true`/`false`, `1`/`0`, `yes`/`no`, `on`/`off`) | `MEDIA_ENABLED` (`true`) |
| `media_max_size_mb` | integer 1–10240 | `MEDIA_MAX_SIZE_MB` (`50`) |
| `sync_interval_seconds` | integer 60–604800 | `SYNC_INTERVAL_SECONDS` (`300`) |
| `sync_history_limit` | integer 1–10000 | `SYNC_HISTORY_LIMIT` (`200`) |

`api_id` and `api_hash` are stored as secrets via the Telegram setup flow and are excluded from the
settings list endpoint; unknown keys cannot be updated. `GET /settings` returns the whitelisted keys
with their current values, materialising defaults (from the current env/config) on first use.

### Precedence and application

1. Environment variables / `backend/app/core/config.py` are the deployment baseline.
2. A non-null value stored in `application_settings` overrides that baseline at runtime.
3. `PATCH /settings/{key}` with `{"value": null}` clears the DB override so the deployment baseline
   applies again.
4. Changes are picked up immediately by the API process and at the start of each worker loop
   iteration (the worker refreshes overrides from the database each loop; no container restart is
   required for these runtime keys). Secrets such as Telegram credentials are resolved from the DB
   when the Telegram client/session is created; existing restarted containers re-read them, but an
   already-running worker may need a restart to pick up newly saved Telegram credentials.

Because defaults are materialised into `application_settings`, changing an environment variable in
`.env` does not override an existing non-null DB value: either update the key via the settings API
or clear it with `null` to re-inherit the environment baseline.

## Note on backwards compatibility

Keys such as `app_name`, `public_base_url`, and `app_base_path` remain deployment-level settings
(environment variables / `config.py`) and are not runtime-editable through `/api/v1/settings`.
Earlier UI builds that referenced those keys receive a 400 from the settings API.

## Security

- Set a strong `SECRET_KEY`; do not commit `.env`.
- Run with `ENVIRONMENT=production` in deployments (disables `/docs`).
- Restrict `TRUSTED_EMBED_ORIGINS`/`CORS_ORIGINS` to known origins.
- Backups include secrets (`.env`, Telegram session) and must be protected accordingly.