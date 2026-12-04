# Docker / Developer Workflow (Stage A)

> Part of the [spec index](README.md). The `scaled` profile contents are defined in [07-scaling.md](07-scaling.md).

- `docker compose up` → `db` (pgvector pg16) → `migrate` one-shot (`python -m scripts.bootstrap`: `alembic upgrade head`, then seed only if the database is empty; embed if stage C) *(CR-021)* → `api` (:8000, healthcheck on `/health`) → `frontend` (nginx serving the Vite build, host :5173; built with `VITE_API_URL=http://localhost:8000`) *(CR-021)*.
- Backend image: `python:3.12-slim`, dependencies from `uv sync --frozen --no-dev`, non-root user *(CR-021)*.
- Profiles: default = baseline (1 uvicorn worker, no cache); `scaled` = `pgbouncer` + `api-scaled` (gunicorn + `WEB_CONCURRENCY` uvicorn workers, default 4, host :8001, bestsellers TTL cache enabled) *(CR-021)*. Details in [07-scaling.md](07-scaling.md).
- Makefile: `up`, `down`, `logs`, `reset-db`, `up-scaled`, `down-scaled`, `seed`, `seed-reset`, `test`, `explain`, `loadtest-smoke`, `loadtest-load`, `loadtest-stress` (`TARGET=baseline|scaled`), `zip` *(CR-021)*. `reset-db` runs `docker compose down -v`, which removes only this project's named volume.
- Host ports are configurable through `DB_PORT` (5432), `API_PORT` (8000), `FRONTEND_PORT` (5173) and `API_SCALED_PORT` (8001); the frontend's API URL and the API's CORS origin follow them. The database port is published on `127.0.0.1` only *(CR-031)*.
- `make zip` = `git archive` of tracked files only.
- Local non-Docker run documented via `uv run`.

## Change history

| CR | Date | Ticket | Change | Business reason | PR |
|---|---|---|---|---|---|
| CR-031 | 2026-11-27 | — | Configurable host ports (`DB_PORT`, `API_PORT`, `FRONTEND_PORT`, `API_SCALED_PORT`); database published on loopback only | `docker compose up` failed on machines that already run something on 5432/8000/5173; the database should not be reachable from the network | — |
| CR-021 | 2026-11-26 | — | Concrete Compose services (`migrate` bootstrap script, healthchecks, frontend on nginx), backend Dockerfile, Makefile `up`/`down`/`logs`/`reset-db`/`up-scaled` | Single-command run from a clean clone; idempotent re-runs | — |
| CR-013 | 2026-11-26 | — | Baseline/scaled Compose profiles; `make zip` via `git archive` | Before/after load tests; zip can't include ignored files | — |
| CR-000 | 2026-11-26 | — | Baseline from assignment PDF | — | — |
