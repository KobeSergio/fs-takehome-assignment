import time

import pytest

from app.config import settings
from app.routers import analytics

URL = "/api/analytics/bestsellers"


async def get(client, **params):
    r = await client.get(URL, params=params)
    assert r.status_code == 200, r.text
    return r.json()


def by_slug(body):
    return {c["category_slug"]: c["products"] for c in body["categories"]}


async def test_ranking_within_category(client, make):
    cat = await make.category("Analgesics", "analgesics")
    a, b, c = [await make.product(n, cat) for n in ("Alpha", "Beta", "Gamma")]
    va, vb, vc = [await make.variant(p) for p in (a, b, c)]
    await make.sale(va, 5)
    await make.sale(vb, 9)
    await make.sale(vc, 7)

    body = await get(client)
    assert body["window_days"] == 30 and body["limit"] == 10
    products = by_slug(body)["analgesics"]
    assert [(p["rank"], p["product_name"], p["units_sold"]) for p in products] == [
        (1, "Beta", 9),
        (2, "Gamma", 7),
        (3, "Alpha", 5),
    ]
    assert products[0]["product_id"] == b


async def test_ranks_are_per_category(client, make):
    c1 = await make.category("Analgesics", "analgesics")
    c2 = await make.category("Antibiotics", "antibiotics")
    v1 = await make.variant(await make.product("P1", c1))
    v2 = await make.variant(await make.product("P2", c2))
    await make.sale(v1, 3)
    await make.sale(v2, 8)

    cats = by_slug(await get(client))
    assert [p["product_name"] for p in cats["analgesics"]] == ["P1"]
    assert cats["analgesics"][0]["rank"] == 1
    assert cats["antibiotics"][0]["rank"] == 1


async def test_only_completed_orders_count(client, make):
    cat = await make.category("Analgesics", "analgesics")
    v = await make.variant(await make.product("Alpha", cat))
    await make.sale(v, 4, "completed")
    await make.sale(v, 100, "pending")
    await make.sale(v, 100, "cancelled")

    assert by_slug(await get(client))["analgesics"][0]["units_sold"] == 4


async def test_window_boundary(client, make):
    cat = await make.category("Analgesics", "analgesics")
    v = await make.variant(await make.product("Alpha", cat))
    await make.sale(v, 1, days_ago=29)
    await make.sale(v, 50, days_ago=31)  # outside the default 30-day window

    assert by_slug(await get(client))["analgesics"][0]["units_sold"] == 1
    # Widening the window picks the older order up.
    assert by_slug(await get(client, days=60))["analgesics"][0]["units_sold"] == 51


async def test_days_param(client, make):
    cat = await make.category("Analgesics", "analgesics")
    v = await make.variant(await make.product("Alpha", cat))
    await make.sale(v, 2, days_ago=3)
    await make.sale(v, 10, days_ago=10)

    body = await get(client, days=7)
    assert body["window_days"] == 7
    assert by_slug(body)["analgesics"][0]["units_sold"] == 2


async def test_ties_broken_by_name(client, make):
    cat = await make.category("Analgesics", "analgesics")
    for name in ["Zeta", "Alpha", "Mid"]:
        await make.sale(await make.variant(await make.product(name, cat)), 5)

    products = by_slug(await get(client))["analgesics"]
    assert [p["product_name"] for p in products] == ["Alpha", "Mid", "Zeta"]
    assert [p["rank"] for p in products] == [1, 2, 3]


async def test_category_without_sales_is_present_and_empty(client, make):
    c1 = await make.category("Analgesics", "analgesics")
    await make.category("Vitamins", "vitamins")
    await make.sale(await make.variant(await make.product("Alpha", c1)), 1)

    cats = by_slug(await get(client))
    assert cats["vitamins"] == []
    assert len(cats["analgesics"]) == 1


async def test_limit_param(client, make):
    cat = await make.category("Analgesics", "analgesics")
    for i in range(5):
        await make.sale(await make.variant(await make.product(f"P{i}", cat)), 10 - i)

    body = await get(client, limit=3)
    assert body["limit"] == 3
    assert [p["product_name"] for p in by_slug(body)["analgesics"]] == ["P0", "P1", "P2"]
    assert len(by_slug(await get(client))["analgesics"]) == 5


async def test_units_summed_across_variants_and_orders(client, make):
    cat = await make.category("Analgesics", "analgesics")
    multi = await make.product("Multi", cat)
    single = await make.product("Single", cat)
    v1, v2 = await make.variant(multi), await make.variant(multi)
    vs = await make.variant(single)
    await make.sale(v1, 4)
    await make.sale(v2, 5)
    await make.sale(vs, 8)  # beats either Multi variant alone, loses to their sum

    products = by_slug(await get(client))["analgesics"]
    assert [(p["product_name"], p["units_sold"]) for p in products] == [("Multi", 9), ("Single", 8)]


