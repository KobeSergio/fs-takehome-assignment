# Docker / Developer Workflow (Stage A)

> Part of the [spec index](README.md). The `scaled` profile contents are defined in [07-scaling.md](07-scaling.md).

- `docker compose up` → `db` (pgvector pg16) → `migrate` one-shot (alembic upgrade head; seed if empty; embed if stage C) → `api` (:8000) → `frontend` (:5173).
- Profiles: default = baseline (1 uvicorn worker, no cache); `scaled` = gunicorn + N uvicorn workers, PgBouncer, bestsellers TTL cache enabled.
- Makefile: `up`, `down`, `seed`, `seed-reset`, `test`, `explain`, `loadtest-smoke`, `loadtest-load`, `loadtest-stress`, `zip`.
- `make zip` = `git archive` of tracked files only.
- Local non-Docker run documented via `uv run`.


## Change history

| CR | Date | Ticket | Change | Business reason | PR |
|---|---|---|---|---|---|
| CR-013 | 2026-11-26 | — | Baseline/scaled Compose profiles; `make zip` via `git archive` | Before/after load tests; zip can't include ignored files | — |
| CR-000 | 2026-11-26 | — | Baseline from assignment PDF | — | — |
