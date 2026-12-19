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
git clone https://github.com/ArzJafar/TelegramFeed.git
cd TelegramFeed
chmod +x setup.sh telegramfeed
./setup.sh
```

### What happens

1. **Preflight** — checks OS/arch, Docker CLI, Docker daemon, Docker Compose v2, Docker access
   permissions, utilities, disk space, ports, Compose validity, and project consistency.
2. **Configuration** — generates `.env` with strong random secrets (mode `600`). Secrets are never
   printed. `.env` is never committed.
3. **Build** — builds the API/worker images (including the frontend).
4. **Database** — starts PostgreSQL, waits for readiness, applies migrations.
5. **Services** — starts API and Worker, waits for API readiness.
6. **Summary** — prints the application URL, Telegram Setup Wizard URL, and management commands.

### First-time setup (web interface, no terminal required)

1. Open `http://localhost:8000` (port is `API_PORT` in `.env`, default `8000`).
2. Create the administrator account (username + password, 8–128 chars).
3. Log in.
4. Open `http://localhost:8000/telegram-setup` (Telegram Setup Wizard).
5. Enter your Telegram API ID and API Hash from https://my.telegram.org/apps.
6. Enter your phone number (with country code, e.g. `+989123456789`).
7. Enter the verification code Telegram sends; enter your 2FA password if required.
8. Click "Continue to Channels" — add public channels and synchronize them.

API credentials are saved to `.env` (mode `600`) and never logged or exposed in API responses.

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
