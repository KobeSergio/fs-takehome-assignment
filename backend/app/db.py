"""Async engine, per-request connection dependency, and SQL file loader."""
from collections.abc import AsyncIterator
from functools import cache
from pathlib import Path

from fastapi import Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine

from app.config import settings

QUERIES_DIR = Path(__file__).parent / "queries"


def make_engine(url: str | None = None) -> AsyncEngine:
    return create_async_engine(
        url or settings.database_url,
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        pool_pre_ping=True,
        # Always send plain parameters: a cached generic plan would defeat the trigram index for `q`.
        connect_args={"prepare_threshold": None},
    )


@cache
def load_sql(name: str):
    """Read app/queries/<name>.sql once. The explain script uses the exact same text."""
    return text((QUERIES_DIR / f"{name}.sql").read_text())


async def get_conn(request: Request) -> AsyncIterator[AsyncConnection]:
    async with request.app.state.engine.connect() as conn:
        yield conn


def get_conn_opener(request: Request):
    """Return the engine's `connect` callable, so a handler can skip the DB entirely on a cache hit."""
    return request.app.state.engine.connect
