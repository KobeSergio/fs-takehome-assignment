# Testing & Query Plans

> Part of the [spec index](README.md).

- Separate `pharma_test` database, migrated via Alembic at session start.
- Hand-built fixtures with known answers: bestsellers ranking, cancelled/pending exclusion, 30-day boundary, ties, empty category, `limit`/`days`; search `q` case-insensitivity, wildcard escaping, category by id and slug, unknown category, asc/desc, pagination totals, cheapest-variant selection, products without variants excluded.
- One smoke test against the seeded DB: both endpoints 200 and < 1 s.
- `scripts/explain.py` writes `EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT)` for both endpoint queries (several param combos) to `docs/explain/*.txt`.


## Decisions

### D-04.1 Separate test DB with hand-built fixtures
Exact assertions need known data. **Rejected:** asserting on the random seed — brittle and proves little.

## Change history

| CR | Date | Ticket | Change | Business reason | PR |
|---|---|---|---|---|---|
| CR-012 | 2026-11-26 | — | pytest suite + `docs/explain/` plan dumps | Prove correctness and sub-second queries | — |
| CR-000 | 2026-11-26 | — | Baseline from assignment PDF | — | — |
