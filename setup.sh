#!/usr/bin/env bash
# =============================================================================
# TelegramFeed one-shot installer
#   ./setup.sh                     interactive, English (default)
#   ./setup.sh --lang fa           interactive, Persian
#   ./setup.sh --lang en
#   ./setup.sh --non-interactive   defaults (still needs Telegram/admin via CLI or web wizard)
#
# Guarantees:
#   - Never overwrites an existing .env without explicit consent.
#   - Never prints secrets to the terminal/logs.
#   - Idempotent: re-running does not delete data (no `down -v`).
#   - Does not require the user to touch .env, Docker network, or DB internals.
# =============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# ---------- language ----------
LANG_CHOICE="en"
NON_INTERACTIVE=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --lang) LANG_CHOICE="${2:-en}"; shift 2 ;;
    --lang=*) LANG_CHOICE="${1#*=}"; shift ;;
    --non-interactive) NON_INTERACTIVE=1; shift ;;
    -h|--help) echo "Usage: ./setup.sh [--lang fa|en] [--non-interactive]"; exit 0 ;;
    *) shift ;;
  esac
done
case "$LANG_CHOICE" in fa|en) ;; *) LANG_CHOICE="en" ;; esac

if [[ "$NON_INTERACTIVE" -eq 0 && "$LANG_CHOICE" == "en" ]]; then
  # Only prompt for language if stdin is a TTY
  if [[ -t 0 ]]; then
    printf 'Language / زبان [en/fa] (Enter=en): '
    read -r ans || true
    [[ "${ans:-en}" == "fa" ]] && LANG_CHOICE="fa"
  fi
fi

# ---------- strings ----------
if [[ "$LANG_CHOICE" == "fa" ]]; then
  L_OS="تشخیص سیستم عامل..."; L_ARCH="معماری: "
  L_NODOCKER="Docker/Compose پیدا نشد. لطفاً Docker نصب کنید: https://docs.docker.com/get-docker/"
  L_UNSUPPORTED="توزیع/معماری پشتیبانی‌نشده است: %s"
  L_DISK="فضای دیسک کافی نیست (حداقل 5 GB پیشنهاد)."
  L_PORT="پورت %s در استفاده است."
  L_ENV_EXISTS="فایل .env از قبل وجود دارد و بازنویسی نشد."
  L_ENV_CREATED="فایل .env تولید شد (مجوز 600)."
  L_SECRETS="تولید کلید/رمز امن..."
  L_BUILD="ساخت تصویرها..."
  L_UP="راه‌اندازی سرویس‌ها..."
  L_WAIT_DB="در انتظار آماده شدن PostgreSQL..."
  L_MIGRATE="اجرا کردن Migrationها..."
  L_HEALTH="بررسی سلامت سرویس‌ها..."
  L_TG="برای اتصال تلگرام به API ID/Hash نیاز دارید: https://my.telegram.org/apps"
  L_TG_NEXT="قدم بعدی: ./telegramfeed telegram setup   (API ID/Hash + شماره/کد/2FA)"
  L_ADMIN_NEXT="ساخت مدیر: ./telegramfeed admin create   (یا Setup Wizard وب)"
  L_DONE="نصب سرویس‌ها کامل شد."
  L_URL="دسترسی برنامه: %s"
  L_MGMT="مدیریت: ./telegramfeed status | logs | backup | restore | telegram connect"
  L_NO_DOCKER="Docker/Compose در دسترس نیست؛ نصب کامل ممکن نیست."
  L_RESTART="برای راه‌اندازی مجدد: ./telegramfeed start"
else
  L_OS="Detecting OS..."; L_ARCH="Arch: "
  L_NODOCKER="Docker/Compose not found. Install Docker: https://docs.docker.com/get-docker/"
  L_UNSUPPORTED="Unsupported OS/arch: %s"
  L_DISK="Low disk space (>=5 GB recommended)."
  L_PORT="Port %s is in use."
  L_ENV_EXISTS=".env already exists; not overwriting it."
  L_ENV_CREATED=".env created (permissions 600)."
  L_SECRETS="Generating secure keys/passwords..."
  L_BUILD="Building images..."
  L_UP="Starting services..."
  L_WAIT_DB="Waiting for PostgreSQL..."
  L_MIGRATE="Running migrations..."
  L_HEALTH="Checking health..."
  L_TG="Telegram needs API ID/Hash: https://my.telegram.org/apps"
  L_TG_NEXT="Next: ./telegramfeed telegram setup   (API ID/Hash + phone/code/2FA)"
  L_ADMIN_NEXT="Create admin: ./telegramfeed admin create   (or the web Setup Wizard)"
  L_DONE="Services are up."
  L_URL="App URL: %s"
  L_MGMT="Manage: ./telegramfeed status | logs | backup | restore | telegram connect"
  L_NO_DOCKER="Docker/Compose not available; full install cannot proceed."
  L_RESTART="To start again: ./telegramfeed start"
fi