async def test_same_order_with_two_variants(client, make):
    cat = await make.category("Analgesics", "analgesics")
    p = await make.product("Multi", cat)
    v1, v2 = await make.variant(p), await make.variant(p)
    order = await make.order()
    await make.item(order, v1, 2)
    await make.item(order, v2, 3)

    assert by_slug(await get(client))["analgesics"][0]["units_sold"] == 5


async def test_param_bounds(client):
    for params in ({"days": 0}, {"days": 36_501}, {"limit": 0}, {"limit": 101}, {"days": "x"}):
        r = await client.get(URL, params=params)
        assert r.status_code == 422, params


async def test_multi_year_window(client, make):
    # CR-028: windows longer than a year are allowed (e.g. a two-year review).
    cat = await make.category("Analgesics", "analgesics")
    v = await make.variant(await make.product("Alpha", cat))
    await make.sale(v, 3, days_ago=10)
    await make.sale(v, 7, days_ago=600)  # ~20 months ago

    assert by_slug(await get(client, days=365))["analgesics"][0]["units_sold"] == 3
    body = await get(client, days=730)
    assert body["window_days"] == 730
    assert by_slug(body)["analgesics"][0]["units_sold"] == 10
    # The 100-year technical ceiling itself is accepted.
    assert by_slug(await get(client, days=36_500))["analgesics"][0]["units_sold"] == 10


# --- TTL cache (settings.bestsellers_cache_ttl) ---


@pytest.fixture
def cache_ttl(monkeypatch):
    def set_ttl(seconds: int):
        monkeypatch.setattr(settings, "bestsellers_cache_ttl", seconds)

    analytics.clear_cache()
    yield set_ttl
    analytics.clear_cache()


async def _seed_one_sale(make, units: int):
    cat = await make.category("Analgesics", "analgesics")
    v = await make.variant(await make.product("Alpha", cat))
    await make.sale(v, units)


async def test_cache_enabled_serves_cached_result_within_ttl(client, make, cache_ttl):
    cache_ttl(60)
    await _seed_one_sale(make, 5)
    first = await client.get(URL)
    assert first.headers["cache-control"] == "public, max-age=60"
    assert by_slug(first.json())["analgesics"][0]["units_sold"] == 5

    await make.sale(1, 100)  # new sale after the first response
    second = await client.get(URL)
    assert by_slug(second.json())["analgesics"][0]["units_sold"] == 5  # still the cached body
    assert second.headers["cache-control"] == "public, max-age=60"


async def test_cache_entries_are_keyed_by_days_and_limit(client, make, cache_ttl):
    cache_ttl(60)
    await _seed_one_sale(make, 5)
    await client.get(URL)
    await make.sale(1, 100)
    other = await client.get(URL, params={"limit": 3})  # different key -> fresh query
    assert by_slug(other.json())["analgesics"][0]["units_sold"] == 105


async def test_cache_expires_after_ttl(client, make, cache_ttl, monkeypatch):
    cache_ttl(60)
    await _seed_one_sale(make, 5)
    await client.get(URL)
    await make.sale(1, 100)
    now = time.monotonic()
    monkeypatch.setattr(analytics.time, "monotonic", lambda: now + 61)
    again = await client.get(URL)
    assert by_slug(again.json())["analgesics"][0]["units_sold"] == 105


async def test_cache_disabled_hits_db_every_time(client, make, cache_ttl):
    cache_ttl(0)
    await _seed_one_sale(make, 5)
    first = await client.get(URL)
    assert "cache-control" not in first.headers
    await make.sale(1, 100)
    second = await client.get(URL)
    assert by_slug(second.json())["analgesics"][0]["units_sold"] == 105


async def test_cache_size_is_bounded(client, make, cache_ttl, monkeypatch):
    # CR-028: many distinct `days` values must not grow the cache without limit.
    cache_ttl(60)
    monkeypatch.setattr(analytics, "MAX_CACHE_ENTRIES", 3)
    await _seed_one_sale(make, 5)
    for days in range(1, 11):
        assert (await client.get(URL, params={"days": days})).status_code == 200
    assert len(analytics._cache) == 3
    assert set(analytics._cache) == {(8, 10), (9, 10), (10, 10)}  # oldest entries evicted first


async def test_expired_entries_are_dropped_on_insert(client, make, cache_ttl, monkeypatch):
    cache_ttl(60)
    await _seed_one_sale(make, 5)
    await client.get(URL, params={"days": 1})
    analytics._cache[(1, 10)] = (0.0, analytics._cache[(1, 10)][1])  # force expiry
    await client.get(URL, params={"days": 2})
    assert set(analytics._cache) == {(2, 10)}
