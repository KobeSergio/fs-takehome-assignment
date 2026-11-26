import asyncio
import time
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from app.config import settings
from app.db import get_conn_opener, load_sql
from app.schemas import BestsellerCategory, BestsellerProduct, BestsellersResponse

router = APIRouter(prefix="/api/analytics", tags=["analytics"])

# No business cap on the window (CR-028). This ceiling only keeps `now() - days` inside the range Postgres
# timestamps and make_interval() accept, so an absurd value returns 422 instead of a database error (500).
MAX_WINDOW_DAYS = 36_500  # 100 years

# In-process TTL cache keyed by (days, limit); per worker process. Disabled when the TTL is 0.
_cache: dict[tuple[int, int], tuple[float, BestsellersResponse]] = {}
_cache_lock = asyncio.Lock()  # one refill at a time, so an expired key does not stampede the DB


# Bounded so cycling through many (days, limit) pairs cannot grow worker memory without limit (CR-028).
MAX_CACHE_ENTRIES = 256


def clear_cache() -> None:
    _cache.clear()


def _store(key: tuple[int, int], body: BestsellersResponse, ttl: int) -> None:
    now = time.monotonic()
    for k in [k for k, (expires, _) in _cache.items() if expires <= now]:
        del _cache[k]
    while len(_cache) >= MAX_CACHE_ENTRIES:
        del _cache[next(iter(_cache))]  # dicts keep insertion order: drop the oldest entry
    _cache[key] = (now + ttl, body)


def _fresh(key: tuple[int, int]) -> BestsellersResponse | None:
    hit = _cache.get(key)
    return hit[1] if hit and hit[0] > time.monotonic() else None


@router.get("/bestsellers", response_model=BestsellersResponse)
async def bestsellers(
    response: Response,
    open_conn: Annotated[object, Depends(get_conn_opener)],
    days: Annotated[int, Query(ge=1, le=MAX_WINDOW_DAYS)] = 30,
    limit: Annotated[int, Query(ge=1, le=100)] = 10,
) -> BestsellersResponse:
    ttl = settings.bestsellers_cache_ttl
    if ttl <= 0:
        return await _query(open_conn, days, limit)
    response.headers["Cache-Control"] = f"public, max-age={ttl}"
    key = (days, limit)
    if (cached := _fresh(key)) is not None:
        return cached
    async with _cache_lock:
        if (cached := _fresh(key)) is not None:  # another request refilled while we waited
            return cached
        body = await _query(open_conn, days, limit)
        _store(key, body, ttl)
        return body


async def _query(open_conn, days: int, limit: int) -> BestsellersResponse:
    async with open_conn() as conn:
        result = await conn.execute(load_sql("bestsellers"), {"days": days, "limit": limit})
        rows = result.mappings().all()
    # Rows arrive ordered by category, so group them in one pass.
    categories: dict[int, BestsellerCategory] = {}
    for row in rows:
        cat = categories.setdefault(
            row["category_id"],
            BestsellerCategory(
                category_id=row["category_id"],
                category_name=row["category_name"],
                category_slug=row["category_slug"],
                products=[],
            ),
        )
        if row["product_id"] is not None:  # NULL = category without sales in the window
            cat.products.append(
                BestsellerProduct(
                    rank=row["rank"],
                    product_id=row["product_id"],
                    product_name=row["product_name"],
                    units_sold=row["units_sold"],
                )
            )
    return BestsellersResponse(window_days=days, limit=limit, categories=list(categories.values()))
