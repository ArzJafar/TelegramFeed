#!/usr/bin/env bash
# =============================================================================
# TelegramFeed installer
#   ./setup.sh                     interactive (English)
#   ./setup.sh --non-interactive   defaults (Telegram/admin via CLI or web wizard)
#
# Guarantees:
#   - Never overwrites an existing .env.
#   - Never prints secrets to the terminal or logs.
#   - Idempotent: re-running does not delete data (no `down -v`).
#   - Never installs Docker automatically.
#   - Docker Compose (v2) is the supported runtime.
# =============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

NON_INTERACTIVE=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --non-interactive) NON_INTERACTIVE=1; shift ;;
    -h|--help) echo "Usage: ./setup.sh [--non-interactive]"; exit 0 ;;
    *) echo "Unknown option: $1" >&2; echo "Usage: ./setup.sh [--non-interactive]" >&2; exit 2 ;;
  esac
done

# ---------- constants ----------
readonly MIN_DISK_GB=5
readonly API_PORT_DEFAULT=8000
readonly COMPOSE_FILE="docker-compose.yml"

# ---------- strings (English only) ----------
S_TITLE="TelegramFeed Installer"
S_PREFLIGHT="Checking prerequisites..."
S_CONFIG="Validating configuration..."
S_COMPOSE="Validating Docker Compose configuration..."
S_BUILD="Building application images..."
S_DB_START="Starting PostgreSQL..."
S_DB_WAIT="Waiting for PostgreSQL readiness..."
S_MIGRATE="Applying database migrations..."
S_SERVICES="Starting tgfeed, API and Worker..."
S_TGFEED_WAIT="Verifying tgfeed readiness..."
S_API_WAIT="Verifying API readiness..."
S_WORKER_WAIT="Verifying Worker status..."
S_DONE="Installation complete."
S_OS="Operating system"
S_ARCH="CPU architecture"
S_DOCKER_CLI="Docker CLI"
S_DOCKER_DAEMON="Docker daemon"
S_COMPOSE_V2="Docker Compose v2"
S_DOCKER_PERM="Docker access permission"
S_UTILITIES="Required utilities"
S_DISK="Available disk space"
S_PORTS="Required ports"
S_COMPOSE_VALID="Compose file validity"
S_PROJECT="Project consistency"
S_ENV_EXISTS=".env already exists; preserving it."
S_ENV_CREATED=".env created (permissions 600). Secrets never printed."
S_ENV_REPAIR=".env is incomplete; repair it or re-run interactively."
S_NO_ENV_NO_DATA=".env is missing but existing TelegramFeed data was detected."
S_RECOVERY="Recovery: restore a valid .env from backup, or run: ./telegramfeed uninstall --purge"
S_URL="Application URL: http://localhost:%s"
S_WIZARD_URL="Telegram Setup Wizard: http://localhost:%s/telegram-setup"
S_ADMIN="First-time admin setup: http://localhost:%s/setup  (or run: ./telegramfeed admin create)"
S_TG="Telegram setup (optional, private channels only): ./telegramfeed telegram setup  (API ID/Hash from https://my.telegram.org/apps)"
S_MGMT="Manage: ./telegramfeed status | logs | backup | restore | doctor | update"
S_BACKUP="Backup: ./telegramfeed backup"
S_RESTART="Start again: ./telegramfeed start"
S_FRESH="Fresh installation detected."
S_EXISTING="Existing installation detected (upgrade/reconciliation)."
S_DATA_PRESERVED="PostgreSQL data, media, Telegram sessions, and secrets are preserved."

log()   { printf '[telegramfeed] %s\n' "$*"; }
step()  { printf '\n== %s ==\n' "$*"; }
warn()  { printf '[telegramfeed][warn] %s\n' "$*" >&2; }
die()   { printf '[telegramfeed][error] %s\n' "$*" >&2; exit 1; }

# ---------- helpers ----------
have() { command -v "$1" >/dev/null 2>&1; }

