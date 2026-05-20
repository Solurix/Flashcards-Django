.PHONY: up down logs api-shell db-shell migrate makemigration fmt lint test

up:
	docker compose up --build

down:
	docker compose down

logs:
	docker compose logs -f api

api-shell:
	docker compose exec api bash

db-shell:
	docker compose exec db psql -U megalang -d megalang

migrate:
	docker compose exec api alembic upgrade head

makemigration:
	docker compose exec api alembic revision --autogenerate -m "$(m)"

fmt:
	cd api && ruff check --fix . && ruff format .

lint:
	cd api && ruff check .

test:
	cd api && pytest -q
