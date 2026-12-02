-- GET /api/categories (CR-035): every category, name order (names are unique).
SELECT id, name, slug
FROM therapeutic_categories
ORDER BY name;