# URL-encode a value for safe inclusion in DATABASE_URL.
urlencode() {
  local val="$1"
  if have python3; then
    python3 -c 'import urllib.parse, sys; print(urllib.parse.quote(sys.argv[1], safe=""))' "$val"
  elif have python; then
    python -c 'import urllib.parse, sys; print(urllib.parse.quote(sys.argv[1], safe=""))' "$val"
  else
    # Fallback: percent-encode anything that is not [A-Za-z0-9_.-~]
    local out="" i c ch
    for ((i=0; i<${#val}; i++)); do
      c="${val:$i:1}"
      case "$c" in
        [A-Za-z0-9_.-~]) out+="$c" ;;
        *) printf -v ch '%%%02x' "'$c"; out+="$ch" ;;
      esac
    done
    printf '%s' "$out"
  fi
}

generate_secret() {
  if have openssl; then openssl rand -hex 32
  else head -c 48 /dev/urandom | od -An -tx1 | tr -d ' \n'; fi
}

# ---------- compose detection ----------
detect_compose() {
  local cand
  for cand in "docker compose" "docker-compose"; do
    case "$cand" in
      "docker compose")
        docker compose version >/dev/null 2>&1 || continue
        ;;
      "docker-compose")
        command -v docker-compose >/dev/null 2>&1 || continue
        ;;
    esac
    if docker info >/dev/null 2>&1 || [[ "$cand" == "docker-compose" ]]; then
      echo "$cand"; return 0
    fi
  done
  return 1
}

COMPOSE_BIN=""
compose() { # shellcheck disable=SC2086
  $COMPOSE_BIN "$@"
}

# ---------- preflight ----------
check_os_arch() {
  local os="" arch
  if [[ -f /etc/os-release ]]; then
    # shellcheck disable=SC1091
    . /etc/os-release
    os="${ID:-unknown}"
  fi
  arch="$(uname -m)"
  case "$arch" in x86_64|amd64|arm64|aarch64) : ;; *)
    die "Unsupported CPU architecture: $arch (supported: x86_64/amd64, arm64/aarch64)" ;;
  esac
  case "$os" in fedora|ubuntu|debian|linuxmint|pop|rhel|centos|alpine|arch) : ;; *)
    warn "OS '$os' is not explicitly tested; Docker-based install may still work" ;;
  esac
  log "$S_OS: $os"
  log "$S_ARCH: $arch"
}

check_docker_cli() {
  if ! have docker; then
    die "Docker CLI is not installed. Install Docker Engine: https://docs.docker.com/engine/install/"
  fi
  log "$S_DOCKER_CLI: $(docker --version 2>/dev/null | head -1)"
}

check_docker_daemon() {
  if ! docker info >/dev/null 2>&1; then
    die "Docker daemon is not reachable. Start Docker (e.g. 'sudo systemctl start docker') and ensure your user can access it: https://docs.docker.com/engine/install/linux-postinstall/"
  fi
  log "$S_DOCKER_DAEMON: reachable"
}

check_docker_permission() {
  # docker info succeeding already implies the user can talk to the daemon.
  # Verify we can list containers (a stronger permission check).
  if ! docker ps >/dev/null 2>&1; then
    die "Current user cannot access the Docker daemon. Add your user to the 'docker' group: https://docs.docker.com/engine/install/linux-postinstall/"
  fi
  log "$S_DOCKER_PERM: OK"
}

check_compose_v2() {
  if ! COMPOSE_BIN="$(detect_compose)"; then
    die "Docker Compose v2 is not available. Install it: https://docs.docker.com/compose/install/"
  fi
  local ver
  ver="$($COMPOSE_BIN version --short 2>/dev/null || $COMPOSE_BIN version 2>/dev/null | head -1)"
  log "$S_COMPOSE_V2: $COMPOSE_BIN ($ver)"
}

