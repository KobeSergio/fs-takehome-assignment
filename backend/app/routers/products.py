import math
import re
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncConnection

from app.db import get_conn, load_sql
from app.schemas import ProductOut, SearchResponse

router = APIRouter(prefix="/api/products", tags=["products"])

MAX_BIGINT = 2**63 - 1
# Postgres text cannot store NUL (0x00): reject it as a 422 instead of letting the driver raise (500). CR-029.
NO_NUL = r"^[^\x00]*$"


def like_pattern(q: str | None) -> str | None:
    """Turn user text into an ILIKE substring pattern, escaping \\ % _ so they match literally."""
    q = (q or "").strip()
    if not q:
        return None
    escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def split_category(category: str | None) -> tuple[int | None, str | None, bool]:
    """All digits -> category id, otherwise slug. Third value is True when nothing can match."""
    category = (category or "").strip()
    if not category:
        return None, None, False
    if re.fullmatch(r"[0-9]+", category):
        cid = int(category)
        return cid, None, cid > MAX_BIGINT  # beyond bigint: can't exist, and would overflow the driver
    return None, category, False


@router.get("/search", response_model=SearchResponse)
async def search_products(
    conn: Annotated[AsyncConnection, Depends(get_conn)],
    q: Annotated[str | None, Query(pattern=NO_NUL)] = None,
    category: Annotated[str | None, Query(pattern=NO_NUL)] = None,
    sort: Literal["price_asc", "price_desc"] = "price_asc",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> SearchResponse:
    category_id, category_slug, impossible = split_category(category)
    if impossible:
        return SearchResponse(items=[], page=page, page_size=page_size, total=0, total_pages=0)

    result = await conn.execute(
        load_sql("search"),
        {
            "pattern": like_pattern(q),
            "category_id": category_id,
            "category_slug": category_slug,
            "sort": sort,
            "limit": page_size,
            "offset": (page - 1) * page_size,
        },
    )
    rows = result.mappings().all()
    total = rows[0]["total"]  # the query always returns >= 1 row
    items = [
        ProductOut(
            id=r["id"],
            name=r["name"],
            generic_name=r["generic_name"],
            category={"id": r["category_id"], "name": r["category_name"], "slug": r["category_slug"]},
            manufacturer={"id": r["manufacturer_id"], "name": r["manufacturer_name"]},
            requires_prescription=r["requires_prescription"],
            image_url=r["image_url"],
            base_price=r["base_price"],
            cheapest_variant={
                "id": r["variant_id"],
                "sku": r["sku"],
                "label": r["label"],
                "effective_price": r["effective_price"],
            },
        )
        for r in rows
        if r["id"] is not None
    ]
    return SearchResponse(
        items=items, page=page, page_size=page_size, total=total, total_pages=math.ceil(total / page_size)
    )
