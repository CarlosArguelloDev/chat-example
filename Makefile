.PHONY: copy-env up down logs migrate revision test lint format worker shell

copy-env:
	@if [ ! -f .env ]; then cp .env.example .env; fi

up: copy-env
	docker compose up --build

down:
	docker compose down

logs:
	docker compose logs -f api worker

migrate:
	docker compose run --rm api alembic upgrade head

revision:
	docker compose run --rm api alembic revision --autogenerate -m "$(message)"

test:
	pytest

lint:
	ruff check .

format:
	ruff check --fix .

worker:
	celery -A app.workers.celery_app.celery_app worker --loglevel=INFO

shell:
	docker compose run --rm api bash
