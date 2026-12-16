# TelegramFeed — Makefile
# Common development and operations commands.

.PHONY: help up down logs build test lint migrate shell ps health

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-22s\033[0m %s\n", $$1, $$2}

up: ## Start services (build if needed)
	docker compose up -d --build

down: ## Stop and remove services
	docker compose down

logs: ## Follow service logs
	docker compose logs -f

build: ## Build images
	docker compose build

migrate: ## Run database migrations
	docker compose run --rm api alembic upgrade head

ps: ## List containers
	docker compose ps

health: ## Check API health
	curl -fsS http://localhost:${API_PORT:-8000}/health && echo

shell: ## Open a shell in the API container
	docker compose exec api bash

test: ## Run backend and frontend tests
	@echo "Backend:"; cd backend && pytest
	@echo "Frontend:"; cd frontend && npm run test

lint: ## Run linters
	@echo "Backend:"; cd backend && ruff check && ruff format --check
	@echo "Frontend:"; cd frontend && npm run lint
