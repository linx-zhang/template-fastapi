.PHONY: setup migrate dev worker check down
PORT ?= 8040

setup:
	python3 scripts/init_env.py
	docker compose up -d --wait db
	uv sync --locked
	$(MAKE) migrate

migrate:
	uv run alembic upgrade head

dev:
	uv run uvicorn app.main:app --reload --port $(PORT)

worker:
	docker compose --profile tasks up -d --wait redis
	uv run arq app.worker.WorkerSettings

check:
	uv run ruff check .
	uv run ruff format --check .
	uv run alembic check
	uv run pytest -q

down:
	docker compose --profile tasks down
