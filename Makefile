#* Variables
SHELL := /usr/bin/env bash
UV := sh scripts/uv.sh

#* Setup
.PHONY: $(shell sed -n -e '/^$$/ { n ; /^[^ .\#][^ ]*:/ { s/:.*$$// ; p ; } ; }' $(MAKEFILE_LIST))
.DEFAULT_GOAL := help

help: ## list make commands
	@echo ${MAKEFILE_LIST}
	@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z_-]+:.*?## / {printf "\033[36m%-30s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

#* Installation & Setup
install: ## install dependencies with uv
	$(UV) sync --locked

setup: install ## install dependencies and pre-commit hooks
	$(UV) run --locked prek install

check: lint type-check test ## run all Python checks

test: ## run tests
	@set -e; test_home=$$(mktemp -d); trap 'rm -rf "$$test_home"' EXIT; \
	$(UV) run --locked env -u AWS_PROFILE -u AWS_DEFAULT_PROFILE HOME="$$test_home" \
		AWS_ACCESS_KEY_ID=testing AWS_SECRET_ACCESS_KEY=testing AWS_EC2_METADATA_DISABLED=true \
		python -m pytest

test-upload-download: ## run test upload and download
	$(UV) run --locked scripts/test-upload-download.sh

lint: ## run linting and formatting checks
	$(UV) run --locked ruff check .
	$(UV) run --locked ruff format --check .

lint-fix: ## fix linting issues and format code
	$(UV) run --locked ruff check --fix .
	$(UV) run --locked ruff format .

type-check: ## run type checking with ty
	$(UV) run --locked ty check

cli: ## show CLI help
	$(UV) run --locked mgmt --help

check-tag-version: ## check that the most recent git tag matches pyproject.toml version
	@echo "Checking tag version alignment..."
	@VERSION=$$(grep '^version' pyproject.toml | sed -E 's/^version[[:space:]]*=[[:space:]]*"([^"]+)".*/\1/'); \
	if [ -z "$$VERSION" ]; then \
		echo "❌ Error: Could not extract version from pyproject.toml"; \
		exit 1; \
	fi; \
	echo "📋 pyproject.toml version: $$VERSION"; \
	TAG=$$(git describe --tags --abbrev=0 2>/dev/null || echo ""); \
	if [ -z "$$TAG" ]; then \
		echo "ℹ️  No git tags found in repository"; \
		echo "Expected tag format: v$$VERSION"; \
		exit 0; \
	fi; \
	echo "🏷️  Most recent git tag: $$TAG"; \
	EXPECTED_TAG="v$$VERSION"; \
	if [ "$$TAG" = "$$EXPECTED_TAG" ]; then \
		echo "✅ Tag version matches pyproject.toml version"; \
		exit 0; \
	else \
		echo "❌ Error: Tag version mismatch!"; \
		echo "   Expected: $$EXPECTED_TAG"; \
		echo "   Found: $$TAG"; \
		exit 1; \
	fi

build: ## build the source distribution and wheel
	$(UV) build

clean: ## remove project build artifacts and caches
	rm -rf build dist mgmt.egg-info .pytest_cache .ruff_cache
	rm -rf mgmt/__pycache__ tests/__pycache__ .github/scripts/__pycache__

status: ## show project status
	@echo "📦 Package Manager: uv"
	@echo "🐍 Python Version: $(shell $(UV) run --locked python --version)"
	@echo "📋 Dependencies: $(shell $(UV) pip list | wc -l) packages installed"
