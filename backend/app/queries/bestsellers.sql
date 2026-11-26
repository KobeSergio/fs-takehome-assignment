-- Bestsellers: top-N products per category by units sold in a rolling window (completed orders only).
-- Params: :days (int), :limit (int). Spec: docs/spec/02-api.md
WITH units AS (
    -- Units per product, summed across all of its variants.
    -- The window filter hits the partial index orders(created_at) WHERE status = 'completed'.
    -- At 30 days (about a quarter of all items) order_items is hash-joined from a seq scan; for narrow windows on larger
    -- tables order_items(order_id, variant_id) INCLUDE (quantity) can serve the join index-only.
    SELECT p.id            AS product_id,
           p.name          AS product_name,
           p.category_id,
           SUM(oi.quantity) AS units_sold
    FROM orders o
    JOIN order_items oi     ON oi.order_id = o.id
    JOIN product_variants v ON v.id = oi.variant_id
    JOIN products p         ON p.id = v.product_id
    WHERE o.status = 'completed'
      AND o.created_at >= now() - make_interval(days => :days)
    GROUP BY p.id, p.name, p.category_id
),
ranked AS (
    -- ROW_NUMBER (not RANK) so ties cannot return more than :limit rows; name/id make the order deterministic.
    SELECT units.*,
           ROW_NUMBER() OVER (
               PARTITION BY category_id
               ORDER BY units_sold DESC, product_name ASC, product_id ASC
           ) AS rank
    FROM units
)
-- Start from categories so those without sales still appear (with NULL product columns).
SELECT c.id   AS category_id,
       c.name AS category_name,
       c.slug AS category_slug,
       r.rank,
       r.product_id,
       r.product_name,
       r.units_sold
FROM therapeutic_categories c
LEFT JOIN ranked r ON r.category_id = c.id AND r.rank <= :limit
ORDER BY c.name, r.rank
