# API

> Part of the [spec index](README.md). Stage C's `POST /api/chat` is specified in [08-chatbot.md](08-chatbot.md).

Base URL: `http://localhost:8000`. Validation errors → FastAPI default 422. `GET /health` returns `{"status":"ok"}` after a DB ping.

## `GET /api/analytics/bestsellers`

Caching: when `BESTSELLERS_CACHE_TTL` > 0 the response is served from an in-process TTL cache keyed by `(days, limit)`, bounded to 256 entries per worker (expired entries dropped, then oldest evicted) *(CR-028)*, and sent with `Cache-Control: public, max-age=<ttl>`; disabled (no header) by default *(CR-022)*. See [07-scaling.md](07-scaling.md).

Query params [Δ] *(CR-005)*: `days` (int, default 30, min 1; no business cap, technical ceiling 36,500 = 100 years *(CR-028)*), `limit` (int, default 10, 1–100).

Semantics:
- Window: rolling, `orders.created_at >= now() - make_interval(days => :days)`.
- Only `status = 'completed'`.
- Units = `SUM(order_items.quantity)` grouped per **product** (across its variants).
- Rank within category with `ROW_NUMBER() OVER (PARTITION BY category ORDER BY units DESC, product.name ASC, product.id ASC)` → deterministic, exactly `limit` rows max.
- Categories with no sales appear with `products: []` [Δ] *(CR-007)*.

Response:
```json
{
  "window_days": 30,
  "limit": 10,
  "categories": [
    {
      "category_id": 1, "category_name": "Analgesics", "category_slug": "analgesics",
      "products": [
        {"rank": 1, "product_id": 42, "product_name": "Biogesic", "units_sold": 1234}
      ]
    }
  ]
}
```

SQL shape: CTE filtering completed orders in window → join order_items → variants → products, group by product → window function rank → `LEFT JOIN` from categories (equivalent to the `RIGHT JOIN` formulation) *(CR-020)* → aggregate to JSON per category in Python.

## `GET /api/products/search`

| Param | Type | Default | Notes |
|---|---|---|---|
| `q` | string, optional [Δ] *(CR-006)* | — | Case-insensitive substring on **product name only**. `%`, `_`, `\` escaped. Trimmed; empty = no filter. |
| `category` | string, optional | — | All digits → category id; otherwise slug. Unknown → empty result (not 404). |
| `sort` | `price_asc` \| `price_desc` | `price_asc` | Effective price of cheapest variant; tiebreak `product_id ASC`. |
| `page` | int ≥ 1 | 1 | Offset pagination. |
| `page_size` | int 1–100 | 20 | |

Semantics: one row per product; price = `MIN(base_price + price_modifier)` over its variants; the cheapest variant (lowest effective price, tiebreak variant id) is returned. Products with no variants are excluded (inner join).

Response:
```json
{
  "items": [
    {
      "id": 42, "name": "Biogesic", "generic_name": "Paracetamol",
      "category": {"id": 1, "name": "Analgesics", "slug": "analgesics"},
      "manufacturer": {"id": 3, "name": "Unilab"},
      "requires_prescription": false,
      "image_url": "https://…",
      "base_price": "5.50",
      "cheapest_variant": {"id": 101, "sku": "BIO-500-TAB-10", "label": "500mg tablet, 10s", "effective_price": "4.75"}
    }
  ],
  "page": 1, "page_size": 20, "total": 137, "total_pages": 7
}
```
Money fields serialized as strings (exact decimals).

SQL shape: filter products (trgm + category) → `DISTINCT ON (product_id)` over variants ordered by effective price to pick the cheapest variant → `ROW_NUMBER()` by price + id, page selected by position, total from a `count(*)` over the same set joined with `LEFT JOIN` so the total is still returned for a page past the end *(CR-020)*.


## Decisions

### D-02.1 `q` is optional *(CR-006)*
One endpoint serves browse (category only) and search. **Rejected:** a separate list endpoint duplicating filter/sort/pagination.

### D-02.2 Deterministic bestseller ties
`ROW_NUMBER()` with `units DESC, name ASC, id ASC`. **Rejected:** `RANK()` — ties can return more than 10 rows and order varies between runs.

### D-02.3 Offset pagination with total
Matches the brief's `page` param and is easy to exercise in Postman. **Rejected (for now):** keyset cursor — needed only at much larger scale; documented in [07-scaling.md](07-scaling.md).

### D-02.4 `q` matches product name only
Per the brief. Variant labels ("500mg") are not searched, so the numeric-looking text never collides with `category` ids.

### D-02.5 Unknown category returns an empty page, not 404
A filter that matches nothing is a valid empty result.

### D-02.6 Money serialized as strings
Preserves exact decimals; JSON floats would not.

## Change history

| CR | Date | Ticket | Change | Business reason | PR |
|---|---|---|---|---|---|
| CR-028 | 2026-11-26 | — | Bestsellers `days` no longer capped at 365; only a 100-year ceiling remains | Business wants multi-year reviews (e.g. last 2 years); the ceiling only prevents a 500 on out-of-range timestamps. Cache bounded to 256 entries since the key space grew | — |
| CR-022 | 2026-11-26 | — | Bestsellers optional TTL cache + `Cache-Control` header (off by default) | Absorb read-heavy traffic under load | — |
| CR-020 | 2026-11-26 | — | SQL shapes: categories `LEFT JOIN`; search total via count subquery + position window | Same results; total stays correct on out-of-range pages in a single statement | — |
| CR-007 | 2026-11-26 | — | Bestsellers response grouped per category; empty categories included | Client renders one section per category without regrouping | — |
| CR-006 | 2026-11-26 | — | Search `q` optional | Browse by category without a search term | — |
| CR-005 | 2026-11-26 | — | Bestsellers `days` and `limit` params (defaults 30/10) | Same endpoint for other windows/top-N | — |
| CR-000 | 2026-11-26 | — | Baseline from assignment PDF | — | — |
