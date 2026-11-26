.PHONY: changes db-up migrate seed seed-reset api test explain zip up down logs reset-db

# Full stack in containers: db -> migrate (schema + seed if empty) -> api :8000 -> frontend :5173
up:
	docker compose up -d --build

down:
	docker compose --profile scaled down

logs:
	docker compose --profile scaled logs -f --tail=100

# Removes this project's containers AND its named volume (pgdata), then rebuilds from scratch.
reset-db:
	docker compose --profile scaled down -v
	docker compose up -d --build

db-up:
	docker compose up -d db

migrate:
	cd backend && uv run alembic upgrade head

seed:
	cd backend && uv run python -m seed

seed-reset:
	cd backend && uv run python -m seed --reset

api:
	cd backend && uv run uvicorn app.main:app --reload

test:
	cd backend && uv run pytest -q

explain:
	cd backend && uv run python scripts/explain.py

zip:
	git archive --format=zip -o submission.zip HEAD

# Cross-file spec change timeline, newest first (collected from each spec file's Change history).
changes:
	@grep -H '^| CR-' docs/spec/*.md \
		| sed -E 's#^docs/spec/([^:]+):\| (CR-[0-9]+) \| ([^|]+) \| ([^|]+) \| ([^|]+) \|.*#\2  \3 \1: \5#' \
		| sort -r -u