log() { printf '[telegramfeed] %s\n' "$*"; }
warn() { printf '[telegramfeed][warn] %s\n' "$*" >&2; }
die() { printf '[telegramfeed][error] %s\n' "$*" >&2; exit 1; }
fmt() { local t="$1"; shift; printf "$t" "$@"; }

# ---------- compose detection ----------
# Prefer docker compose when a usable Docker API is reachable (docker daemon or
# a DOCKER_HOST socket such as podman's docker-compatible API). Otherwise fall
# back to podman compose / podman-compose.
compose_runtime_usable() {
  case "$1" in
    "docker compose"|"docker-compose") docker info >/dev/null 2>&1 ;;
    "podman compose") podman info >/dev/null 2>&1 ;;
    "podman-compose") podman info >/dev/null 2>&1 ;;
    *) return 1 ;;
  esac
}
detect_compose() {
  local cand
  for cand in "docker compose" "docker-compose" "podman compose" "podman-compose"; do
    case "$cand" in
      "docker compose") docker compose version >/dev/null 2>&1 || continue ;;
      "docker-compose") command -v docker-compose >/dev/null 2>&1 || continue ;;
      "podman compose") podman compose version >/dev/null 2>&1 || continue ;;
      "podman-compose") command -v podman-compose >/dev/null 2>&1 || continue ;;
    esac
    if compose_runtime_usable "$cand"; then echo "$cand"; return 0; fi
  done
  return 1
}
COMPOSE_BIN=""
# ---------- podman socket discovery ----------
# `podman compose` (the docker-compose plugin) needs DOCKER_HOST to point at a
# running podman socket. Discover a usable one if DOCKER_HOST is not already set.
discover_podman_socket() {
  [[ -n "${DOCKER_HOST:-}" ]] && return 0
  local uid="${EUID:-$(id -u)}"
  local xdg="${XDG_RUNTIME_DIR:-/run/user/$uid}"
  local candidates=(
    "/run/user/$uid/podman/podman.sock"
    "$xdg/podman/podman.sock"
    "/tmp/kilo/podman.sock"
  )
  local sock
  for sock in "${candidates[@]}"; do
    if [[ -S "$sock" ]] && DOCKER_HOST="unix://$sock" podman info >/dev/null 2>&1; then
      export DOCKER_HOST="unix://$sock"
      return 0
    fi
  done
  return 1
}
compose() {
  # shellcheck disable=SC2086
  $COMPOSE_BIN "$@"
}

# ---------- preflight ----------
preflight() {
  log "$L_OS"
  local os="" os_version="" arch
  if [[ -f /etc/os-release ]]; then
    # shellcheck disable=SC1091
    . /etc/os-release
    os="${ID:-unknown}"; os_version="${VERSION_ID:-}"
  fi
  arch="$(uname -m)"
  case "$arch" in x86_64|amd64|arm64|aarch64) : ;; *) die "$(fmt "$L_UNSUPPORTED" "$os/$arch")" ;; esac
  case "$os" in fedora|ubuntu|debian|linuxmint|pop) : ;; *)
    warn "$(fmt "$L_UNSUPPORTED" "$os/$arch") (continuing; Docker-based install may still work)"
    ;; esac
  log "$L_ARCH$os $os_version / $arch"

  if ! COMPOSE_BIN="$(detect_compose)"; then die "$L_NODOCKER"; fi
  if [[ "$COMPOSE_BIN" == "podman compose"* ]]; then
    discover_podman_socket || die "podman compose is available but no running podman socket was found."
  fi
  log "Using compose: $COMPOSE_BIN${DOCKER_HOST:+ (DOCKER_HOST=$DOCKER_HOST)}"

  local avail_gb
  avail_gb=$(df -BG "$SCRIPT_DIR" | awk 'NR==2 {gsub("G","",$4); print $4}')
  if [[ "${avail_gb:-0}" -lt 5 ]]; then warn "$L_DISK"; fi

  local port="${API_PORT:-8000}"
  if command -v ss >/dev/null 2>&1 && ss -lntu 2>/dev/null | grep -q ":${port} "; then warn "$(fmt "$L_PORT" "$port")"; fi
  return 0
}

# ---------- secrets / .env ----------
generate_secret() {
  if command -v openssl >/dev/null 2>&1; then openssl rand -hex 32
  else head -c 48 /dev/urandom | od -An -tx1 | tr -d ' \n'; fi
}

generate_env() {
  if [[ -f .env ]]; then
    # Never overwrite without consent
    if [[ "$NON_INTERACTIVE" -eq 0 && -t 0 ]]; then
      printf '.env already exists. Overwrite? [y/N]: '
      read -r ans || true
      case "${ans:-}" in [yY]*) ;; *) log "$L_ENV_EXISTS"; return 0 ;; esac
    else
      log "$L_ENV_EXISTS"; return 0
    fi
  fi
  log "$L_SECRETS"
  local secret dbpass dbname dbuser api_port
  secret="$(generate_secret)"
  dbpass="$(generate_secret)"
  dbname="telegramfeed"; dbuser="telegramfeed"
  api_port="${API_PORT:-8000}"

  umask 077
  cat > .env <<EOF
