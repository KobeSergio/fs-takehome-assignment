.PHONY: changes db-up migrate seed seed-reset api test explain zip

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
