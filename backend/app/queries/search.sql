-- Product search: one row per product with its cheapest variant, filtered, sorted, paginated.
-- Params: :pattern (text|NULL, ILIKE pattern already escaped), :category_id (bigint|NULL),
--         :category_slug (text|NULL), :sort ('price_asc'|'price_desc'), :limit, :offset.
-- Always returns at least one row: `total` is repeated on every row; item columns are NULL when the page is empty.
-- Spec: docs/spec/02-api.md
WITH matched AS (
    -- Filter first so the trigram GIN index (name) and category index narrow the set before variants are touched.
    SELECT p.id, p.name, p.generic_name, p.base_price, p.requires_prescription, p.image_url,
           c.id AS category_id, c.name AS category_name, c.slug AS category_slug,
           m.id AS manufacturer_id, m.name AS manufacturer_name
    FROM products p
    JOIN therapeutic_categories c ON c.id = p.category_id
    JOIN manufacturers m          ON m.id = p.manufacturer_id
    WHERE (CAST(:pattern AS text) IS NULL OR p.name ILIKE CAST(:pattern AS text) ESCAPE '\')
      AND (CAST(:category_id AS bigint) IS NULL OR c.id = CAST(:category_id AS bigint))
      AND (CAST(:category_slug AS text) IS NULL OR c.slug = CAST(:category_slug AS text))
),
cheapest AS (
    -- Cheapest variant per product (tiebreak: lowest variant id). Products without variants drop out here.
    SELECT DISTINCT ON (v.product_id)
           v.product_id, v.id AS variant_id, v.sku, v.label,
           m.base_price + v.price_modifier AS effective_price
    FROM matched m
    JOIN product_variants v ON v.product_id = m.id
    ORDER BY v.product_id, m.base_price + v.price_modifier, v.id
),
ranked AS (
    SELECT m.*, ch.variant_id, ch.sku, ch.label, ch.effective_price,
           ROW_NUMBER() OVER (
               ORDER BY
                   CASE WHEN :sort = 'price_asc'  THEN ch.effective_price END ASC,
                   CASE WHEN :sort = 'price_desc' THEN ch.effective_price END DESC,
                   m.id ASC
           ) AS pos
    FROM matched m
    JOIN cheapest ch ON ch.product_id = m.id
)
-- LEFT JOIN from the count so the total is known even when the requested page is past the end.
SELECT t.total, r.*
FROM (SELECT count(*) AS total FROM ranked) t
LEFT JOIN ranked r ON r.pos > :offset AND r.pos <= :offset + :limit
ORDER BY r.pos