# Generated by TelegramFeed setup.sh — secrets; never commit. Permissions: 600
POSTGRES_USER=${dbuser}
POSTGRES_PASSWORD=${dbpass}
POSTGRES_DB=${dbname}
API_PORT=${api_port}

API_ID=
API_HASH=
SESSION_NAME=telegramfeed_session

SECRET_KEY=${secret}
DATABASE_URL=postgresql+asyncpg://${dbuser}:${dbpass}@db:5432/${dbname}
APP_BASE_PATH=/
PUBLIC_BASE_URL=http://localhost:${api_port}
TRUSTED_EMBED_ORIGINS=
CORS_ORIGINS=
ENVIRONMENT=development

MEDIA_ENABLED=true
MEDIA_MAX_SIZE_MB=50
MEDIA_ROOT=/data/media
SESSION_PATH=/data/session

SESSION_COOKIE_SAMESITE=Lax

SYNC_INTERVAL_SECONDS=300
SYNC_HISTORY_LIMIT=200
EOF
  chmod 600 .env
  log "$L_ENV_CREATED"
}

# ---------- stack lifecycle ----------
read_env() {
  # read simple KEY=VALUE from .env into vars (no secrets printed)
  POSTGRES_USER="$(grep -E '^POSTGRES_USER=' .env | cut -d= -f2- || true)"
  POSTGRES_DB="$(grep -E '^POSTGRES_DB=' .env | cut -d= -f2- || true)"
  API_PORT="$(grep -E '^API_PORT=' .env | cut -d= -f2- || true)"
  POSTGRES_USER="${POSTGRES_USER:-telegramfeed}"
  POSTGRES_DB="${POSTGRES_DB:-telegramfeed}"
  API_PORT="${API_PORT:-8000}"
}

up_stack() {
  log "$L_BUILD"
  compose build || die "image build failed"
  # Start only the database first and wait for it to be healthy.
  log "$L_UP (db)"
  compose up -d db
  log "$L_WAIT_DB"
  local i
  for i in $(seq 1 60); do
    if compose exec -T db pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB" >/dev/null 2>&1; then
      log "PostgreSQL is ready."
      break
    fi
    sleep 2
    if [[ "$i" -eq 60 ]]; then die "PostgreSQL did not become ready in time. Check: ./telegramfeed logs db"; fi
  done
  # Run migrations explicitly (portable across Compose implementations).
  log "$L_MIGRATE"
  compose run --rm migrate || die "migration failed; check: ./telegramfeed logs migrate"
  # Start the API and worker now that the schema exists.
  log "$L_UP (api+worker)"
  compose up -d api worker
  # Readiness gate: poll /api/v1/health/ready until the API + DB are up.
  log "$L_HEALTH"
  local api_port="${API_PORT:-8000}"
  local ready=0
  local i
  for i in $(seq 1 60); do
    if curl -fsS "http://127.0.0.1:${api_port}/api/v1/health/ready" >/dev/null 2>&1; then
      log "API is ready."
      ready=1
      break
    fi
    sleep 2
  done
  if [[ "$ready" -eq 0 ]]; then
    die "API did not become ready in time. Check: ./telegramfeed logs api"
  fi
  compose ps || true
}

validate_production() {
  local env
  env="$(grep -E '^ENVIRONMENT=' .env | cut -d= -f2- || true)"
  env="${env:-development}"
  if [[ "$env" != "production" ]]; then
    return 0
  fi
  log "Validating production configuration..."
  local missing=() api_id api_hash secret_key
  api_id="$(grep -E '^API_ID=' .env | cut -d= -f2- || true)"
  api_hash="$(grep -E '^API_HASH=' .env | cut -d= -f2- || true)"
  secret_key="$(grep -E '^SECRET_KEY=' .env | cut -d= -f2- || true)"
  [[ -z "${api_id:-}" ]] && missing+=("API_ID")
  [[ -z "${api_hash:-}" ]] && missing+=("API_HASH")
  case "${secret_key:-}" in
    ""|telegramfeed_change_me|change_me_in_production) missing+=("SECRET_KEY") ;;
  esac
  if [[ ${#missing[@]} -gt 0 ]]; then
    die "Production mode requires these .env values: ${missing[*]}"
  fi
  log "Production configuration validated."
}

main() {
  echo "=============================================="
  echo "  TelegramFeed Installer / نصب‌کننده"
  echo "=============================================="
  preflight
  generate_env
  read_env
  validate_production
  up_stack
  echo
  log "$L_TG"
  log "$L_TG_NEXT"
  log "$L_ADMIN_NEXT"
  log "$L_DONE"
  log "$(fmt "$L_URL" "http://localhost:${API_PORT}")"
  log "$L_MGMT"
  log "$L_RESTART"
}

main "$@"
