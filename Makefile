.PHONY: embed changes db-up migrate seed seed-reset seed-x10 api test explain zip up down logs reset-db up-scaled down-scaled loadtest-smoke loadtest-load loadtest-stress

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

# Scaled profile: pgbouncer + gunicorn/uvicorn workers on :8001 (baseline stays on :8000)
up-scaled:
	docker compose --profile scaled up -d --build

down-scaled:
	docker compose --profile scaled stop api-scaled pgbouncer

db-up:
	docker compose up -d db

migrate:
	cd backend && uv run alembic upgrade head

seed:
	cd backend && uv run python -m seed

seed-reset:
	cd backend && uv run python -m seed --reset

# 10x the brief's targets (~1M rows: 10k products, 200k orders, ~750k order items). Wipes the database first.
seed-x10:
	cd backend && uv run python -m seed --reset --profile x10

# Build/refresh product embeddings for the chatbot (downloads the model on first run)
embed:
	cd backend && uv run python -m app.embed

api:
	cd backend && uv run uvicorn app.main:app --reload

test:
	cd backend && uv run pytest -q

explain:
	cd backend && uv run python scripts/explain.py

# k6 runs from the grafana/k6 image. TARGET=baseline (:8000) or scaled (:8001).
# Extra env: TARGET_RPS, DURATION, WORKERS etc. are passed through (see loadtest/README in RESULTS.md).
TARGET ?= baseline
PORT_baseline = 8000
PORT_scaled = 8001
K6 = docker run --rm -i -v $(CURDIR)/loadtest:/loadtest -w /loadtest \
	-e BASE_URL=http://host.docker.internal:$(PORT_$(TARGET)) -e TARGET=$(TARGET) \
	-e TARGET_RPS -e DURATION -e MAX_VUS -e RAMP -e STRESS_MAX_VUS \
	grafana/k6 run --summary-trend-stats="avg,med,p(90),p(95),p(99),max" --summary-export=/loadtest/results/$(1)-$(TARGET).json /loadtest/$(1).js

loadtest-smoke:
	$(call K6,smoke)

loadtest-load:
	$(call K6,load)

loadtest-stress:
	$(call K6,stress)

zip:
	git archive --format=zip -o submission.zip HEAD

# Cross-file spec change timeline, newest first (collected from each spec file's Change history).
changes:
	@grep -H '^| CR-' docs/spec/*.md \
		| sed -E 's#^docs/spec/([^:]+):\| (CR-[0-9]+) \| ([^|]+) \| ([^|]+) \| ([^|]+) \|.*#\2  \3 \1: \5#' \
		| sort -r -u
