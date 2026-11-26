-- RAG retrieval: nearest products by cosine distance, restricted to products with stock.
-- Params: :embedding (text, pgvector literal), :candidates (int, ANN pool before the stock filter), :k (int).
-- The HNSW index is used by the inner ORDER BY ... LIMIT; stock is filtered on the pool afterwards.
-- Price shown is the cheapest effective price among variants that are in stock.
-- Spec: docs/spec/08-chatbot.md
WITH nearest AS (
    SELECT product_id, embedding <=> CAST(:embedding AS vector) AS distance
    FROM product_embeddings
    ORDER BY embedding <=> CAST(:embedding AS vector)
    LIMIT :candidates
)
SELECT p.id, p.name, p.generic_name, c.name AS category, p.requires_prescription, p.description,
       s.in_stock_units, s.cheapest_price, n.distance
FROM nearest n
JOIN products p ON p.id = n.product_id
JOIN therapeutic_categories c ON c.id = p.category_id
JOIN LATERAL (
    SELECT SUM(v.stock_quantity)::int AS in_stock_units,
           MIN(p.base_price + v.price_modifier) FILTER (WHERE v.stock_quantity > 0) AS cheapest_price
    FROM product_variants v
    WHERE v.product_id = p.id
) s ON s.in_stock_units > 0
ORDER BY n.distance, p.id
LIMIT :k
