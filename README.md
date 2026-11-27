# Pharmaceutical Catalog Backend

A FastAPI + PostgreSQL service for a pharmaceutical product catalog. It exposes two read endpoints:

- **Bestsellers**: top products per therapeutic category by units sold in a rolling window (completed orders only).
- **Product search**: case-insensitive name search with category filter, price sorting and pagination.

The database is seeded with ~110k realistic rows. Both endpoints answer in a few milliseconds on that data (see [Performance](#performance)).

## Tech stack

| Concern | Choice |
|---|---|
| Language | Python 3.12, managed with [uv](https://docs.astral.sh/uv/) |
| API | FastAPI, Pydantic v2 |
| Database | PostgreSQL 16 (`pgvector/pgvector:pg16` image), `pg_trgm` extension |
| Driver / queries | psycopg 3 via SQLAlchemy 2.0 async, plain SQL files executed with `text()` (no ORM) |
| Migrations | Alembic, hand-written SQL |
| Seed | Faker (fixed seed 42), bulk-loaded with `COPY` |
| Chatbot | LangChain + `langchain-anthropic`, `fastembed` local embeddings, pgvector |
| Tests | pytest, pytest-asyncio, httpx |

## Run with Docker

Prerequisites: Docker only.

```bash
docker compose up --build        # or: make up   (detached)
```

This starts, in order: `db` (PostgreSQL 16 + pgvector), `migrate` (one-shot: `alembic upgrade head`, then seeds only if
the database is empty, so re-running is safe), `api` (http://localhost:8000, docs at `/docs`) and `frontend`
(http://localhost:5173). The first run takes a few minutes to build images and seed ~110k rows.

```bash
make logs        # follow logs
make down        # stop and remove containers (data volume is kept)
make reset-db    # also delete this project's database volume, then rebuild and reseed
make up-scaled   # add the scaled profile: PgBouncer + gunicorn workers on http://localhost:8001
```

The frontend bundle embeds the API URL at build time (`VITE_API_URL`, default `http://localhost:8000`).

## Local development (without Docker for the app)

Prerequisites: Docker, [uv](https://docs.astral.sh/uv/).

```bash
docker compose up -d db          # PostgreSQL on localhost:5432 (databases: pharma, pharma_test)
cd backend
uv sync                          # install dependencies
uv run alembic upgrade head      # create schema
uv run python -m seed            # load ~110k rows (add --reset to wipe and reseed)
uv run uvicorn app.main:app --reload   # API on http://localhost:8000 (docs at /docs)
```

Other commands (from `backend/`):

```bash
uv run pytest                       # tests (use the separate pharma_test database)
uv run python scripts/explain.py    # write EXPLAIN ANALYZE plans to docs/explain/ (git-ignored)
```

The same steps are available from the repo root as `make db-up`, `make migrate`, `make seed`, `make seed-reset`,
`make api`, `make test`, `make explain`, `make up`/`down`/`logs`/`reset-db`, and the load tests as
`make loadtest-smoke|load|stress TARGET=baseline|scaled`. `make zip` builds `submission.zip` from the committed files.

Configuration is read from environment variables or `backend/.env`: `DATABASE_URL`
(default `postgresql+psycopg://pharma:pharma@localhost:5432/pharma`), `TEST_DATABASE_URL` for the test suite
(default: same server, database `pharma_test`).

## Seed Summary

Output of `uv run python -m seed` (also saved in [docs/seed-summary.txt](docs/seed-summary.txt)):

| Table | Rows |
|---|---:|
| regions | 6 |
| therapeutic_categories | 12 |
| manufacturers | 25 |
| products | 1,000 |
| product_variants | 2,388 |
| orders | 20,000 |
| order_items | 86,541 |
| **Total** | **109,972** |

- Order dates: `min(created_at)` = `2026-08-30T00:57:13+00:00`, `max(created_at)` = `2026-11-27T00:44:30+00:00` (90 days, relative to the day the seed was run).
- Order status mix: completed 13,992 (70%), pending 3,916 (20%), cancelled 2,092 (10%).
- Orders carry 1-7 lines each (about 4.3 on average), which gives ~87k order items rather than the ~75k target, so the total clears 100,000 rows.
- Reproducible: `Faker.seed(42)` / `random.seed(42)`; row counts are identical on every run; only the timestamps shift with the run date.
- Variant popularity follows a Zipf-like skew so bestsellers stand out; `order_items.unit_price` is the effective price at order time with a +-10% drift, to make the price snapshot observable.

### Larger dataset (10x)

`make seed-x10` (`python -m seed --reset --profile x10`) wipes the database and loads ten times the brief's targets,
to see how the queries behave beyond the required size. Categories and regions stay at 12 and 6 (they are lookup lists).
It loads in about 11 seconds. Run `make embed` afterwards if you use the chatbot (10,000 products take about 2 minutes).

| Table | Default | x10 |
|---|---:|---:|
| manufacturers | 25 | 250 |
| products | 1,000 | 10,000 |
| product_variants | 2,388 | 24,210 |
| orders | 20,000 | 200,000 |
| order_items | 86,541 | 747,602 |
| **Total** | **109,972** | **982,080** |

Measured on the x10 data with the real endpoint SQL (`EXPLAIN ANALYZE`, median of 5 runs, laptop, Docker):

| Query | Execution time | Plan |
|---|---|---|
| Bestsellers, 30 days | ~85-120 ms | Partial index on completed orders, then a parallel hash join over `order_items` |
| Bestsellers, 1 day | ~40 ms | Partial index on completed orders; `order_items` is still scanned in parallel |
| Search, no filters | ~40 ms | Sorts all 10,000 products by cheapest price; the stored-price path below would remove this |
| Search `q=gesic` (181 matches) | ~7 ms | Sequential scan of the 10,000 names; the planner judges it cheaper than the trigram index |
| Delete a variant with no sales | 0.04 ms | Foreign-key check through `order_items (variant_id)`; 48 ms without that index |

Every endpoint stays far below one second at ten times the size. The x10 profile keeps the brief's ratio of about 3.75
lines per order, so order items land at ~750k (ten times the brief's 75k); the default profile uses ~4.35 so the
required dataset clears 100,000 rows.

## API

Base URL: `http://localhost:8000`. Interactive docs: `/docs`. Validation errors return FastAPI's standard `422`.
`GET /health` returns `{"status":"ok"}` after a database ping.

### `GET /api/analytics/bestsellers`

Top products per category by units sold, completed orders only.

| Param | Type | Default | Notes |
|---|---|---|---|
| `days` | int 1-365 | 30 | Rolling window: `orders.created_at >= now() - days` |
| `limit` | int 1-100 | 10 | Max products per category |

Units are summed per **product** across all of its variants. Ties are broken by product name, then id, so results are deterministic. Categories without sales in the window are returned with an empty `products` list.

```bash
curl 'http://localhost:8000/api/analytics/bestsellers?days=30&limit=2'
```
```json
{
  "window_days": 30,
  "limit": 2,
  "categories": [
    {
      "category_id": 1,
      "category_name": "Analgesics",
      "category_slug": "analgesics",
      "products": [
        {"rank": 1, "product_id": 637, "product_name": "Duogesic Max", "units_sold": 404},
        {"rank": 2, "product_id": 481, "product_name": "Biopain", "units_sold": 254}
      ]
    }
  ]
}
```

### `GET /api/products/search`

| Param | Type | Default | Notes |
|---|---|---|---|
| `q` | string | - | Case-insensitive substring of the product name. Trimmed; `%`, `_` and `\` match literally. Empty = no filter. A NUL byte (`%00`) returns 422 |
| `category` | string | - | All digits = category id, otherwise category slug. Unknown category returns an empty page (200). A NUL byte (`%00`) returns 422 |
| `sort` | `price_asc` \| `price_desc` | `price_asc` | By effective price of the product's cheapest variant; ties by product id |
| `page` | int >= 1 | 1 | |
| `page_size` | int 1-100 | 20 | |

Each product appears once, with its cheapest variant (`effective_price = base_price + price_modifier`). Products without variants are excluded. Money values are strings with two decimals.

```bash
curl 'http://localhost:8000/api/products/search?q=gesic&category=analgesics&sort=price_desc&page=1&page_size=1'
```
```json
{
  "items": [
    {
      "id": 589,
      "name": "Dynagesic Forte",
      "generic_name": "Naproxen Sodium",
      "category": {"id": 1, "name": "Analgesics", "slug": "analgesics"},
      "manufacturer": {"id": 21, "name": "Shaffer Pharmaceuticals"},
      "requires_prescription": false,
      "image_url": "https://picsum.photos/seed/pharma-589/400/400",
      "base_price": "56.45",
      "cheapest_variant": {"id": 1397, "sku": "DYNA-0589-1", "label": "550mg tablet, 20s", "effective_price": "56.45"}
    }
  ],
  "page": 1,
  "page_size": 1,
  "total": 14,
  "total_pages": 14
}
```

More examples:

```bash
curl 'http://localhost:8000/api/products/search?category=1&sort=price_asc'      # by category id
curl 'http://localhost:8000/api/products/search?q=%25'                          # literal "%" in names
```

## Postman

Import [postman_collection.json](postman_collection.json). It has a `baseUrl` collection variable
(`http://localhost:8000`) and requests for: health, bestsellers (default and `days=7&limit=5`), search by `q`,
by category slug, by category id, `price_desc` with pagination (`page=2&page_size=10`) and a combined query.
Each request includes simple tests (status 200, response shape, filter/sort correctness). Start the API first.

## Frontend (bonus)

React + TypeScript (Vite, TanStack Query) at http://localhost:5173 (`docker compose up`, or `cd frontend && npm install
&& npm run dev`). The Products tab has a debounced name search, a category dropdown, a price sort toggle and pagination;
the applied filters are shown as removable chips above the results. All state is in the URL, so a filtered view can be
shared or reloaded. There are also Bestsellers and Chat tabs. Tests: `npm test -- --run`.

## Chatbot (bonus)

`POST /api/chat` recommends products from the catalog using retrieval-augmented generation (RAG).

```
user question
  -> embed locally (fastembed, BAAI/bge-small-en-v1.5, 384-d; runs in a threadpool)
  -> pgvector cosine search (HNSW index) over product_embeddings, keeping only products with stock > 0
  -> top 5 with in-stock units and cheapest in-stock price
  -> Claude (LangChain: prompt | ChatAnthropic | parser) writes a short answer grounded in those products only
```

- Embeddings live in the same Postgres (`product_embeddings`, migration `0003`). They are built by `make embed`
  (`python -m app.embed`, idempotent upsert) and automatically by the `migrate` container when the table is empty.
  The ~130MB model is downloaded once and cached in the `models` Docker volume.
- Request: `{"messages": [{"role": "user"|"assistant", "content": "..."}]}` (stateless; max 20 messages, 2000 chars each,
  last message must be from the user). Response: `{"reply", "products": [{id, name, generic_name, category,
  requires_prescription, in_stock_units, cheapest_price}], "mode": "llm"|"retrieval_only"}`.
- **Enable the LLM:** `export ANTHROPIC_API_KEY=sk-ant-...` before `docker compose up` (optionally `CHAT_MODEL`,
  default `claude-sonnet-5-5`). For local development, put the same variables in `backend/.env` (see `.env.example`).
- **Retrieval-only fallback:** with no key, or if the LLM call fails (the error is logged), the endpoint still answers
  with a deterministic templated summary of the retrieved products and `"mode": "retrieval_only"`.
- **Safety rules** (in the system prompt): recommend only retrieved products, flag prescription-only items
  ("requires a prescription"), never give dosing advice, and point to a pharmacist or physician for medical decisions.
  The templated fallback applies the same Rx flag and referral.
- **Abuse limits on the paid LLM call:** 10 requests per minute per client IP (`CHAT_RATE_LIMIT_PER_MINUTE`, `0`
  disables; `429` with `Retry-After` when exceeded), only the last 10 messages and at most 8,000 characters of history
  are forwarded to the model (`CHAT_HISTORY_MAX_MESSAGES`, `CHAT_HISTORY_MAX_CHARS`), output is capped at 500 tokens
  (`CHAT_MAX_TOKENS`), and the database connection is released before the LLM call so slow replies cannot exhaust the
  pool. The rate limit is in-process (per worker, reset on restart). Production would add authentication, a shared
  (Redis) limiter and a spend cap on the API key.

```bash
curl -s localhost:8000/api/chat -H 'content-type: application/json' \
  -d '{"messages":[{"role":"user","content":"allergy medicine for kids"}]}'
```

The frontend has a Chat tab with the same flow. Design notes: [docs/spec/08-chatbot.md](docs/spec/08-chatbot.md).

## Data Design

```mermaid
erDiagram
    REGIONS ||--o{ MANUFACTURERS : "has"
    THERAPEUTIC_CATEGORIES ||--o{ PRODUCTS : "classifies"
    MANUFACTURERS ||--o{ PRODUCTS : "produces"
    PRODUCTS ||--|{ PRODUCT_VARIANTS : "sold as"
    PRODUCT_VARIANTS ||--o{ ORDER_ITEMS : "ordered in"
    ORDERS ||--|{ ORDER_ITEMS : "contains"

    REGIONS {
        bigint id PK
        text name UK
        timestamptz created_at
        timestamptz updated_at
    }
    THERAPEUTIC_CATEGORIES {
        bigint id PK
        text name UK
        text slug UK "must contain a letter"
        timestamptz created_at
        timestamptz updated_at
    }
    MANUFACTURERS {
        bigint id PK
        text name UK
        bigint region_id FK
        timestamptz created_at
        timestamptz updated_at
    }
    PRODUCTS {
        bigint id PK
        text name "UK with manufacturer_id"
        text generic_name
        text description
        text image_url "nullable"
        numeric base_price ">= 0"
        boolean requires_prescription
        bigint category_id FK
        bigint manufacturer_id FK
        timestamptz created_at
        timestamptz updated_at
    }
    PRODUCT_VARIANTS {
        bigint id PK
        bigint product_id FK
        text sku UK
        text label
        numeric price_modifier "may be negative"
        int stock_quantity ">= 0"
        timestamptz created_at
        timestamptz updated_at
    }
    ORDERS {
        bigint id PK
        text status "pending | completed | cancelled"
        timestamptz created_at
        timestamptz updated_at
    }
    ORDER_ITEMS {
        bigint id PK
        bigint order_id FK "CASCADE"
        bigint variant_id FK
        int quantity "> 0"
        numeric unit_price "snapshot at order time"
        timestamptz created_at
    }
```

"One or more" variants per product (and items per order) is guaranteed by the seed, not by the database;
Postgres cannot enforce a minimum child count without deferred triggers. Search excludes variant-less products regardless.

### Modeling decisions

**Historical pricing: snapshot on the order item.** `order_items.unit_price` stores the effective price paid at order
time; line totals are computed as `quantity * unit_price`. *Rejected:* deriving the price from the current
`base_price + price_modifier` (rewrites history whenever a price changes), a `variant_price_history` table joined by time
range (correct, but adds a temporal join to every revenue query), and also storing `line_total` (redundant; the columns can disagree).

**Stock lives on variants only.** Each SKU is a physical item with its own count (`product_variants.stock_quantity`);
product-level stock is `SUM()` on read. *Rejected:* a `products.stock` column, which cannot say which SKU is available,
and a duplicated total that drifts from the variant sum on partial updates.

**Effective price computed at query time.** Search computes the cheapest `base_price + price_modifier` per product
inside the query. *Rejected:* a stored `products.min_effective_price` maintained by triggers. It would allow
index-ordered `LIMIT` at very large scale, but risks stale prices (missed trigger, bulk loads) and adds write
amplification; at ~1k products the aggregate takes a few milliseconds. It is the documented scaling path.

**Bestsellers on the normalized schema (not a materialized view).** The query joins completed orders in the window
to items, variants and products. The partial index on completed orders selects the window; at this size `order_items`
is hash-joined from a sequential scan (the covering `(order_id, variant_id) INCLUDE (quantity)` index takes over for
narrow windows on larger tables).
*Rejected:* copying `created_at`/`status`/`product_id` onto `order_items` (a status change would have to update every
line item) and a materialized view, which is stale between refreshes and unnecessary at this size. If the order
table grew by orders of magnitude, this is how a materialized view would be added:

```sql
CREATE MATERIALIZED VIEW daily_product_sales AS
SELECT date_trunc('day', o.created_at) AS day,
       p.id AS product_id, p.category_id,
       SUM(oi.quantity) AS units
FROM orders o
JOIN order_items oi     ON oi.order_id = o.id
JOIN product_variants v ON v.id = oi.variant_id
JOIN products p         ON p.id = v.product_id
WHERE o.status = 'completed'
GROUP BY 1, 2, 3;

-- A unique index is required for CONCURRENTLY (refresh without blocking readers).
CREATE UNIQUE INDEX ON daily_product_sales (day, product_id);

-- Run on a schedule (e.g. every few minutes via pg_cron or an external job):
REFRESH MATERIALIZED VIEW CONCURRENTLY daily_product_sales;

-- The endpoint would then rank over a small pre-aggregated table:
SELECT category_id, product_id, SUM(units) AS units_sold
FROM daily_product_sales
WHERE day >= date_trunc('day', now() - make_interval(days => :days))
GROUP BY category_id, product_id;
```

The trade-off is freshness (and day-granularity windows) in exchange for scanning ~days x products rows instead of every order item.

**Regions as a lookup table.** `manufacturers.region_id` references `regions`. *Rejected:* free-text region (typos create
phantom regions) and `TEXT + CHECK` (adding a region would need a migration).

**Keys, money and status types.** `BIGINT` identity primary keys rather than UUIDs (smaller indexes and joins on the
largest table; ids are internal). `NUMERIC(12,2)` for money rather than floats (inexact) or integer cents (harder to read
in SQL and plans). Order status is `TEXT` with a `CHECK` constraint rather than a Postgres `ENUM`, so changing the allowed
set is a one-line constraint swap (enum values cannot be removed).

**Effective price >= 0 is an application invariant.** A `CHECK` cannot span two tables, so the invariant
`base_price + price_modifier >= 0` is enforced by the seed (and any future write path). *Rejected:* a trigger, as
over-engineering for a read-mostly catalog. `price_modifier` itself may be negative (a smaller pack can be cheaper).

**Category given as slug or id.** The `category` parameter accepts either, and the two cannot collide: a slug must
contain a letter (`CHECK`), so an all-digit value is always an id. Unknown categories return an empty page rather than 404,
since a filter that matches nothing is a valid result.

**Search matches product name only.** As the brief specifies; variant labels such as "500mg" are not searched.

### Indexes

| Index | Justification |
|---|---|
| `products USING GIN (name gin_trgm_ops)` | Makes case-insensitive substring search (`ILIKE '%q%'`) indexable; a B-tree cannot serve a leading wildcard. |
| `products (category_id)` | Serves the search category filter (Bitmap Index Scan in the category-filter plans); bestsellers reads all 1,000 products with a sequential scan, so it does not use it. |
| `products (manufacturer_id)` | Foreign-key check when a manufacturer is deleted or updated. |
| `product_variants (product_id) INCLUDE (price_modifier, id)` | Cheapest-variant lookup per matched product (Index Scan, one probe per product, when `q` is given); search also returns `sku`/`label`, so it is not index-only, and with no filter or a broad one the planner sequentially scans the 2,388 variants instead. |
| `orders (created_at) WHERE status = 'completed'` (partial) | Bestsellers touch only completed orders in a date window; the partial index is small and range-scannable. |
| `order_items UNIQUE (order_id, variant_id) INCLUDE (quantity)` | Enforces one line per variant per order; the `INCLUDE (quantity)` makes the order-to-items join index-only for narrow windows, but at 30 days (~24% of items) the plan prefers a sequential scan + hash join, so it is not used by the current plan. |
| `order_items (variant_id)` | Foreign-key check when a variant is deleted (otherwise a full scan of `order_items`). |
| `manufacturers (region_id)` | Foreign-key check when a region is deleted. |

Primary keys and unique constraints (`name`, `slug`, `sku`, `(manufacturer_id, name)`) add their own indexes.

## Tests

Backend: 53 pytest cases (52 pass, 1 opt-in skip). Each test builds its own fixture rows in the separate `pharma_test`
database, so expected results are exact and the demo data is never touched. Run with `make test`. Frontend: 9 vitest
cases, run with `cd frontend && npm test -- --run`.

| File | Cases | What is verified | Negative / edge cases |
|---|---|---|---|
| `backend/tests/test_bestsellers.py` | 15 | Ranking per category, ranks restart per category, units summed across variants and orders, a single order with two variants, `days` and `limit` params, tie-break by name, TTL cache (hit within TTL, keyed by params, expiry, disabled) | Pending and cancelled orders excluded; order just outside the window excluded; category with no sales returned with an empty list; `days=0/366`, `limit=0/101`, `days=x` return 422 |
| `backend/tests/test_search.py` | 16 | Case-insensitive substring match, category by id or slug, effective-price sort both directions, cheapest variant used (including a negative modifier), price and variant tie-breaks, pagination, default page size, response shape | `%`, `_` and `\` matched literally (no wildcard injection); unknown category returns an empty page; products without variants excluded; `sort=newest`, `page=0`, `page_size=0/101`, `page=x` return 422; a NUL byte in `q` or `category` returns 422, not 500 |
| `backend/tests/test_chat.py` | 19 | Retrieval ordered by similarity, top-k limit, Rx flag in products and reply, LLM mode used when a key is set, history trimmed before the LLM call; real 384-d embedder (skipped unless `RUN_EMBED_TESTS=1`) | Out-of-stock variants never retrieved; no matches still answers; LLM error falls back to retrieval-only; 7 malformed bodies (empty, no messages, last message not from user, blank, bad role, too long, too many) return 422; rate limit returns 429 with `Retry-After` |
| `backend/tests/test_smoke_seeded.py` | 3 | Bestsellers and search on the real seeded data respond in well under one second | |
| `frontend/src/api.test.ts` | 3 | Search query string built correctly, empty `q`/category omitted | HTTP errors are thrown, not swallowed |
| `frontend/src/urlState.test.ts` | 3 | Filter state round-trips through the URL, defaults give an empty query string | Invalid URL values fall back to defaults |
| `frontend/src/App.test.tsx` | 2 | Filter chips rendered from the URL, removing one chip, "clear all" resets the URL | |
| `frontend/src/components/ChatView.test.tsx` | 1 | Message sent; reply, product cards, Rx badge and retrieval-only notice rendered | |

CI (`.github/workflows/ci.yml`, GitHub Actions) runs the backend suite against a Postgres service (migrated and
seeded, so the smoke test runs too) plus the frontend lint, tests and build, on every push and on every pull request
into `main`.

Not covered by automated tests: database constraints rejecting bad rows directly (CHECK and UNIQUE are exercised only
through the seed and fixtures), and API behaviour when the database is unavailable.

## Performance

`make explain` runs `EXPLAIN (ANALYZE, BUFFERS)` on the exact SQL files the API executes, for several parameter
combinations, and writes one plan per file to `docs/explain/` (generated locally, not committed). Execution times on the seeded data (110k rows):

| Query | Execution time |
|---|---|
| Bestsellers, 30 days, top 10 | ~20-30 ms |
| Search, no filters, `price_asc` | ~5 ms |
| Search `q=gesic` | ~0.5 ms |
| Search `category=analgesics` | ~0.6 ms |
| Search `price_desc`, page 3 | ~4 ms |
| Search `q` + category | ~0.2 ms |

Highlights: bestsellers uses the partial index on completed orders (`order_items` is sequentially scanned: the
30-day window covers about a quarter of all items, so a hash join beats thousands of index probes); filtered searches use the category and variant indexes. At
1,000 products the planner prefers a sequential scan for `q`; with `SET enable_seqscan = off` the plan shows the
trigram GIN index being used (`Bitmap Index Scan on products_name_trgm_idx`), so it is ready for a larger catalog. End-to-end HTTP responses
were between 2 and 15 ms.

## Scaling to 16,384 concurrent users

**Concurrent users are not requests per second.** A user who clicks about once every 5 seconds produces 0.2 req/s, so
16,384 users x 0.2 req/s is about 3,300 req/s. That is the number the system has to serve, and it is what the load test
models. The target is "3,300 req/s with p95 under 300 ms and under 1% errors".

### What was built

| Piece | Where | Why |
|---|---|---|
| Multi-worker server | `api-scaled`: gunicorn with `uvicorn.workers.UvicornWorker`, `WEB_CONCURRENCY` workers (default 4) | One Python process uses one core; workers use the cores the container has |
| Per-worker pool sizing | `DB_POOL_SIZE=3`, `DB_MAX_OVERFLOW=2` per worker | 4 workers x (3 + 2) = 20 client connections at most, well below PgBouncer `MAX_CLIENT_CONN` (400) |
| PgBouncer, transaction pooling | `pgbouncer` service, `DEFAULT_POOL_SIZE=20` | Many client connections share 20 Postgres connections; Postgres connections are expensive (a process each) |
| Bestsellers TTL cache | in-process, key `(days, limit)`, `BESTSELLERS_CACHE_TTL=60`, plus `Cache-Control: public, max-age=60` | The heaviest query, identical for everyone and tolerant of a minute of staleness; browsers and CDNs can also cache it |

Rule of thumb for the pool math: `workers x (pool_size + max_overflow)` must stay under PgBouncer's `max_client_conn`,
and PgBouncer's `default_pool_size` (real Postgres connections) must stay far under Postgres `max_connections`. When
replicas are added, multiply by the replica count. Transaction pooling forbids server-side prepared statements, so the
engine is created with `prepare_threshold=None` (it also keeps the trigram index usable for `q`).

The baseline profile (`api`, port 8000) keeps one worker, a direct connection and no cache so the difference is
measurable. Profiles and parameters are in [docker-compose.yml](docker-compose.yml) and
[docs/spec/07-scaling.md](docs/spec/07-scaling.md).

### Measured results

k6 (`loadtest/`, run via the `grafana/k6` image): 80% search with random `q`/category/sort/page, 20% bestsellers.
Full commands, environment and raw detail: [loadtest/RESULTS.md](loadtest/RESULTS.md).

| Scenario | Baseline (1 worker, direct) | Scaled (4 workers + PgBouncer + cache) |
|---|---|---|
| Open model, 400 req/s target | p95 22 ms, p99 98 ms, 0% errors | p95 3 ms, p99 4 ms, 0% errors |
| Open model, 2,000 req/s target | not run (saturates first) | p95 221 ms, p99 340 ms, 0% errors (pass) |
| Open model, 3,000 req/s target | not run | p95 345 ms, 2,500 req/s achieved (p95 threshold fails) |
| Open model, 3,300 req/s target (16,384 users) | 593 req/s achieved, p95 10.5 s, 229k dropped (fail) | 2,198 req/s achieved, p95 1.9 s (fail) |
| Closed model stress | not run | ~3,700 req/s at 400 VUs with p95 168 ms; p95 crosses 300 ms around 700-800 VUs |

Honest reading: on a laptop where the load generator, the database and the API share one Docker VM (8 GB, shared with
other containers), the scaled profile is roughly 3.5-6x the baseline and holds about 2,000 req/s inside the latency
budget, but the full 3,300 req/s open-model target was **not** reached. The API container is CPU-bound at its 4-CPU
limit and Postgres uses over two cores. Reaching the target needs more API replicas and a separate generator host.

**Open vs closed model.** The load test uses an open model (`ramping-arrival-rate`): requests arrive at a fixed rate
regardless of how fast the server answers, like real users who do not wait for each other. When the server slows down,
requests pile up and latency explodes, which is what a real incident looks like. A closed model (fixed VUs, each waiting
for its previous response) self-throttles: slow responses lower the request rate and hide the problem. It is still
useful to find the maximum sustainable throughput, which is why the stress test uses ramping VUs.

### What would come next (described only, not built)

- **Read replicas.** Route reads (search, bestsellers) to streaming replicas, writes to the primary; pool through
  PgBouncer per replica. Trade-off: replication lag.
- **Shared cache (Redis).** The in-process cache is per worker and per replica, so with N workers the database sees up to
  N refreshes per TTL and caches differ slightly. A Redis cache gives one shared entry and also fits cached search
  pages. Trade-off: another service and a network hop.
- **Stored `min_effective_price` + keyset pagination.** Search currently computes the cheapest variant per matched
  product and pages with `OFFSET`, which gets slower on deep pages. Storing `min_effective_price` on `products`
  (maintained when variants change) allows an index on it and seek-style paging:

  ```sql
  -- index: (min_effective_price, id); the client passes the last row of the previous page
  SELECT id, name, min_effective_price
  FROM products
  WHERE category_id = :category_id
    AND (min_effective_price, id) > (:last_price, :last_id)   -- use < for price_desc
  ORDER BY min_effective_price, id
  LIMIT :limit;
  ```

  Trade-off: no random access to "page 37" and no cheap total count (a separate cached count is needed); the stored
  column must be kept consistent with variant price changes.
- **Bestsellers materialized view.** Pre-aggregate sales per day and product so the endpoint reads a small table; see the
  `daily_product_sales` example in [Data Design](#modeling-decisions). Trade-off: stale between refreshes.
- **Horizontal API replicas behind a load balancer.** The API is stateless, so run N containers (or pods) behind
  nginx/Envoy/a cloud load balancer, with PgBouncer sized for the total client connection count; autoscale on CPU.
- **CDN for images.** Product images are already served from a separate image host; a CDN in front gives edge caching and
  keeps image traffic off the API entirely. `Cache-Control` on bestsellers lets the same CDN absorb that endpoint too.
- **Distributed load generation.** A single k6 process on the same host as the system under test is itself a
  bottleneck at this rate. Use dedicated generator machines, the k6 Operator on Kubernetes, or Grafana Cloud k6 to
  generate 3,300+ req/s from several nodes.

## Project structure

```
backend/
  app/
    main.py            FastAPI app, CORS, lifespan (engine), /health
    db.py              async engine, per-request connection, SQL file loader
    schemas.py         Pydantic response models
    routers/           analytics.py (bestsellers), products.py (search), chat.py (RAG chatbot)
    chat.py, embed.py  chat models/prompt/fallback; local embeddings + `python -m app.embed`
    queries/           bestsellers.sql, search.sql, chat_retrieval.sql  (the exact SQL the API and explain script run)
  alembic/versions/    0001_core_schema.py, 0002_indexes.py, 0003_chat_embeddings.py
  seed/                python -m seed (catalog_data.py holds curated names)
  scripts/explain.py   writes EXPLAIN ANALYZE plans to docs/explain/ (git-ignored)
  scripts/bootstrap.py migrations + seed-if-empty (used by the `migrate` container)
  Dockerfile           API image (also used for the scaled profile)
  tests/               pytest suite (pharma_test DB) + seeded-DB smoke test
docs/
  spec/                specification and change history
  explain/             EXPLAIN (ANALYZE, BUFFERS) dumps and analysis
  seed-summary.txt     seed output
postman_collection.json
docker-compose.yml     db, migrate, api, frontend; `scaled` profile: pgbouncer, api-scaled
loadtest/              k6 scripts (smoke, load, stress), RESULTS.md
Makefile
```

## Spec and change process

The design lives in [docs/spec/](docs/spec/README.md): one file per area (data model, API, seed, testing), each with
its decisions and a change history. Every change updates the owning spec file and records a numbered change request
(CR); `make changes` prints the cross-file timeline.
