.PHONY: setup migrate dev worker check down
PORT ?= 8040

setup:
	python3 scripts/init_env.py
	docker compose up -d --wait db
	cd backend && uv sync --locked
	$(MAKE) migrate

migrate:
	cd backend && uv run alembic upgrade head

dev:
	cd backend && uv run uvicorn app.main:app --reload --port $(PORT)

worker:
	docker compose --profile tasks up -d --wait redis
	cd backend && uv run arq app.worker.WorkerSettings

check:
	cd backend && uv run ruff check . && uv run ruff format --check .
	cd backend && uv run alembic check
	cd backend && uv run pytest -q

down:
	docker compose --profile tasks down
