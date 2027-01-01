.DEFAULT_GOAL := help

# Standalone fallback: only when the shared utility include below is absent
# (its sectioned help owns the `help` target then; on machines where it is
# present, its help section is augmented by this file's targets).
ifeq ($(wildcard $(HOME)/.yoker/Makefile),)
help: ## Show available targets
        @awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z_-]+:.*?## / {printf "  %-18s %s\n", $$1, $$2}' $(firstword $(MAKEFILE_LIST))
endif

-include ~/.yoker/Makefile

.PHONY: help env-dev env-run install-pythons install run test test-cov test-all \
        format format-check lint typecheck check build pre-publish clean clean-all \
        publish upload

env-dev: ## Install all dependencies (dev group)
	uv sync --all-groups

env-run: ## Install runtime dependencies only
	uv sync --no-dev

install-pythons: ## Install the Python versions used by tox
	uv python install 3.11 3.12 3.13

install: env-dev ## Install project (editable, in local environment)
	uv sync

run: env-run ## Run the menu bar app
	uv run ollama-stats

fake-run: env-run ## Run the menu bar app with fake data (no network access)
	uv run ollama-stats --fake

test: ## Run tests (usage: make test / optional: TEST=file|file:test_name)
	uv run pytest $(TEST)

test-cov: ## Run tests with coverage
	uv run pytest --cov=src/ollama_stats --cov-report=term-missing

test-all: ## Run tests on all Python versions (tox)
	uv run tox

format: ## Format code and fix linting issues
	uv run ruff check --fix src tests
	uv run ruff format src tests

format-check: ## Verify formatting only (never mutates code)
	uv run ruff format --check src tests

lint: ## Check code for linting issues
	uv run ruff check src tests

typecheck: ## Run type checking
	uv run mypy src

check: format-check lint typecheck test ## Run all quality checks (verify-only)

build: ## Build distribution packages
	uv build

pre-publish: check ## Pre-publication checks (run before publishing)
	@echo "Checking for relative image paths in README (break on PyPI)..."
	@grep -n '!\[.*](media/' README.md && \
		(echo "ERROR: Relative image paths found - use raw GitHub URLs for PyPI"; exit 1) || \
		echo "OK: No relative image paths"
	@echo "Pre-publication checks passed."

clean: ## Remove build artifacts
	rm -rf dist build .pytest_cache .ruff_cache .mypy_cache .tox .coverage coverage.xml

clean-all: clean ## Remove build artifacts and cache dirs (keep virtualenv)
	rm -rf .tox .coverage coverage.xml

publish: clean build pre-publish upload ## Publish to PyPI (runs pre-publish checks; requires owner's explicit go)

upload: ## Upload to PyPI (DON'T USE UNLESS NEEDED - USE: publish target)
	uvx twine upload dist/*
