# TelegramFeed — Installation

This guide walks through installing TelegramFeed end-to-end for operators with little or no Linux,
Docker, Python, or PostgreSQL experience.

## Prerequisites

Install these yourself using the official documentation. `setup.sh` does **not** install Docker.

| Prerequisite | Official link |
|-------------|---------------|
| Docker Engine | https://docs.docker.com/engine/install/ |
| Docker Compose v2 | https://docs.docker.com/compose/install/ |
| Git | https://git-scm.com/ |

After installing Docker, ensure your user can access the Docker daemon:

https://docs.docker.com/engine/install/linux-postinstall/

## Supported environment

- Linux (Ubuntu, Debian, Fedora, RHEL, or similar)
- CPU: x86_64/amd64 or arm64/aarch64
- Disk: 5 GB+ recommended
- RAM: 1 GB+ recommended

## Install

```bash
git clone --recurse-submodules https://github.com/ArzJafar/TelegramFeed.git
cd TelegramFeed
chmod +x setup.sh telegramfeed
./setup.sh
```

The public-channel reader is vendored unmodified as the `vendor/tgfeed` git submodule. If you cloned
without `--recurse-submodules`, run `git submodule update --init --recursive` (or let `./setup.sh`
initialize it) before building. A missing submodule fails with a clear message.

### What happens

1. **Preflight** — checks OS/arch, Docker CLI, Docker daemon, Docker Compose v2, Docker access
   permissions, utilities, disk space, ports, Compose validity, project consistency, and the
   `vendor/tgfeed` submodule (initializing it if needed).
2. **Configuration** — generates `.env` with strong random secrets (mode `600`). Secrets are never
   printed. `.env` is never committed. `API_ID`/`API_HASH` may remain empty for public channels.
3. **Build** — builds the tgfeed sidecar and API/worker images (including the frontend).
4. **Database** — starts PostgreSQL, waits for readiness, applies migrations.
5. **Services** — starts tgfeed, API, and Worker, verifies tgfeed on its internal port and waits for
   API readiness.
6. **Summary** — prints the application URL, optional Telegram Setup Wizard URL, and management
   commands.

### First-time setup (web interface, no terminal required)

1. Open `http://localhost:8000` (port is `API_PORT` in `.env`, default `8000`). On a fresh
   installation, the app redirects to the first-run setup wizard at `/setup`.
2. Create the administrator account (username + password, 8–128 chars). If an administrator
   already exists, `/setup` shows that setup is complete and links to sign in.
3. Log in, open **Channels**, and add a public channel such as `@linuxor` or
   `https://t.me/linuxor`. No Telegram credentials are needed; the worker syncs it via tgfeed and
   downloads its photos locally.
4. **Optional — private channels only:** open `http://localhost:8000/telegram-setup` (Telegram
   Setup Wizard), enter your Telegram API ID and API Hash from https://my.telegram.org/apps, your
   phone number, and the verification code (plus 2FA password if required). Private/invite links
   still use Telethon.

API credentials are saved to `.env` (mode `600`) and never logged or exposed in API responses.

### Public channels and known limits

- Adding a public channel creates `source = "web"` and works with empty `API_ID`/`API_HASH`.
- tgfeed exposes only the newest ~20 posts per request (no pagination). History starts with the
  newest ~20 posts and grows as new posts arrive; `sync_history_limit` does not apply to web
  channels. After downtime or a busy period posts can be missed; the worker logs a `possible gap`
  warning instead of patching tgfeed.
- The tgfeed sidecar lives only on the Compose network; its port `8080` is **not** published to the
  host. If you need an HTTP(S) proxy for `t.me` or Telegram CDN photo downloads, set `HTTPS_PROXY`
  in `.env`. From inside a container, a host proxy must be reachable via `host.docker.internal` or
  the host gateway IP — **not** `127.0.0.1`.

The administrator setup endpoint is guarded: once a user exists it returns `403`, so an initialized
installation cannot be taken over through the setup endpoint.

## Re-running the installer

`./setup.sh` is safe to re-run. It:
- Never overwrites an existing `.env`.
- Never regenerates existing database credentials or secrets.
- Never deletes PostgreSQL data, media, or Telegram sessions.
- Treats an existing installation as an upgrade/reconciliation.

## What is NOT done automatically

- Docker is **not** installed automatically. Install it yourself first.
- You do **not** need to edit `.env` manually.
- You do **not** need to run Alembic or configure PostgreSQL manually.

## Uninstall

Remove containers and network while preserving data:

```bash
./telegramfeed uninstall
```

Permanently delete all data (requires `DELETE` confirmation):

```bash
./telegramfeed uninstall --purge
```
