# Pharmaceutical Catalog Backend — Specification (Index)

Status: **Draft for review**
Source: Backend Take Home Assignment (PDF) + design decisions agreed during planning.
Items marked **[Δ]** go beyond the base assignment.

---

## Files

| File | Covers | Milestone(s) |
|---|---|---|
| [01-data-model.md](01-data-model.md) | Conventions, ERD, tables, indexes, migrations | 2, 6 |
| [02-api.md](02-api.md) | Bestsellers + search contracts | 4, 5 |
| [03-seed.md](03-seed.md) | Seed script rules and data realism | 3 |
| [04-testing.md](04-testing.md) | pytest strategy, EXPLAIN dumps | 4–6 |
| [05-docker.md](05-docker.md) | Stage A — Compose, Makefile, zip | 8 |
| [06-frontend.md](06-frontend.md) | Stage B — React/TS UI | 9 |
| [07-scaling.md](07-scaling.md) | Stage D — scaling pieces, k6 suite | 10 |
| [08-chatbot.md](08-chatbot.md) | Stage C — RAG chatbot | 11 |

Each fact lives in exactly one file; other files link to it rather than repeating it. How to change the spec: see **Change process** below.

# Scope and priority

Work proceeds strictly in this order; each stage is finished (tests green, committed) before the next starts.

| # | Item | Status in brief |
|---|------|-----------------|
| 1 | **Core**: schema (Alembic), seed, 2 endpoints, tests, EXPLAIN dumps, Postman, README | Required |
| 2 | **A** Docker Compose single-command run | Bonus |
| 3 | **B** React/TS frontend (browse, search, filter, sort, active-filter chips) | Bonus |
| 4 | **D** Scaling to 16,384 concurrent users: built pieces + k6 suite + README write-up | Bonus |
| 5 | **C** RAG chatbot (LangChain + pgvector + Claude) | Bonus |

# Tech stack

| Concern | Choice |
|---|---|
| Language / runtime | Python 3.12 (in container), managed with `uv` |
| Web framework | FastAPI, Pydantic v2 |
| DB | PostgreSQL 16 (`pgvector/pgvector:pg16` image so C needs no image change) |
| DB driver | psycopg 3 (async) via SQLAlchemy 2.0 Core `text()` — **no ORM models for queries** |
| Migrations | Alembic, hand-written (`op.create_table`, `op.execute`), no autogenerate |
| Endpoint SQL | Stored in `backend/app/queries/*.sql`; the exact same text is used by the API and by `scripts/explain.py` |
| Seed | Faker (`Faker.seed(42)`, `random.seed(42)`), bulk load via `COPY` |
| Tests | pytest + httpx `AsyncClient` |
| Load test | k6 (run via Docker image) |
| Frontend | Vite + React + TypeScript + TanStack Query, plain CSS |
| Chatbot | See [08-chatbot.md](08-chatbot.md) |

# README (required sections)
Setup & run (Docker and local), Seed Summary (actual counts + order date range), Data Design (Mermaid ERD; one paragraph per non-obvious decision with rejected alternative; each index with one-sentence justification), API reference, Postman usage, performance (EXPLAIN highlights), scaling section, bonus notes. No mention of tooling used to author the work.

# Repository hygiene
- Private GitHub repo `fs-takehome-assignment` (account KobeSergio); commit per milestone.
- `.gitignore`: `.venv/`, `node_modules/`, `.env`, `notes/`, `.remember/`, `__pycache__/`, `dist/`, `*.pyc`.
- `notes/interview-notes.md` (Alembic primer, EXPLAIN walkthroughs, index justifications, k6 talking points) — local only, never committed.

# Milestones (one commit each)
1. Repo scaffold + spec
2. Schema migrations
3. Seed script + Seed Summary numbers
4. Bestsellers endpoint + tests
5. Search endpoint + tests
6. EXPLAIN dumps + index review
7. Postman collection + README (core complete)
8. A — Docker Compose
9. B — Frontend
10. D — Scaling pieces + k6 + README section
11. C — Chatbot

# Change process

The spec always describes the system **as it is now**. Every change follows one loop, in one PR:

1. **Find the owning file** using the table above.
2. **Edit the body in place** so it reads as the new current truth; tag the changed line with *(CR-NNN)*.
3. **Record it in that file**:
   - Always: a row at the top of its **Change history** (CR id, date, ticket, change, business reason, PR).
   - If a design choice is added or reversed (the panel could ask "why not X?"): a **Decisions** entry with context, decision, rejected alternative — and `Supersedes: D-xx.y` when replacing one (the old entry stays, marked superseded).
4. **Failing test first**, then the code change, then `make test`.
5. **`make explain`** if a query or index changed, and check the plans it writes to `docs/explain/` (local, git-ignored).
6. **PR** titled `[TICKET] summary`, branch `TICKET-short-name`, using the PR template checklist.

Rules:
- CR ids are global and sequential (next id = highest in `make changes` + 1).
- A change spanning several files uses **one** CR id with a row in each touched file describing that file's part.
- `make changes` prints the cross-file timeline by collecting every Change history row — there is no hand-maintained global changelog to drift.
- **CR-000** in every file is the assignment PDF baseline; items marked **[Δ]** are deliberate departures from it, each with its own CR.

## Change history

| CR | Date | Ticket | Change | Business reason | PR |
|---|---|---|---|---|---|
| CR-017 | 2026-11-26 | — | Change tracking kept inline per spec file (Decisions + Change history) | Reason sits next to the contract it explains | — |
| CR-016 | 2026-11-26 | — | Spec split into one file per area | One milestone ↔ one file; focused review diffs | — |
| CR-000 | 2026-11-26 | — | Baseline from assignment PDF | — | — |
