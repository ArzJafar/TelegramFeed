# TelegramFeed

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.13+](https://img.shields.io/badge/Python-3.13+-blue.svg)](https://www.python.org/)
[![Docker Compose](https://img.shields.io/badge/Docker-Compose-blue?logo=docker)](https://docs.docker.com/compose/)
[![Vue 3](https://img.shields.io/badge/Vue-3-green?logo=vue.js)](https://vuejs.org/)

A self-hosted Telegram news reader and feed aggregator. Collects posts from public
Telegram channels, stores and organizes them, and presents them in a clean,
searchable web interface — so you can follow many Telegram channels without
opening Telegram itself.

یک جمع‌آورخبر تلگرام خودمیزبانی. پست‌ها از کانال‌های عمومی تلگرام جمع‌آوری می‌شوند،
ذخیره و دسته‌بندی شده و در یک رابط وب تمیز و جستجوپذیر نمایش داده می‌شوند — تا بتوانید
از کانال‌های متعدد تلگرام پیروی کنید بدون نیاز به باز کردن تلگرام.

---

## Features

- **Public Telegram channel aggregation** — by username, `t.me/`, `t.me/s/`, `@channelname`
- **Channel + category management** — background synchronization, duplicate prevention
- **Unified chronological feed** — server-side pagination, filters, full-text search (including Persian)
- **Bookmarks, read/unread tracking** — media previews, original Telegram links
- **Authentication** — admin setup, login, sessions, protected routes
- **Dark editorial theme** — English LTR and Persian RTL support, responsive layout
- **Iframe embedding** — CSP `frame-ancestors`, trusted origins, base path support
- **Docker Compose deployment** — API + worker + PostgreSQL, single network

### ویژگی‌ها

- **جمع‌آوری کانال‌های عمومی تلگرام** — با نام‌کاربری، `t.me/`, `t.me/s/`, `@channelname`
- **مدیریت کانال و دسته‌بندی** — همزمانی پس‌زمینه، جلوگیری از تکرار
- **فید consume یکپارچه زمانی** — صفحه‌بندی سمت سرور، فیلترها، جستجوی متن کامل (از جمله فارسی)
- **نشان‌سنج، ثبت خوانده/نخوانده** — پیش‌نمایش رسانه، لینک اصلی تلگرام
- **احراز هویت** — ساخت مدیر، ورود، جلسات، مسیرهای محافظت‌شده
- **پوسته ادیتور تیره** — پشتیبانی از چپ‌به‌راست انگلیسی و راست‌به‌چپ فارسی، ریسپانسیو
- **درج iframe** — CSP `frame-ancestors`, منابع معتبر، پشتیبانی مسیر پایه
- **استقرار Docker Compose** — API + worker + PostgreSQL، شبکه واحد

---

## Quick Installation

The installer generates a mode-`600` `.env` automatically, so you can start without editing any
secret file.

```bash
git clone git@github.com:ArzJafar/TelegramFeed.git
cd TelegramFeed
chmod +x setup.sh telegramfeed
./setup.sh
```

`setup.sh` will:

1. Check prerequisites (Docker/Podman, available ports).
2. Generate `.env` with secure random secrets (permissions `600`) — never commit it.
3. Build and start PostgreSQL, API, and worker containers.
4. Run database migrations and wait for the API readiness endpoint.

Then complete Telegram authentication and create the admin account:

```bash
./telegramfeed telegram setup   # API ID / API Hash from https://my.telegram.org/apps
./telegramfeed admin create     # administrator username + password (8-128 chars)
./telegramfeed start
```

Open `http://localhost:8000` (port is `API_PORT` in `.env`, default `8000`).

The API binds only to the published compose port `8000`; PostgreSQL is **not** exposed
to the host or the LAN.

### نصب سریع

نصب‌کننده فایل `.env` با حالت `600` را به صورت خودکار می‌سازد، بنابراین نیازی به ویرایش
فایل‌های راز نیست.

```bash
git clone git@github.com:ArzJafar/TelegramFeed.git
cd TelegramFeed
chmod +x setup.sh telegramfeed
./setup.sh
```

`setup.sh` کارهای زیر را انجام می‌دهد:

1. بررسی پیش‌نیازها (Docker/Podman، پورت‌های آزاد).
2. تولید فایل `.env` با رازهای تصادفی ایمن (مجوز `600`) — هرگز آن را در Git ثبت نکنید.
3. ساخت و راه‌اندازی کانتینرهای PostgreSQL، API و worker.
4. اجرای مهاجرت‌های پایگاه‌داری و منتظرماندن برای آمادگی نقطه‌پیوست API.

سپس احراز هویت تلگرام را تکمیل کنید و مدیر را بسازید:

```bash
./telegramfeed telegram setup   # شناسه و هش API از https://my.telegram.org/apps
./telegramfeed admin create     # نام‌کاربری و رمز مدیر (۸ تا ۱۲۸ کاراکتر)
./telegramfeed start
```

برنامه را در `http://localhost:8000` باز کنید (پورت در `.env` به عنوان `API_PORT`، پیش‌فرض `8000`).

API تنها از طریق پورت منتشرشده compose `8000` در دسترس است؛ PostgreSQL به میزبان یا شبکه محلی
نمایش داده نمی‌شود.

---

## Configuration

Copy `.env.example` to `.env` and adjust as needed. The installer writes `.env` automatically with
mode `600`.

| Variable | Description | Default |
|----------|-------------|---------|
| `POSTGRES_USER` | PostgreSQL username | `telegramfeed` |
| `POSTGRES_PASSWORD` | PostgreSQL password | *(generated)* |
| `POSTGRES_DB` | PostgreSQL database name | `telegramfeed` |
| `API_PORT` | Host port for the API | `8000` |
| `API_ID` | Telegram API ID (from my.telegram.org) | *(required for sync)* |
| `API_HASH` | Telegram API Hash (from my.telegram.org) | *(required for sync)* |
| `SESSION_NAME` | Telethon session name | `telegramfeed_session` |
| `SECRET_KEY` | Session signing key | *(generated)* |
| `DATABASE_URL` | SQLAlchemy asyncpg URL | `postgresql+asyncpg://...` |
| `APP_BASE_PATH` | Base path for subpath deployments | `/` |
| `PUBLIC_BASE_URL` | Public base URL of the API | `http://localhost:8000` |
| `CORS_ORIGINS` | Comma-separated allowed CORS origins | *(none — dev defaults used)* |
| `ENVIRONMENT` | `development` or `production` | `development` |
| `SESSION_COOKIE_SAMESITE` | Cookie SameSite attribute | `Lax` |
| `MEDIA_ENABLED` | Enable media download/serving | `true` |
| `MEDIA_MAX_SIZE_MB` | Max media file size in MB | `50` |
| `SYNC_INTERVAL_SECONDS` | Auto-sync interval in seconds | `300` |
| `SYNC_HISTORY_LIMIT` | Max messages per channel per sync | `200` |

### پیکربندی

فایل `.env.example` را به `.env` کپی کنید و مطابق نیاز تغییر دهید. نصب‌کننده `.env` را به صورت
خود با حالت `600` می‌نویسد.

| متغیر | توضیح | پیش‌فرض |
|----------|-------------|---------|
| `POSTGRES_USER` | نام‌کاربری PostgreSQL | `telegramfeed` |
| `POSTGRES_PASSWORD` | رمز PostgreSQL | *(تولید خودکار)* |
| `POSTGRES_DB` | نام پایگاه‌داده PostgreSQL | `telegramfeed` |
| `API_PORT` | پورت میزبان برای API | `8000` |
| `API_ID` | شناسه API تلگرام (از my.telegram.org) | *(ضروری برای همگام‌سازی)* |
| `API_HASH` | هش API تلگرام (از my.telegram.org) | *(ضروری برای همگام‌سازی)* |
| `SESSION_NAME` | نام جلسه Telethon | `telegramfeed_session` |
| `SECRET_KEY` | کلید امضای جلسه | *(تولید خودکار)* |
| `DATABASE_URL` | آدرس SQLAlchemy asyncpg | `postgresql+asyncpg://...` |
| `APP_BASE_PATH` | مسیر پایه برای استقرار زیرپوشه | `/` |
| `PUBLIC_BASE_URL` | آدرس عمومی API | `http://localhost:8000` |
| `CORS_ORIGINS` | منابع مجاز CORS (پرا به‌همراه کاما) | *(پیش‌فرض‌های توسعه)* |
| `ENVIRONMENT` | `توسعه` یا `تولید` | `توسعه` |
| `SESSION_COOKIE_SAMESITE` | ویژگی SameSite کوکی | `Lax` |
| `MEDIA_ENABLED` | فعال‌سازی دانلود و ارائه رسانه | `true` |
| `MEDIA_MAX_SIZE_MB` | حداکثر اندازه فایل رسانه بر MB | `50` |
| `SYNC_INTERVAL_SECONDS` | فاصله زمانی همکاری خودکار بر ثانیه | `300` |
| `SYNC_HISTORY_LIMIT` | حداکثر پیام در هر کانال در هر همکاری | `200` |

---

## Management CLI

Use `./telegramfeed` to manage the running stack:

| Command | Description |
|---------|-------------|
| `./telegramfeed start` | Start all services |
| `./telegramfeed stop` | Stop all services (data preserved) |
| `./telegramfeed restart` | Restart all services (recreates containers if `.env` changed) |
| `./telegramfeed status` | Show service and health status |
| `./telegramfeed doctor` | Run diagnostics (Docker, env, health, DB, migration, Telegram) |
| `./telegramfeed logs [service]` | Show recent logs |
| `./telegramfeed update` | Rebuild images and apply migrations |
| `./telegramfeed backup [file]` | Create encrypted backup (DB + media + session + config) |
| `./telegramfeed restore <file>` | Restore from backup (requires confirmation) |
| `./telegramfeed telegram setup` | Save Telegram API ID/Hash to `.env` |
| `./telegramfeed telegram connect` | Interactive Telegram login (phone + code + 2FA) |
| `./telegramfeed telegram status` | Check Telegram session files |
| `./telegramfeed admin create` | Create administrator account |
| `./telegramfeed admin reset-password` | Reset administrator password |
| `./telegramfeed setup` | Re-run installer (preserves data) |
| `./telegramfeed uninstall [--purge]` | Remove containers; `--purge` deletes data |

### ابزار مدیریت

از `./telegramfeed` برای مدیریت پشته استفاده کنید:

| دستور | توضیح |
|---------|-------------|
| `./telegramfeed start` | راه‌اندازی همه سرویس‌ها |
| `./telegramfeed stop` | متوقف کردن همه سرویس‌ها (داده‌ها حفظ می‌شوند) |
| `./telegramfeed restart` | راه‌اندازی مجدد همه سرویس‌ها (اگر `.env` تغییر کرده باشد، کانتینرها بازسازی می‌شوند) |
| `./telegramfeed status` | نمایش وضعیت سرویس و سلامت |
| `./telegramfeed doctor` | اجرا کردن تشخیص (داکر، محیط، سلامت، پایگاه‌داده، مهاجرت، تلگرام) |
| `./telegramfeed logs [servis]` | نمایش لاگ‌های اخیر |
| `./telegramfeed update` | بازسازی تصویرها و اجرای مهاجرت‌ها |
| `./telegramfeed backup [file]` | ساخت نسخه‌ی‌ پشتیبان رمز شده (پایگاه‌داده + رسانه + جلسه + پیکربندی) |
| `./telegramfeed restore <file>` | بازیابی از نسخه‌ی‌ پشتیبان (نیاز به تایید) |
| `./telegramfeed telegram setup` | ذخیره شناسه و هش API تلگرام در `.env` |
| `./telegramfeed telegram connect` | ورود تعاملی به تلگرام (تلفن + کد + ۲FA) |
| `./telegramfeed telegram status` | بررسی فایل‌های جلسه تلگرام |
| `./telegramfeed admin create` | ساخت حساب مدیر |
| `./telegramfeed admin reset-password` | بازنشانی رمز مدیر |
| `./telegramfeed setup` | اجرای مجدد نصب‌کننده (داده‌ها حفظ می‌شوند) |
| `./telegramfeed uninstall [--purge]` | حذف کانتینرها؛ `--purge` داده‌ها را حذف می‌کند |

---

## Environment Variable Changes

If you edit `.env` (for example to add `API_ID`/`API_HASH`), **running containers do not automatically pick up the new values** — `docker compose restart` only stops and starts the same containers with their existing environment.

Use one of these:

- `./telegramfeed restart` — recreates containers with the current `.env` values (images are **not** rebuilt, only containers are recreated).
- `./telegramfeed update` — rebuilds images, recreates containers, applies migrations, and waits for readiness.

Never manually edit running containers; always recreate them via the CLI so environment changes are applied safely.

---

## Web Setup Wizard (Telegram)

After logging in as administrator, use the web Setup Wizard to connect Telegram entirely from the browser:

1. Open `http://localhost:8000/telegram-setup`
2. Enter your **API ID** and **API Hash** from https://my.telegram.org/apps
3. Enter your **phone number** (with country code, e.g. `+989123456789`)
4. Enter the **verification code** Telegram sends
5. If you have two-step verification, enter your **2FA password**
6. Click "Continue to Channels" — you can now add public channels and synchronize them

API credentials are saved to `.env` (mode `600`) and are never shown in logs, API responses, or browser storage.

---

## Troubleshooting

| Problem | Likely cause | Fix |
|---------|-------------|-----|
| `API_ID`/`API_HASH` empty inside containers | `.env` changed after containers were created | `./telegramfeed restart` |
| Sync fails with `mime_type` invalid keyword | Old code version | `./telegramfeed update` |
| API not reachable | Container not started or unhealthy | `./telegramfeed logs api` |
| Database not ready | PostgreSQL still starting | `./telegramfeed logs db` |
| Telegram not authorized | API credentials not set or login not completed | Open `/telegram-setup` in the UI |
| `doctor` reports issues | See the specific item above | Follow the suggested fix under each item |

Run `./telegramfeed doctor` for a full diagnostic report that never prints secret values.

---

## Security

- `.env` is excluded from Git (mode `600`) — never commit it.
- Secrets are never printed to logs or the terminal.
- Telegram session files are persisted in a named volume and excluded from Git.
- PostgreSQL is **not** exposed to the host or LAN; only port `8000` is published.
- Session cookie: `HttpOnly`, `SameSite=Lax`, `Secure` in production.
- CORS uses an explicit origin allowlist — no wildcard with credentials.
- CSP includes `font-src 'self'` and restrictive `frame-ancestors`.
- Passwords are hashed with bcrypt; minimum 8, maximum 128 characters.
- Backup archives are created with mode `600` and contain secrets — treat them as secrets.
- Restore stops API/worker before overwriting data, then restarts them.

### امنیت

- فایل `.env` از Git خارج شده است (مجوز `600`) — هرگز آن را ثبت نکنید.
- رازها هرگز در لاگ‌ها یا ترمینال نمایش داده نمی‌شوند.
- فایل‌های جلسه تلگرام در یک والیم نام‌گذاری شده ذخیره شده و از Git خارج هستند.
- PostgreSQL به میزبان یا شبکه محلی نمایش داده نمی‌شود؛ تنها پورت `8000` منتشر می‌شود.
- کوکی جلسه: `HttpOnly`، `SameSite=Lax`، `Secure` در تولید.
- CORS از فهرست مجاز صریح استفاده می‌کند — wildcard با اعتبارنا مجاز نیست.
- CSP شامل `font-src 'self'` و `frame-ancestors` محدود است.
- رمزها با bcrypt رمز شده‌اند؛ حداقل ۸، حداکثر ۱۲۸ کاراکتر.
- بایگانی‌های نسخه‌ی‌ پشتیبان با حالت `600` ساخته شده و حاوی راز هستند — به عنوان راز شمرده شود.
- بازیابی قبل از بازنویسی داده‌ها، API و worker را متوقف می‌کند و سپس راه‌اندازی می‌کند.

---

## Documentation

| Document | Path |
|----------|------|
| Project Plan | `docs/PROJECT_PLAN.md` |
| Architecture | `docs/ARCHITECTURE.md` |
| Database Schema | `docs/DATABASE_SCHEMA.md` |
| API Specification | `docs/API_SPECIFICATION.md` |
| Security | `docs/SECURITY.md` |
| Deployment | `docs/DEPLOYMENT.md` |
| Development Roadmap | `docs/DEVELOPMENT_ROADMAP.md` |
| Testing Strategy | `docs/TESTING_STRATEGY.md` |
| UI/UX Specification | `docs/UI_UX_SPECIFICATION.md` |
| Contributing | `CONTRIBUTING.md` |

---

## License

MIT License. See the repository for details. License preference for the product is Apache License 2.0
subject to owner review; per owner instruction, MIT is currently kept and unchanged.

This project is built independently from the ground up; existing repositories are research references
only and no code is copied.

---

## Repository

https://github.com/ArzJafar/TelegramFeed

## Contact / Issues

Report bugs and feature requests via GitHub issues. See `CONTRIBUTING.md` for the contribution workflow.
