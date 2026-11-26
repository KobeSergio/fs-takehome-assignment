"""Test harness: a dedicated pharma_test database, migrated with Alembic once per session.

Each test starts from empty tables and builds only the rows it needs, so assertions use known answers.
"""
import argparse
import os
from pathlib import Path

import pytest
import pytest_asyncio
from alembic import command
from alembic.config import Config
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from app.config import settings
from app.db import get_conn, get_conn_opener
from app.main import app

BACKEND = Path(__file__).resolve().parent.parent
TEST_URL = os.environ.get(
    "TEST_DATABASE_URL",
    make_url(settings.database_url).set(database="pharma_test").render_as_string(hide_password=False),
)
ALL_TABLES = (
    "order_items, orders, product_variants, products, manufacturers, therapeutic_categories, regions"
)


def _alembic(action: str, revision: str) -> None:
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    cfg.cmd_opts = argparse.Namespace(x=[f"url={TEST_URL}"])  # picked up by alembic/env.py
    getattr(command, action)(cfg, revision)


@pytest.fixture(scope="session", autouse=True)
def migrated_schema():
    # Full downgrade/upgrade cycle on every run also exercises the migrations themselves.
    _alembic("downgrade", "base")
    _alembic("upgrade", "head")


@pytest_asyncio.fixture(scope="session")
async def engine(migrated_schema):
    eng = create_async_engine(TEST_URL, connect_args={"prepare_threshold": None})
    yield eng
    await eng.dispose()


@pytest_asyncio.fixture(autouse=True)
async def clean_db(engine):
    async def wipe():
        async with engine.begin() as conn:
            await conn.execute(text(f"TRUNCATE {ALL_TABLES} RESTART IDENTITY CASCADE"))

    await wipe()
    yield
    await wipe()


@pytest_asyncio.fixture
async def client(engine):
    async def override_conn():
        async with engine.connect() as conn:
            yield conn

    app.dependency_overrides[get_conn] = override_conn
    app.dependency_overrides[get_conn_opener] = lambda: engine.connect
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()


class Factory:
    """Tiny helpers that insert rows and return their ids."""

    def __init__(self, engine):
        self.engine = engine
        self._n = 0

    async def _one(self, sql: str, **params) -> int:
        async with self.engine.begin() as conn:
            return (await conn.execute(text(sql), params)).scalar_one()

    def _uid(self) -> int:
        self._n += 1
        return self._n

    async def category(self, name: str, slug: str) -> int:
        return await self._one(
            "INSERT INTO therapeutic_categories (name, slug) VALUES (:n, :s) RETURNING id", n=name, s=slug
        )

    async def manufacturer(self, name: str = "Acme") -> int:
        region = await self._one("INSERT INTO regions (name) VALUES (:n) RETURNING id", n=f"R{self._uid()}")
        return await self._one(
            "INSERT INTO manufacturers (name, region_id) VALUES (:n, :r) RETURNING id",
            n=f"{name}{self._uid()}", r=region,
        )

    async def product(self, name: str, category_id: int, base_price: str = "10.00") -> int:
        manufacturer_id = await self.manufacturer()
        return await self._one(
            "INSERT INTO products (name, generic_name, description, base_price, category_id, manufacturer_id) "
            "VALUES (:n, 'generic', 'desc', :p, :c, :m) RETURNING id",
            n=name, p=base_price, c=category_id, m=manufacturer_id,
        )

    async def variant(self, product_id: int, modifier: str = "0.00") -> int:
        return await self._one(
            "INSERT INTO product_variants (product_id, sku, label, price_modifier) "
            "VALUES (:p, :s, 'label', :m) RETURNING id",
            p=product_id, s=f"SKU-{self._uid()}", m=modifier,
        )

    async def order(self, status: str = "completed", days_ago: float = 1) -> int:
        return await self._one(
            "INSERT INTO orders (status, created_at) VALUES (:s, now() - make_interval(secs => :secs)) RETURNING id",
            s=status, secs=days_ago * 86400,
        )

    async def item(self, order_id: int, variant_id: int, quantity: int) -> None:
        await self._one(
            "INSERT INTO order_items (order_id, variant_id, quantity, unit_price) VALUES (:o, :v, :q, 1) RETURNING id",
            o=order_id, v=variant_id, q=quantity,
        )

    async def sale(self, variant_id: int, quantity: int, status: str = "completed", days_ago: float = 1) -> None:
        """One order containing a single line item."""
        await self.item(await self.order(status, days_ago), variant_id, quantity)


@pytest.fixture
def make(engine) -> Factory:
    return Factory(engine)
