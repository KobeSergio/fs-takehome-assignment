# Pharmaceutical Catalog Backend

A FastAPI + PostgreSQL service for a pharmaceutical product catalog. It exposes two read endpoints:

- **Bestsellers**: top products per therapeutic category by units sold in a rolling window (completed orders only).
- **Product search**: case-insensitive name search with category filter, price sorting and pagination.

The database is seeded with ~97k realistic rows. Both endpoints answer in a few milliseconds on that data (see [Performance](#performance)).

## Tech stack

| Concern | Choice |
|---|---|
| Language | Python 3.12, managed with [uv](https://docs.astral.sh/uv/) |
| API | FastAPI, Pydantic v2 |
| Database | PostgreSQL 16 (`pgvector/pgvector:pg16` image), `pg_trgm` extension |
| Driver / queries | psycopg 3 via SQLAlchemy 2.0 async, plain SQL files executed with `text()` (no ORM) |
| Migrations | Alembic, hand-written SQL |
| Seed | Faker (fixed seed 42), bulk-loaded with `COPY` |
| Tests | pytest, pytest-asyncio, httpx |

## Quick start

Prerequisites: Docker, [uv](https://docs.astral.sh/uv/).

```bash
docker compose up -d db          # PostgreSQL on localhost:5432 (databases: pharma, pharma_test)
cd backend
uv sync                          # install dependencies
uv run alembic upgrade head      # create schema
uv run python -m seed            # load ~97k rows (add --reset to wipe and reseed)
uv run uvicorn app.main:app --reload   # API on http://localhost:8000 (docs at /docs)
```

Other commands (from `backend/`):

```bash
uv run pytest                       # tests (use the separate pharma_test database)
uv run python scripts/explain.py    # regenerate docs/explain/*.txt
```

The same steps are available from the repo root as `make db-up`, `make migrate`, `make seed`, `make seed-reset`,
`make api`, `make test`, `make explain`. `make zip` builds `submission.zip` from the committed files.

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
| order_items | 73,151 |
| **Total** | **96,582** |

- Order dates: `min(created_at)` = `2026-08-29T00:06:53+00:00`, `max(created_at)` = `2026-11-26T10:19:41+00:00` (90 days, relative to the day the seed was run).
- Order status mix: completed 14,008 (70%), pending 3,982 (20%), cancelled 2,010 (10%).
- Reproducible: `Faker.seed(42)` / `random.seed(42)`; only the timestamps depend on the run date.
- Variant popularity follows a Zipf-like skew so bestsellers stand out; `order_items.unit_price` is the effective price at order time with a +-10% drift, to make the price snapshot observable.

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
        {"rank": 1, "product_id": 637, "product_name": "Duogesic Max", "units_sold": 393},
        {"rank": 2, "product_id": 133, "product_name": "Proalgin FR", "units_sold": 198}
      ]
    }
  ]
}
```

### `GET /api/products/search`

| Param | Type | Default | Notes |
|---|---|---|---|
| `q` | string | - | Case-insensitive substring of the product name. Trimmed; `%`, `_` and `\` match literally. Empty = no filter |
| `category` | string | - | All digits = category id, otherwise category slug. Unknown category returns an empty page (200) |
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
      "id": 757,
      "name": "Ultragesic Kids",
      "generic_name": "Celecoxib",
      "category": {"id": 1, "name": "Analgesics", "slug": "analgesics"},
      "manufacturer": {"id": 19, "name": "Rogers Life Sciences"},
      "requires_prescription": true,
      "image_url": "https://picsum.photos/seed/pharma-757/400/400",
      "base_price": "6.02",
      "cheapest_variant": {"id": 1815, "sku": "ULTR-0757-1", "label": "200mg capsule, 30s", "effective_price": "6.02"}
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
to items, variants and products, served by a partial index on completed orders and a covering index on order items.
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
| `products (category_id)` | Serves the search category filter and the bestsellers product-to-category join. |
| `products (manufacturer_id)` | Foreign-key check when a manufacturer is deleted or updated. |
| `product_variants (product_id) INCLUDE (price_modifier, id)` | Cheapest-variant lookup per product reads price and tiebreak id from the index alone. |
| `orders (created_at) WHERE status = 'completed'` (partial) | Bestsellers touch only completed orders in a date window; the partial index is small and range-scannable. |
| `order_items UNIQUE (order_id, variant_id) INCLUDE (quantity)` | Order-to-items join with quantity as an index-only scan; also enforces one line per variant per order. |
| `order_items (variant_id)` | Foreign-key check when a variant is deleted (otherwise a full scan of `order_items`). |
| `manufacturers (region_id)` | Foreign-key check when a region is deleted. |

Primary keys and unique constraints (`name`, `slug`, `sku`, `(manufacturer_id, name)`) add their own indexes.

## Performance

Plans are in [docs/explain/](docs/explain/) (see its README for the analysis). Execution times on the seeded data (96.6k rows):

| Query | Execution time |
|---|---|
| Bestsellers, 30 days, top 10 | ~17 ms |
| Search, no filters, `price_asc` | ~4 ms |
| Search `q=gesic` | ~0.5 ms |
| Search `category=analgesics` | ~0.6 ms |
| Search `price_desc`, page 3 | ~4 ms |
| Search `q` + category | ~0.3 ms |

Highlights: bestsellers uses the partial index on completed orders; search uses the category and variant indexes. At
1,000 products the planner prefers a sequential scan for `q`; with `SET enable_seqscan = off` the plan shows the
trigram GIN index being used (`docs/explain/07-*.txt`), so it is ready for a larger catalog. End-to-end HTTP responses
were between 3 and 25 ms.

## Project structure

```
backend/
  app/
    main.py            FastAPI app, CORS, lifespan (engine), /health
    db.py              async engine, per-request connection, SQL file loader
    schemas.py         Pydantic response models
    routers/           analytics.py (bestsellers), products.py (search)
    queries/           bestsellers.sql, search.sql  (the exact SQL the API and explain script run)
  alembic/versions/    0001_core_schema.py, 0002_indexes.py
  seed/                python -m seed (catalog_data.py holds curated names)
  scripts/explain.py   writes docs/explain/*.txt
  tests/               pytest suite (pharma_test DB) + seeded-DB smoke test
docs/
  spec/                specification and change history
  explain/             EXPLAIN (ANALYZE, BUFFERS) dumps and analysis
  seed-summary.txt     seed output
postman_collection.json
docker-compose.yml     PostgreSQL service
Makefile
```

## Spec and change process

The design lives in [docs/spec/](docs/spec/README.md): one file per area (data model, API, seed, testing), each with
its decisions and a change history. Every change updates the owning spec file and records a numbered change request
(CR); `make changes` prints the cross-file timeline.
