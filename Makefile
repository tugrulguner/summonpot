.PHONY: install test lint format typecheck check changelog-draft changelog build clean

install:
	uv sync --all-extras --locked

test:
	uv sync --all-extras --locked --reinstall-package summonpot
	uv run pytest tests/ -v

lint:
	uv run --locked ruff check src/ tests/ examples/ scripts/
	uv run --locked ruff format --check src/ tests/ examples/ scripts/

typecheck:
	uv run --locked pyright src/ tests/ examples/ scripts/

format:
	uv run ruff check --fix src/ tests/ examples/ scripts/
	uv run ruff format src/ tests/ examples/ scripts/

check: install lint typecheck test

changelog-draft:
	uv run towncrier build --draft --version $$(uv version --short)

changelog:
	uv run towncrier build --yes --version $$(uv version --short)

build:
	uv build

clean:
	rm -rf dist/ build/ *.egg-info .pytest_cache .ruff_cache
	find . -type d -name __pycache__ -exec rm -rf {} +