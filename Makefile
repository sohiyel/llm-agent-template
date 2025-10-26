SHELL := /bin/bash
VENV := .venv
PYTHON := python3
PIP := $(VENV)/bin/pip
PYTHON_BIN := $(VENV)/bin/python
BACKEND_DIR := backend
FRONTEND_DIR := frontend
COMPOSE_FILE := infra/compose/docker-compose.dev.yml

.DEFAULT_GOAL := help

$(VENV)/bin/activate:
	$(PYTHON) -m venv $(VENV)
	$(PIP) install --upgrade pip

.PHONY: help
help:
	@echo "Available targets:"
	@grep -E '^[a-zA-Z0-9_.\\-]+:.*##' Makefile \
	| sed 's/\\\:/:/g' \
	| awk 'BEGIN {FS = ":.*##"} {printf "  %-20s %s\n", $$1, $$2}'

.PHONY: setup
setup: $(VENV)/bin/activate ## Create venv, install backend/frontend deps, set up pre-commit hooks
	$(PIP) install -r $(BACKEND_DIR)/requirements-dev.txt
	$(VENV)/bin/pre-commit install
	cd $(FRONTEND_DIR) && npm install
	@echo "Setup complete! Virtual environment and dependencies installed."

.PHONY: dev
dev: ## Launch the local stack via Docker Compose
	@if [ -f .env ]; then \
		docker compose --env-file .env -f $(COMPOSE_FILE) up --build; \
	else \
		docker compose -f $(COMPOSE_FILE) up --build; \
	fi

.PHONY: lint
lint: lint\:backend lint\:frontend ## Run all linters

.PHONY: lint\:backend
lint\:backend: ## Lint backend with ruff
	$(VENV)/bin/ruff check $(BACKEND_DIR)

.PHONY: lint\:frontend
lint\:frontend: ## Lint frontend with ESLint
	cd $(FRONTEND_DIR) && npm run lint

.PHONY: test
test: test\:backend test\:frontend ## Run backend and frontend tests

.PHONY: test\:backend
test\:backend: ## Run backend tests with pytest
	$(VENV)/bin/pytest $(BACKEND_DIR) --cov=$(BACKEND_DIR) --cov-report=term-missing

.PHONY: test\:backend\:unit
test\:backend\:unit: ## Run backend unit tests only (excludes API integration tests)
	$(VENV)/bin/pytest $(BACKEND_DIR) --ignore=$(BACKEND_DIR)/tests/api_integration --cov=$(BACKEND_DIR) --cov-report=term-missing

.PHONY: test\:backend\:integration
test\:backend\:integration: ## Run backend API integration tests only (requires DB and API keys)
	@echo "Running API integration tests (requires docker-compose DB and valid OPENAI_API_KEY)..."
	$(VENV)/bin/pytest $(BACKEND_DIR)/tests/api_integration --cov=$(BACKEND_DIR) --cov-report=term-missing -v

.PHONY: test\:frontend
test\:frontend: ## Run frontend tests with Vitest
	cd $(FRONTEND_DIR) && npm run test

.PHONY: build
build: build\:backend build\:frontend ## Build backend/frontend artifacts

.PHONY: build\:backend
build\:backend: ## Build backend Docker image
	docker build -f infra/docker/backend.Dockerfile -t llm-agent-backend:latest .

.PHONY: build\:frontend
build\:frontend: ## Build frontend assets with Vite
	cd $(FRONTEND_DIR) && npm run build

.PHONY: up
up: ## Start docker-compose stack in detached mode
	@if [ -f .env ]; then \
		docker compose --env-file .env -f $(COMPOSE_FILE) up -d; \
	else \
		docker compose -f $(COMPOSE_FILE) up -d; \
	fi

.PHONY: down
down: ## Stop docker-compose stack and remove containers
	@if [ -f .env ]; then \
		docker compose --env-file .env -f $(COMPOSE_FILE) down; \
	else \
		docker compose -f $(COMPOSE_FILE) down; \
	fi

.PHONY: migrate
migrate: ## Run database migrations
	@echo "Running database migrations..."
	@export DATABASE_URL=$${DATABASE_URL:-postgresql+asyncpg://postgres:postgres@localhost:5432/agent}; \
	cd $(BACKEND_DIR) && ../$(VENV)/bin/alembic upgrade head

.PHONY: eval
eval: ## Placeholder for evaluation suite
	@echo "[eval] TODO: add evaluation suite"

.PHONY: docs
docs: ## Generate documentation from markdown files
	@echo "Documentation available in docs/ directory:"
	@ls -1 docs/*.md | sed 's/^/  - /'
	@echo ""
	@echo "To view: open docs/README.md or browse the docs/ directory"

.PHONY: clean
clean: ## Remove build artifacts and caches
	rm -rf $(VENV)
	rm -rf $(FRONTEND_DIR)/node_modules
	rm -rf $(FRONTEND_DIR)/dist
	find $(BACKEND_DIR) -type d -name '__pycache__' -prune -exec rm -rf {} +

.PHONY: release
release: ## Placeholder release automation
	@echo "[release] TODO: add release automation"

.PHONY: ci
ci: lint test\:backend\:unit test\:frontend build ## Composite CI target (unit tests only, skip integration tests requiring infrastructure)
