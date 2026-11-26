"""Local embeddings (fastembed, BAAI/bge-small-en-v1.5, 384-d) and the product indexer.

`python -m app.embed` builds or refreshes embeddings for every product (idempotent upsert).
The model is loaded lazily, once per process; the first call downloads ~130MB to the fastembed cache
(FASTEMBED_CACHE_PATH, a docker volume in compose).
"""
import os
import sys
import time
from functools import cache
from pathlib import Path

import psycopg
from anyio import to_thread

from app.config import settings

MODEL_NAME = "BAAI/bge-small-en-v1.5"
# bge models are trained to embed short queries with this prefix; documents get none.
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "
BATCH = 64


@cache
def _model():
    from fastembed import TextEmbedding

    # fastembed defaults to a temp dir, which would re-download the model on every reboot.
    cache_dir = os.environ.get("FASTEMBED_CACHE_PATH") or str(Path.home() / ".cache" / "fastembed")
    return TextEmbedding(model_name=MODEL_NAME, cache_dir=cache_dir)


def embed_documents(texts: list[str]) -> list[list[float]]:
    return [v.tolist() for v in _model().embed(texts)]


def embed_query_sync(text: str) -> list[float]:
    return next(iter(_model().embed([QUERY_PREFIX + text]))).tolist()


async def embed_query(text: str) -> list[float]:
    """Embedding is CPU-bound: run it in a worker thread so the event loop stays free."""
    return await to_thread.run_sync(embed_query_sync, text)


def to_vector_literal(vec: list[float]) -> str:
    return "[" + ",".join(f"{x:.7f}" for x in vec) + "]"


def product_content(name, generic_name, category, description, rx: bool) -> str:
    return (
        f"{name}. Generic name: {generic_name}. Category: {category}. {description} "
        f"{'Prescription only.' if rx else 'Available over the counter.'}"
    )


SELECT_PRODUCTS = """
SELECT p.id, p.name, p.generic_name, c.name, p.description, p.requires_prescription
FROM products p JOIN therapeutic_categories c ON c.id = p.category_id
ORDER BY p.id
"""
UPSERT = """
INSERT INTO product_embeddings (product_id, content, embedding, updated_at)
VALUES (%s, %s, %s::vector, now())
ON CONFLICT (product_id) DO UPDATE
SET content = EXCLUDED.content, embedding = EXCLUDED.embedding, updated_at = now()
"""


def _sync_url() -> str:
    return settings.database_url.replace("postgresql+psycopg://", "postgresql://")


def has_embeddings(conn: psycopg.Connection) -> bool:
    return conn.execute("SELECT EXISTS (SELECT 1 FROM product_embeddings)").fetchone()[0]


def embed_all(conn: psycopg.Connection) -> int:
    rows = conn.execute(SELECT_PRODUCTS).fetchall()
    for i in range(0, len(rows), BATCH):
        chunk = rows[i : i + BATCH]
        contents = [product_content(r[1], r[2], r[3], r[4], r[5]) for r in chunk]
        vectors = embed_documents(contents)
        with conn.cursor() as cur:
            cur.executemany(
                UPSERT, [(r[0], c, to_vector_literal(v)) for r, c, v in zip(chunk, contents, vectors)]
            )
        conn.commit()
    return len(rows)


def main() -> int:
    start = time.perf_counter()
    with psycopg.connect(_sync_url()) as conn:
        n = embed_all(conn)
    print(f"embedded {n} products in {time.perf_counter() - start:.1f}s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
