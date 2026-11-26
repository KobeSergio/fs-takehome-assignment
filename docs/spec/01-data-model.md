# Data Model

> Part of the [spec index](README.md). Stage C adds one more migration — see [08-chatbot.md](08-chatbot.md).

## Conventions
- PKs: `BIGINT GENERATED ALWAYS AS IDENTITY`.
- Money: `NUMERIC(12,2)`.
- Timestamps: `TIMESTAMPTZ`. `created_at NOT NULL DEFAULT now()`; `updated_at NOT NULL DEFAULT now()` maintained by a shared `set_updated_at()` trigger *(CR-004)* on every table except `order_items` (line items are immutable).
- FKs: `ON DELETE RESTRICT` everywhere, except `order_items.order_id → orders` which is `ON DELETE CASCADE`.

## ERD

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

Notes: `PRODUCTS ||--|{ PRODUCT_VARIANTS` and `ORDERS ||--|{ ORDER_ITEMS` are drawn as "one or more" — this is guaranteed by the seed, not by the DB (Postgres can't enforce "at least one child" without deferred triggers). Search excludes variant-less products regardless. Stage C adds `PRODUCT_EMBEDDINGS` (1:1 with `PRODUCTS`) in its own migration.

## Tables

**regions** [Δ — lookup table instead of free-text region] *(CR-001)*
| column | type | constraints |
|---|---|---|
| id | bigint identity | PK |
| name | text | NOT NULL, UNIQUE |
| created_at / updated_at | timestamptz | |

**therapeutic_categories**
| column | type | constraints |
|---|---|---|
| id | bigint identity | PK |
| name | text | NOT NULL, UNIQUE |
| slug | text | NOT NULL, UNIQUE, `CHECK (slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$' AND slug ~ '[a-z]')` — must contain a letter so it can never be confused with a numeric id *(CR-002)* |
| created_at / updated_at | timestamptz | |

**manufacturers**
| column | type | constraints |
|---|---|---|
| id | bigint identity | PK |
| name | text | NOT NULL, UNIQUE |
| region_id | bigint | NOT NULL, FK → regions |
| created_at / updated_at | timestamptz | |

**products**
| column | type | constraints |
|---|---|---|
| id | bigint identity | PK |
| name | text | NOT NULL |
| generic_name | text | NOT NULL |
| description | text | NOT NULL |
| image_url | text | NULL allowed |
| base_price | numeric(12,2) | NOT NULL, `CHECK (base_price >= 0)` (free allowed, negative not) |
| requires_prescription | boolean | NOT NULL DEFAULT false |
| category_id | bigint | NOT NULL, FK → therapeutic_categories |
| manufacturer_id | bigint | NOT NULL, FK → manufacturers |
| created_at / updated_at | timestamptz | |
| | | UNIQUE (manufacturer_id, name) |

**product_variants**
| column | type | constraints |
|---|---|---|
| id | bigint identity | PK |
| product_id | bigint | NOT NULL, FK → products |
| sku | text | NOT NULL, UNIQUE |
| label | text | NOT NULL (e.g. "500mg tablet, 10s") |
| price_modifier | numeric(12,2) | NOT NULL DEFAULT 0 (may be negative) |
| stock_quantity | integer | NOT NULL DEFAULT 0, `CHECK (stock_quantity >= 0)` |
| created_at / updated_at | timestamptz | |

Stock lives **only** on variants; product-level stock is always `SUM()` (no stored copy that can drift).
Effective price = `products.base_price + product_variants.price_modifier`. It must be `>= 0`; a CHECK cannot span two tables, so this is guaranteed by the seed and documented as an application invariant (alternative: trigger — rejected as over-engineering for this scope).

**orders**
| column | type | constraints |
|---|---|---|
| id | bigint identity | PK |
| status | text | NOT NULL, `CHECK (status IN ('pending','completed','cancelled'))` |
| created_at / updated_at | timestamptz | |

**order_items**
| column | type | constraints |
|---|---|---|
| id | bigint identity | PK |
| order_id | bigint | NOT NULL, FK → orders ON DELETE CASCADE |
| variant_id | bigint | NOT NULL, FK → product_variants |
| quantity | integer | NOT NULL, `CHECK (quantity > 0)` (no upper cap — wholesale) |
| unit_price | numeric(12,2) | NOT NULL, `CHECK (unit_price >= 0)` — price snapshot at time of order |
| created_at | timestamptz | |
| | | UNIQUE (order_id, variant_id) INCLUDE (quantity) *(CR-003)* |

## Indexes (initial set — final list is confirmed against EXPLAIN ANALYZE, unused ones are dropped)

| Index | Serves |
|---|---|
| `products USING GIN (name gin_trgm_ops)` (`pg_trgm`) | Search `q` — case-insensitive substring `ILIKE '%q%'` |
| `products (category_id)` | Search category filter (bestsellers seq-scans products at this size) *(CR-024)* |
| `products (manufacturer_id)` | FK integrity checks on manufacturer delete |
| `product_variants (product_id) INCLUDE (price_modifier, id)` *(CR-018)* | Search: cheapest variant per matched product (Index Scan; not index-only because `sku`/`label` are also returned) *(CR-024)* |
| `orders (created_at) WHERE status = 'completed'` (partial) | Bestsellers: only completed orders in the 30-day window |
| `order_items UNIQUE (order_id, variant_id) INCLUDE (quantity)` | Enforces one line per variant per order; index-only order → items join for narrow windows (the 30-day plan seq-scans `order_items`, see `docs/explain/README.md`) *(CR-024)* |
| `order_items (variant_id)` | FK integrity checks on variant delete |
| `manufacturers (region_id)` | FK integrity checks on region delete |

## Migrations
- `0001_core_schema` — extensions (`pg_trgm`), `set_updated_at()` function, all tables, constraints, triggers.
- `0002_indexes` — all indexes above (separate so index choices are reviewable on their own).

## Decisions

### D-01.1 Historical pricing: snapshot `unit_price` on order items
**Context:** Product and variant prices change over time; analytics and invoices must reflect what was actually paid.
**Decision:** `order_items.unit_price` stores the effective price at order time. Line totals are computed (`quantity * unit_price`), not stored.
**Rejected:** (a) Deriving price from current `base_price + price_modifier` — rewrites history whenever a price changes. (b) A `variant_price_history` table joined by time range — correct but adds a temporal join to every revenue query for no benefit here. (c) Storing `line_total` too — redundant with two columns that can disagree.

### D-01.2 Stock lives on variants only
**Context:** A product is sold as several SKUs; each SKU is a physical item with its own count.
**Decision:** `product_variants.stock_quantity`; product-level stock is `SUM()` on read.
**Rejected:** A `products.stock` column (alone or alongside) — product stock alone can't say *which* SKU is available; a duplicated total drifts from the variant sum on every partial update.

### D-01.3 Effective price computed at query time
**Context:** Search sorts by each product's cheapest `base_price + price_modifier`.
**Decision:** Compute `MIN()` per product in the search query.
**Rejected:** A stored `products.min_effective_price` maintained by triggers — enables index-ordered `LIMIT` at very large scale, but risks stale prices (missed trigger, bulk loads) and adds write amplification. At ~1k products the aggregate costs a few ms. Kept as the documented scaling path ([07-scaling.md](07-scaling.md)).

### D-01.4 Bestsellers on the normalized schema
**Context:** Bestsellers needs order status/date (orders), quantity (order_items), and category (products).
**Decision:** Keep it normalized; serve it with a partial index on completed orders by `created_at` and a covering `(order_id, variant_id) INCLUDE (quantity)` index (used for narrow windows; at 30 days on 75k items the planner hash-joins a sequential scan instead) *(CR-024)*.
**Rejected:** (a) Copying `created_at`/`status`/`product_id` onto `order_items` — status changes must then update every line item. (b) Materialized view — stale between refreshes and unnecessary at 75k rows; documented as the scaling path.

### D-01.5 Regions as a lookup table *(CR-001)*
**Decision:** `regions` table referenced by `manufacturers.region_id`.
**Rejected:** Free-text `region` — typos create phantom regions; TEXT+CHECK — adding a region needs a migration.

### D-01.6 Keys, money, enums
- **BIGINT identity PKs** over UUIDs — smaller indexes/joins on the largest table; IDs are internal.
- **NUMERIC(12,2)** over float (inexact) or integer cents (less readable in SQL/EXPLAIN).
- **Order status as TEXT + CHECK** over a Postgres ENUM — changing the allowed set is a one-line constraint swap; ENUM values can't be removed.

### D-01.7 Effective price ≥ 0 is an application invariant
A CHECK cannot reference another table. Enforced by the seed (and any future write path); rejected a trigger as unnecessary for a read-mostly catalog.

## Change history

| CR | Date | Ticket | Change | Business reason | PR |
|---|---|---|---|---|---|
| CR-024 | 2026-11-26 | — | Index justifications corrected to match the EXPLAIN plans (no index-only scans in the current plans) | Docs must not claim plan behavior the dumps do not show | — |
| CR-018 | 2026-11-26 | — | Variant index INCLUDE list extended with `id` | Cheapest-variant tiebreak (lowest variant id) can be read from the index alone | — |
| CR-004 | 2026-11-26 | — | `updated_at` on all mutable tables via trigger | Audit when catalog/order rows last changed | — |
| CR-003 | 2026-11-26 | — | `UNIQUE (order_id, variant_id)` on order_items | One line per SKU per order; prevents double counting | — |
| CR-002 | 2026-11-26 | — | Category `slug` column, must contain a letter | `category` param accepts id or slug without ambiguity | — |
| CR-001 | 2026-11-26 | — | `regions` lookup table | Manufacturer region as a real, consistent relationship | — |
| CR-000 | 2026-11-26 | — | Baseline from assignment PDF | — | — |
