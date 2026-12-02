from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.config import settings
from app.db import get_conn, make_engine
from app.routers import analytics, categories, chat, products


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.engine = make_engine()
    yield
    await app.state.engine.dispose()


app = FastAPI(title="Pharma Catalog API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["GET", "POST"], allow_headers=["*"]
)
app.include_router(analytics.router)
app.include_router(products.router)
app.include_router(categories.router)
app.include_router(chat.router)


@app.get("/health", tags=["health"])
async def health(conn: Annotated[AsyncConnection, Depends(get_conn)]) -> dict[str, str]:
    await conn.execute(text("SELECT 1"))
    return {"status": "ok"}
