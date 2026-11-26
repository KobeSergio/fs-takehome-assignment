"""POST /api/chat: RAG over product embeddings. Spec: docs/spec/08-chatbot.md."""
import logging
from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncConnection

from app import chat as chatlib
from app import embed
from app.chat import ChatProduct, ChatRequest, ChatResponse
from app.config import settings
from app.db import get_conn, load_sql

log = logging.getLogger("app.chat")
router = APIRouter(prefix="/api/chat", tags=["chat"])

Embedder = Callable[[str], Awaitable[list[float]]]
Generator = Callable[[list, list[ChatProduct], dict[int, str]], Awaitable[str]]
CANDIDATES = 50


def get_embedder() -> Embedder:
    return embed.embed_query


def get_generator() -> Generator | None:
    """None means no LLM is configured (retrieval-only mode)."""
    return chatlib.llm_reply if settings.anthropic_api_key else None


@router.post("", response_model=ChatResponse)
async def chat(
    body: ChatRequest,
    conn: Annotated[AsyncConnection, Depends(get_conn)],
    embedder: Annotated[Embedder, Depends(get_embedder)],
    generator: Annotated[Generator | None, Depends(get_generator)],
) -> ChatResponse:
    vector = await embedder(body.messages[-1].content)
    rows = (
        await conn.execute(
            load_sql("chat_retrieval"),
            {"embedding": embed.to_vector_literal(vector), "candidates": CANDIDATES, "k": settings.chat_top_k},
        )
    ).mappings().all()
    products = [ChatProduct(**{k: r[k] for k in ChatProduct.model_fields}) for r in rows]

    if generator is not None and products:
        try:
            reply = await generator(body.messages, products, {r["id"]: r["description"] for r in rows})
            return ChatResponse(reply=reply, products=products, mode="llm")
        except Exception:
            log.exception("LLM call failed; falling back to retrieval-only reply")
    return ChatResponse(reply=chatlib.fallback_reply(products), products=products, mode="retrieval_only")
