"""Write EXPLAIN (ANALYZE, BUFFERS) plans for both endpoint queries to docs/explain/*.txt.

Uses the exact SQL files the API executes (app/queries/*.sql) and the API's own parameter helpers.
Run from backend/:  uv run python scripts/explain.py
"""
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import settings  # noqa: E402
from app.db import QUERIES_DIR  # noqa: E402
from app.routers.products import like_pattern, split_category  # noqa: E402

OUT = Path(__file__).resolve().parents[2] / "docs" / "explain"


def search_params(q=None, category=None, sort="price_asc", page=1, page_size=20) -> dict:
    cid, slug, _ = split_category(category)
    return {"pattern": like_pattern(q), "category_id": cid, "category_slug": slug,
            "sort": sort, "limit": page_size, "offset": (page - 1) * page_size}


# (file name, query file, params, description, planner settings)
CASES = [
    ("01-bestsellers-default", "bestsellers", {"days": 30, "limit": 10}, "GET /api/analytics/bestsellers", []),
    ("02-search-no-filters-asc", "search", search_params(), "GET /api/products/search", []),
    ("03-search-q-gesic", "search", search_params(q="gesic"), "GET /api/products/search?q=gesic", []),
    ("04-search-category-slug", "search", search_params(category="analgesics"),
     "GET /api/products/search?category=analgesics", []),
    ("05-search-price-desc-page3", "search", search_params(sort="price_desc", page=3),
     "GET /api/products/search?sort=price_desc&page=3", []),
    ("06-search-q-and-category", "search", search_params(q="gesic", category="analgesics"),
     "GET /api/products/search?q=gesic&category=analgesics", []),
    ("07-search-q-gesic-seqscan-off", "search", search_params(q="gesic"),
     "GET /api/products/search?q=gesic  [DIAGNOSTIC: SET enable_seqscan = off]", ["SET enable_seqscan = off"]),
]


def to_psycopg(sql: str) -> str:
    # :name -> %(name)s (the lookbehind skips :: casts).
    return re.sub(r"(?<!:):([a-z_]+)", r"%(\1)s", sql)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    url = settings.database_url.replace("+psycopg", "")
    with psycopg.connect(url, autocommit=True, prepare_threshold=None) as conn:
        for name, query, params, title, settings_sql in CASES:
            for stmt in settings_sql:
                conn.execute(stmt)
            sql = to_psycopg((QUERIES_DIR / f"{query}.sql").read_text())
            lines = [r[0] for r in conn.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT) " + sql, params)]
            conn.execute("RESET enable_seqscan")
            execution = next(line for line in lines if line.startswith("Execution Time"))
            header = [
                f"# {title}",
                f"# query file : app/queries/{query}.sql",
                f"# params     : {params}",
                f"# {execution}",
                f"# generated  : {datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC}",
                "",
            ]
            (OUT / f"{name}.txt").write_text("\n".join(header + lines) + "\n")
            print(f"{name:<34} {execution}")


if __name__ == "__main__":
    main()
