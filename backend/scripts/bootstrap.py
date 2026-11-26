"""One-shot container bootstrap: apply migrations, then seed only when the catalog is empty.

Idempotent, so `docker compose up` can be re-run safely. Exits non-zero only on a real failure.
"""
import subprocess
import sys

import psycopg

from app import embed
from app.config import settings


def is_empty() -> bool:
    url = settings.database_url.replace("postgresql+psycopg://", "postgresql://")
    with psycopg.connect(url) as conn:
        return conn.execute("SELECT NOT (EXISTS (SELECT 1 FROM regions) OR EXISTS (SELECT 1 FROM orders))").fetchone()[0]


def run(*cmd: str) -> None:
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)


def main() -> int:
    run("alembic", "upgrade", "head")
    if is_empty():
        run(sys.executable, "-m", "seed")
    else:
        print("catalog already populated; skipping seed", flush=True)
    # Embeddings for the chatbot: build once; refresh later with `python -m app.embed`.
    with psycopg.connect(settings.database_url.replace("postgresql+psycopg://", "postgresql://")) as conn:
        needs_embeddings = not embed.has_embeddings(conn)
    if needs_embeddings:
        run(sys.executable, "-m", "app.embed")
    else:
        print("embeddings already built; skipping", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
