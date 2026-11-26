from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncConnection

from app.db import get_conn, load_sql
from app.schemas import BestsellerCategory, BestsellerProduct, BestsellersResponse

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("/bestsellers", response_model=BestsellersResponse)
async def bestsellers(
    conn: Annotated[AsyncConnection, Depends(get_conn)],
    days: Annotated[int, Query(ge=1, le=365)] = 30,
    limit: Annotated[int, Query(ge=1, le=100)] = 10,
) -> BestsellersResponse:
    result = await conn.execute(load_sql("bestsellers"), {"days": days, "limit": limit})
    # Rows arrive ordered by category, so group them in one pass.
    categories: dict[int, BestsellerCategory] = {}
    for row in result.mappings():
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
