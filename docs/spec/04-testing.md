# Testing & Query Plans

> Part of the [spec index](README.md).

- Separate `pharma_test` database, migrated via Alembic at session start.
- Hand-built fixtures with known answers: bestsellers ranking, cancelled/pending exclusion, 30-day boundary, ties, empty category, `limit`/`days`; search `q` case-insensitivity, wildcard escaping, category by id and slug, unknown category, asc/desc, pagination totals, cheapest-variant selection, products without variants excluded.
- One smoke test against the seeded DB: both endpoints 200 and < 1 s.
- GitHub Actions (`.github/workflows/ci.yml`) runs the backend suite (Postgres service, migrated and seeded) and the frontend lint, tests and build on every push and on every PR into `main`; both jobs are required checks before merging *(CR-027)*.
- `scripts/explain.py` writes `EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT)` for both endpoint queries (several param combos) to `docs/explain/*.txt`. The dumps are generated locally and git-ignored, not committed *(CR-032)*.


## Decisions

### D-04.1 Separate test DB with hand-built fixtures
Exact assertions need known data. **Rejected:** asserting on the random seed — brittle and proves little.

### D-04.2 CI on GitHub Actions, gating merges to main *(CR-027)*
Every push and every PR into `main` runs the same commands as `make test` and `npm test`, against a fresh `pgvector/pgvector:pg16` service; the main DB is seeded so the smoke test runs too. **Rejected:** local-only test runs — nothing stops a red change from reaching `main`.

## Change history

| CR | Date | Ticket | Change | Business reason | PR |
|---|---|---|---|---|---|
| CR-034 | 2026-11-29 | — | README reviewed: test counts corrected (55), k6 load tests listed under Tests, HNSW index added to the index table, performance numbers refreshed, scaling section shortened | The README must match what the repo and the query plans show | — |
| CR-032 | 2026-11-27 | — | `docs/explain/` dumps untracked and git-ignored; regenerated on demand with `make explain` | Plans are machine- and data-dependent output, so committed copies went stale with every seed or query change | — |
| CR-027 | 2026-11-26 | — | CI workflow: backend + frontend jobs on every push and PR into `main`, required before merge | A change must not reach `main` with failing tests | — |
| CR-012 | 2026-11-26 | — | pytest suite + `docs/explain/` plan dumps | Prove correctness and sub-second queries | — |
| CR-000 | 2026-11-26 | — | Baseline from assignment PDF | — | — |
