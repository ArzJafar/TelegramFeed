# TelegramFeed — Backend Dockerfile
# Build context: repository root
# Entrypoints: API (`python -m app.main` via uvicorn) or Worker (`python -m app.worker.main`)
# Alembic migrations run via `alembic upgrade head` from /app/backend.

FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# System dependencies (minimal; no Redis/MinIO/etc.)
RUN apt-get update && apt-get install -y --no-install-recommends \
        curl \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Python dependencies
COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Application code
COPY backend/app/ ./app/
COPY backend/alembic.ini ./alembic.ini
COPY backend/migrations/ ./migrations/

# Non-root user
RUN useradd --create-home --shell /bin/bash telegramfeed && \
    chown -R telegramfeed:telegramfeed /app
USER telegramfeed

EXPOSE 8000

# Default command (API). docker-compose overrides for worker/migrate.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
