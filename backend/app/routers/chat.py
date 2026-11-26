"""POST /api/chat: RAG over product embeddings. Spec: docs/spec/08-chatbot.md."""
import logging
import time
from collections import deque
from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request

from app import chat as chatlib
from app import embed
from app.chat import ChatProduct, ChatRequest, ChatResponse
from app.config import settings
from app.db import get_conn_opener, load_sql

log = logging.getLogger("app.chat")
router = APIRouter(prefix="/api/chat", tags=["chat"])

Embedder = Callable[[str], Awaitable[list[float]]]
Generator = Callable[[list, list[ChatProduct], dict[int, str]], Awaitable[str]]
CANDIDATES = 50
WINDOW_SECONDS = 60.0

# Sliding-window request log per client IP. In-process, so each worker counts separately (see spec 08).
_hits: dict[str, deque[float]] = {}


def reset_rate_limit() -> None:
    _hits.clear()


def rate_limit(request: Request) -> None:
    limit = settings.chat_rate_limit_per_minute
    if limit <= 0:
        return
    now = time.monotonic()
    if len(_hits) > 10_000:  # drop idle clients so the map cannot grow without bound
        for ip in [ip for ip, q in _hits.items() if not q or q[-1] <= now - WINDOW_SECONDS]:
            del _hits[ip]
    hits = _hits.setdefault(request.client.host if request.client else "unknown", deque())
    while hits and hits[0] <= now - WINDOW_SECONDS:
        hits.popleft()
    if len(hits) >= limit:
        retry_after = max(1, int(hits[0] + WINDOW_SECONDS - now) + 1)
        raise HTTPException(429, "Too many chat requests; try again later.", headers={"Retry-After": str(retry_after)})
    hits.append(now)


def get_embedder() -> Embedder:
    return embed.embed_query


def get_generator() -> Generator | None:
    """None means no LLM is configured (retrieval-only mode)."""
    return chatlib.llm_reply if settings.anthropic_api_key else None


@router.post("", response_model=ChatResponse, dependencies=[Depends(rate_limit)])
async def chat(
    body: ChatRequest,
    open_conn: Annotated[object, Depends(get_conn_opener)],
    embedder: Annotated[Embedder, Depends(get_embedder)],
    generator: Annotated[Generator | None, Depends(get_generator)],
) -> ChatResponse:
    vector = await embedder(body.messages[-1].content)
    # Short connection scope: the connection goes back to the pool before the (slow) LLM call.
    async with open_conn() as conn:
        rows = (
            await conn.execute(
                load_sql("chat_retrieval"),
                {"embedding": embed.to_vector_literal(vector), "candidates": CANDIDATES, "k": settings.chat_top_k},
            )
        ).mappings().all()
    products = [ChatProduct(**{k: r[k] for k in ChatProduct.model_fields}) for r in rows]

    if generator is not None and products:
        try:
            history = chatlib.trim_history(body.messages)
            reply = await generator(history, products, {r["id"]: r["description"] for r in rows})
            return ChatResponse(reply=reply, products=products, mode="llm")
        except Exception:
            log.exception("LLM call failed; falling back to retrieval-only reply")
    return ChatResponse(reply=chatlib.fallback_reply(products), products=products, mode="retrieval_only")
