"""Smoke test against the real (seeded) pharma database; skipped when it has no data."""
import time

import psycopg
import pytest
from httpx import ASGITransport, AsyncClient

from app.config import settings
from app.main import app, lifespan


def _seeded() -> bool:
    try:
        with psycopg.connect(settings.database_url.replace("+psycopg", "")) as conn:
            return conn.execute("SELECT count(*) FROM order_items").fetchone()[0] > 10_000
    except psycopg.Error:
        return False


pytestmark = pytest.mark.skipif(not _seeded(), reason="main database is not seeded")


@pytest.mark.parametrize(
    "url",
    [
        "/api/analytics/bestsellers",
        "/api/products/search",
        "/api/products/search?q=gesic&category=analgesics&sort=price_desc&page=2&page_size=10",
    ],
)
async def test_endpoint_fast_on_seeded_data(url):
    async with lifespan(app):  # ASGITransport does not run lifespan, so open the real engine ourselves
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            await c.get("/health")  # warm the connection pool
            start = time.perf_counter()
            r = await c.get(url)
            elapsed = time.perf_counter() - start
    assert r.status_code == 200
    assert elapsed < 1.0, f"{url} took {elapsed:.3f}s"
