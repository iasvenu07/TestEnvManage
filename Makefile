PYTHON ?= python3.12
BIN := .venv/bin
PORT ?= 9000

.PHONY: setup env run demo seed test lint format benchmark

$(BIN)/python:
	$(PYTHON) -m venv .venv

env: $(BIN)/python
	$(BIN)/python -m app.cli init-env

setup: env
	$(BIN)/python -m pip install -r requirements-dev.txt
	$(BIN)/alembic upgrade head

run:
	COOKIE_SECURE=$${COOKIE_SECURE:-false} $(BIN)/uvicorn app.main:app --port $(PORT) --no-access-log

seed:
	$(BIN)/python -m scripts.generate

demo: export DATABASE_URL=sqlite:///demo.db
demo:
	@if [ ! -f demo.db ]; then $(BIN)/alembic upgrade head && $(BIN)/python -m scripts.generate; fi
	$(MAKE) run

test:
	$(BIN)/pytest --cov --cov-report=term-missing --cov-fail-under=90

lint:
	$(BIN)/ruff check .
	$(BIN)/ruff format --check .

format:
	$(BIN)/ruff check --fix .
	$(BIN)/ruff format .

benchmark:
	@set -e; bench=$$(mktemp -d); \
	export DATABASE_URL="sqlite:///$$bench/pulse.db"; \
	echo "Benchmark database: $$bench/pulse.db"; \
	$(BIN)/alembic upgrade head; \
	$(BIN)/python -m scripts.generate --runs 10000 --tests 500; \
	$(BIN)/python -m scripts.benchmark
