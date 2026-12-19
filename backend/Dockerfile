# TelegramFeed — Backend (API + worker) Dockerfile (multi-stage: builds the Vue frontend)
# Build context: repository root
# Runtime: python:3.13-slim, non-root. Frontend dist served from /app/frontend-dist.

# ---- Stage 1: build the frontend ----
FROM node:20-alpine AS frontend-build
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# ---- Stage 2: python runtime ----
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
        curl \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Python dependencies
COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Application + migrations + alembic
COPY backend/app/ ./app/
COPY backend/alembic.ini ./alembic.ini
COPY backend/migrations/ ./migrations/
# Entrypoint used by the migrate service to wait for postgres then run alembic.
COPY backend/docker-wait-migrate.sh ./docker-wait-migrate.sh
RUN chmod +x /app/docker-wait-migrate.sh

# Prebuilt frontend (served by the API for a single-container web UI)
COPY --from=frontend-build /build/frontend/dist ./frontend-dist

# Non-root user
RUN useradd --create-home --shell /bin/bash telegramfeed && \
    chown -R telegramfeed:telegramfeed /app && \
    mkdir -p /data/media /data/session && \
    chown -R telegramfeed:telegramfeed /data
USER telegramfeed

EXPOSE 8000

# Default command (API). docker-compose overrides for worker/migrate.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
