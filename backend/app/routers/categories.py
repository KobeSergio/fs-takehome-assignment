from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncConnection

from app.db import get_conn, load_sql
from app.schemas import CategoriesResponse, CategoryRef

router = APIRouter(prefix="/api/categories", tags=["categories"])


@router.get("", response_model=CategoriesResponse)
async def list_categories(conn: Annotated[AsyncConnection, Depends(get_conn)]) -> CategoriesResponse:
    rows = (await conn.execute(load_sql("categories"))).mappings().all()
    return CategoriesResponse(items=[CategoryRef(**r) for r in rows])
