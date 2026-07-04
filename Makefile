# CareerBridge — Development Makefile
# ─────────────────────────────────────────────────────────

PYTHON   ?= uv run python
APP_DIR  := app
PORT     ?= 18081

.PHONY: help install sync lint typecheck test playground run clean

help: ## Show available targets
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2}'

install: ## Install all dependencies (incl. dev group)
	uv sync --all-groups

sync: ## Sync production dependencies only
	uv sync

lint: ## Run ruff linter
	uv run ruff check $(APP_DIR) --fix

typecheck: ## Run ty type-checker
	uv run ty check $(APP_DIR)

test: ## Run unit and integration tests
	uv run pytest tests/unit tests/integration -v

playground: ## Launch ADK local dev playground
	uv run adk web --port $(PORT) $(APP_DIR)

run: ## Run the agent directly (stdio)
	$(PYTHON) -m $(APP_DIR)

clean: ## Remove caches and build artifacts
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	rm -rf .ruff_cache .pytest_cache dist build *.egg-info audit.log