check_utilities() {
  local missing=()
  for u in curl ss awk grep cut mktemp tar; do
    if ! have "$u"; then missing+=("$u"); fi
  done
  if [[ ${#missing[@]} -gt 0 ]]; then
    die "Missing required utilities: ${missing[*]}"
  fi
  log "$S_UTILITIES: OK"
}

check_disk() {
  local avail_gb
  avail_gb="$(df -BG "$SCRIPT_DIR" | awk 'NR==2 {gsub("G","",$4); print $4}')"
  avail_gb="${avail_gb:-0}"
  if [[ "$avail_gb" -lt "$MIN_DISK_GB" ]]; then
    warn "Low disk space: ${avail_gb} GB available (${MIN_DISK_GB} GB recommended)"
  else
    log "$S_DISK: ${avail_gb} GB available"
  fi
}

check_ports() {
  local port="${API_PORT:-$API_PORT_DEFAULT}"
  if [[ -f .env ]]; then
    local p
    p="$(grep -E '^API_PORT=' .env | cut -d= -f2- || true)"
    [[ -n "${p:-}" ]] && port="$p"
  fi
  if have ss && ss -lntu 2>/dev/null | grep -q ":${port} "; then
    warn "Port $port appears to be in use (API_PORT=$port). Free it or change API_PORT in .env."
  else
    log "$S_PORTS: port $port available"
  fi
}

check_compose_validity() {
  if [[ ! -f "$COMPOSE_FILE" ]]; then
    die "Compose file not found: $COMPOSE_FILE"
  fi
  if ! compose config -q >/dev/null 2>&1; then
    die "Docker Compose configuration is invalid ($COMPOSE_FILE). Run: $COMPOSE_BIN config"
  fi
  log "$S_COMPOSE_VALID: $COMPOSE_FILE valid"
}

check_project_consistency() {
  if [[ ! -d backend/app ]]; then
    die "Project inconsistency: backend/app not found. Run setup.sh from the TelegramFeed project root."
  fi
  if [[ ! -f backend/Dockerfile ]]; then
    die "Project inconsistency: backend/Dockerfile not found."
  fi
  if [[ ! -f frontend/package.json ]]; then
    die "Project inconsistency: frontend/package.json not found."
  fi
  log "$S_PROJECT: OK"
}

check_submodules() {
  # The tgfeed sidecar is vendored as a git submodule and built from ./vendor/tgfeed.
  if [[ ! -f vendor/tgfeed/Dockerfile || ! -f vendor/tgfeed/go.mod ]]; then
    if have git && git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
      log "Initializing git submodules (vendor/tgfeed)..."
      git submodule update --init --recursive >/dev/null 2>&1 || \
        die "Failed to initialize git submodules. Run: git submodule update --init --recursive"
    fi
  fi
  if [[ ! -f vendor/tgfeed/Dockerfile || ! -f vendor/tgfeed/go.mod ]]; then
    die "tgfeed submodule is missing at vendor/tgfeed. Clone with: git clone --recurse-submodules <repo>  (or run: git submodule update --init --recursive)"
  fi
  log "tgfeed submodule: present"
}

preflight() {
  step "$S_PREFLIGHT"
  check_os_arch
  check_docker_cli
  check_docker_daemon
  check_docker_permission
  check_compose_v2
  check_utilities
  check_disk
  check_ports
  check_compose_validity
  check_project_consistency
  check_submodules
  log "Prerequisites OK."
}

# ---------- environment ----------
# Detect whether an installation already exists.
env_exists() { [[ -f .env ]]; }

containers_exist() {
  compose ps -aq 2>/dev/null | grep -q .
}

volumes_exist() {
  # Match both legacy unprefixed volumes and Compose project-prefixed volumes.
  docker volume ls 2>/dev/null | awk 'NR>1 {print $2}' | \
    grep -Eq '(^|_)telegramfeed_(db_data|media|session)$'
}

existing_installation_detected() {
  env_exists || containers_exist || volumes_exist
}

# Read simple KEY=VALUE from .env (never prints values).
read_env_file() {
  POSTGRES_USER="$(grep -E '^POSTGRES_USER=' .env 2>/dev/null | cut -d= -f2- || true)"
  POSTGRES_PASSWORD="$(grep -E '^POSTGRES_PASSWORD=' .env 2>/dev/null | cut -d= -f2- || true)"
  POSTGRES_DB="$(grep -E '^POSTGRES_DB=' .env 2>/dev/null | cut -d= -f2- || true)"
  API_PORT="$(grep -E '^API_PORT=' .env 2>/dev/null | cut -d= -f2- || true)"
  API_ID="$(grep -E '^API_ID=' .env 2>/dev/null | cut -d= -f2- || true)"
  API_HASH="$(grep -E '^API_HASH=' .env 2>/dev/null | cut -d= -f2- || true)"
  SECRET_KEY="$(grep -E '^SECRET_KEY=' .env 2>/dev/null | cut -d= -f2- || true)"
  DATABASE_URL="$(grep -E '^DATABASE_URL=' .env 2>/dev/null | cut -d= -f2- || true)"
  SESSION_NAME="$(grep -E '^SESSION_NAME=' .env 2>/dev/null | cut -d= -f2- || true)"
  POSTGRES_USER="${POSTGRES_USER:-telegramfeed}"
  POSTGRES_DB="${POSTGRES_DB:-telegramfeed}"
  API_PORT="${API_PORT:-$API_PORT_DEFAULT}"
  SESSION_NAME="${SESSION_NAME:-telegramfeed_session}"
}

# Validate that required .env keys are present (values never printed).
validate_env_keys() {
  local missing=() key val
  for key in POSTGRES_USER POSTGRES_PASSWORD POSTGRES_DB API_PORT SECRET_KEY DATABASE_URL SESSION_NAME; do
    val="$(grep -E "^${key}=" .env 2>/dev/null | cut -d= -f2- || true)"
    if [[ -z "${val:-}" ]]; then
      missing+=("$key")
    fi
  done
  if [[ ${#missing[@]} -gt 0 ]]; then
    warn ".env is incomplete: missing ${missing[*]}"
    return 1
  fi
  return 0
}

env_permissions_ok() {
  local perms
  perms="$(stat -c '%a' .env 2>/dev/null || echo unknown)"
  if [[ "$perms" != "600" ]]; then
    warn ".env permissions are $perms (expected 600). Fixing."
    chmod 600 .env 2>/dev/null || true
  fi
}

generate_env() {
  if env_exists; then
    log "$S_ENV_EXISTS"
    return 0
  fi
  # If .env is missing but existing data exists, refuse to generate blindly.
  if containers_exist || volumes_exist; then
    die "$S_NO_ENV_NO_DATA

Existing TelegramFeed containers or volumes were detected, but no .env file.
Generating a new database password now would mismatch the existing database.
$S_RECOVERY"
  fi
  step "$S_CONFIG"
  log "Generating secure keys and passwords..."
  local secret dbpass dbname dbuser api_port
  secret="$(generate_secret)"
  dbpass="$(generate_secret)"
  dbname="telegramfeed"; dbuser="telegramfeed"
  api_port="${API_PORT:-$API_PORT_DEFAULT}"

  # URL-encode the password so DATABASE_URL is valid even with special characters.
  local dbpass_enc
  dbpass_enc="$(urlencode "$dbpass")"

  (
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
DATABASE_URL=postgresql+asyncpg://${dbuser}:${dbpass_enc}@db:5432/${dbname}
APP_BASE_PATH=/
PUBLIC_BASE_URL=http://localhost:${api_port}
TRUSTED_EMBED_ORIGINS=
CORS_ORIGINS=
ENVIRONMENT=production

MEDIA_ENABLED=true
MEDIA_MAX_SIZE_MB=50
MEDIA_ROOT=/data/media
SESSION_PATH=/data/session

SESSION_COOKIE_SAMESITE=Lax

SYNC_INTERVAL_SECONDS=300
SYNC_HISTORY_LIMIT=200

# Public channels via the internal tgfeed sidecar (no host port published).
TGFEED_URL=http://tgfeed:8080
# Optional HTTP(S) proxy for tgfeed and worker CDN downloads. If the proxy runs
# on the host, use host.docker.internal (or the host gateway IP), NOT 127.0.0.1.
HTTPS_PROXY=
EOF
  )
  chmod 600 .env
  log "$S_ENV_CREATED"
}

repair_env() {
  step "$S_CONFIG"
  if ! validate_env_keys; then
    if [[ "$NON_INTERACTIVE" -eq 1 ]]; then
      die "$S_ENV_REPAIR  (non-interactive mode; complete .env manually)"
    fi
    echo "$S_ENV_REPAIR"
    printf "Repair .env now? [y/N]: "
    read -r ans || true
    case "${ans:-}" in [yY]*)
      # Preserve existing values; only fill in missing required ones.
      local missing=() key val
      for key in POSTGRES_USER POSTGRES_PASSWORD POSTGRES_DB API_PORT SECRET_KEY DATABASE_URL SESSION_NAME; do
        val="$(grep -E "^${key}=" .env 2>/dev/null | cut -d= -f2- || true)"
        if [[ -z "${val:-}" ]]; then missing+=("$key"); fi
      done
      if [[ ${#missing[@]} -gt 0 ]]; then
        warn "Cannot auto-repair missing secrets (${missing[*]}). Edit .env manually (mode 600) and re-run."
        die "Incomplete .env: ${missing[*]}"
      fi
      ;; *)
      die "Incomplete .env; aborting." ;;
    esac
  fi
  env_permissions_ok
  log ".env validated (values never printed)."
}

# ---------- stack lifecycle ----------
wait_for_db() {
  step "$S_DB_WAIT"
  local i
  for i in $(seq 1 60); do
    if compose exec -T db pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB" >/dev/null 2>&1; then
      log "PostgreSQL is ready."
      return 0
    fi
    sleep 2
  done
  die "PostgreSQL did not become ready in time. Check: ./telegramfeed logs db"
}

run_migrations() {
  step "$S_MIGRATE"
  if ! compose run --rm migrate >/dev/null 2>&1; then
    # Show output on failure for diagnostics.
    compose run --rm migrate || die "Database migration failed. Check: ./telegramfeed logs migrate"
  fi
  log "Database migrations applied."
}

wait_for_tgfeed() {
  step "$S_TGFEED_WAIT"
  local i
  for i in $(seq 1 60); do
    if compose exec -T tgfeed nc -z 127.0.0.1 8080 >/dev/null 2>&1; then
      log "tgfeed is ready (internal port 8080)."
      return 0
    fi
    sleep 2
  done
  die "tgfeed did not become ready in time. Check: ./telegramfeed logs tgfeed"
}

wait_for_api() {
  step "$S_API_WAIT"
  local api_port="${API_PORT:-$API_PORT_DEFAULT}"
  local ready=0 i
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
}

verify_worker() {
  step "$S_WORKER_WAIT"
  if compose ps --status running --services 2>/dev/null | grep -qx worker; then
    log "Worker is running."
  else
    warn "Worker is not in 'running' state. Check: ./telegramfeed logs worker"
  fi
}

up_stack() {
  step "$S_BUILD"
  compose build >/dev/null 2>&1 || {
    compose build || die "Image build failed. Check: ./telegramfeed logs api"
  }
  log "Application images built."

  step "$S_DB_START"
  compose up -d db >/dev/null 2>&1 || compose up -d db || die "Failed to start PostgreSQL."
  wait_for_db

  run_migrations

  step "$S_SERVICES"
  compose up -d tgfeed api worker >/dev/null 2>&1 || compose up -d tgfeed api worker || die "Failed to start tgfeed, API and Worker."
  wait_for_tgfeed
  wait_for_api
  verify_worker
}

print_summary() {
  step "$S_DONE"
  log "$S_DATA_PRESERVED"
  echo
  printf "$S_URL\n" "${API_PORT:-$API_PORT_DEFAULT}"
  printf "$S_WIZARD_URL\n" "${API_PORT:-$API_PORT_DEFAULT}"
  echo
  printf "$S_ADMIN\n" "${API_PORT:-$API_PORT_DEFAULT}"
  log "$S_TG"
  echo
  log "$S_MGMT"
  log "$S_BACKUP"
  echo
  log "$S_RESTART"
}

# ---------- main ----------
main() {
  echo "=============================================="
  echo "  $S_TITLE"
  echo "=============================================="
  echo

  preflight

  if env_exists; then
    log "$S_EXISTING"
    read_env_file
    repair_env
  elif containers_exist || volumes_exist; then
    die "$S_NO_ENV_NO_DATA

Existing TelegramFeed containers or volumes were detected, but no .env file.
Generating a new database password now would mismatch the existing database.
$S_RECOVERY"
  else
    log "$S_FRESH"
    generate_env
    read_env_file
  fi

  step "$S_COMPOSE"
  up_stack

  echo
  print_summary
}

main "$@"
