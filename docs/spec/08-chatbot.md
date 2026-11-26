# Chatbot (Stage C)

> Part of the [spec index](README.md).

## Stack

LangChain, `langchain-anthropic` (default model `claude-sonnet-5-5`, env `CHAT_MODEL`), `fastembed` local embeddings, pgvector

## Migration

- `0003_chat_embeddings` (stage C only) — `vector` extension, `product_embeddings(product_id PK/FK ON DELETE CASCADE, content text, embedding vector(384), updated_at)` + HNSW index (`vector_cosine_ops`). Downgrade drops the table and leaves the extension. *(CR-023)*

## Embeddings *(CR-023)*
Model `BAAI/bge-small-en-v1.5` via fastembed. `python -m app.embed` (`make embed`) upserts one row per product (content: name, generic name, category, description, Rx flag); idempotent. The `migrate` container runs it after seeding only when `product_embeddings` is empty. Queries get the bge query prefix; documents do not. The model loads lazily once per process and embedding runs in a worker thread. Model files are cached in the `models` compose volume (`FASTEMBED_CACHE_PATH=/models`).

## `POST /api/chat` (stage C)
Request: `{"messages": [{"role": "user"|"assistant", "content": "..."}]}` (stateless; client sends history). Validation: 1–20 messages, content 1–2000 chars (trimmed), last message from the user, else 422. *(CR-023)*
Flow: embed last user message (fastembed, 384-d) → pgvector similarity search restricted to products with `SUM(stock_quantity) > 0` → top-k (5) with stock + cheapest price → Claude generates recommendation citing only retrieved products; flags Rx-only items, never gives dosing advice.
Retrieval *(CR-023)*: the HNSW index returns a pool of 50 nearest products, the stock filter is applied to that pool, then top 5 (`CHAT_TOP_K`) are kept. `cheapest_price` is the cheapest effective price among in-stock variants. SQL: `app/queries/chat_retrieval.sql`.
Response: `{"reply": "...", "products": [{id, name, generic_name, category, requires_prescription, in_stock_units, cheapest_price}], "mode": "llm"|"retrieval_only"}`. *(CR-023: `category` and `mode` added)*
No `ANTHROPIC_API_KEY`, or the LLM call fails (logged) → `reply` is a deterministic templated summary of retrieved products with `mode: "retrieval_only"`; the endpoint still works. The LLM chain is `ChatPromptTemplate | ChatAnthropic | StrOutputParser`; the prompt restricts answers to retrieved products, requires an Rx warning, forbids dosing advice and refers medical decisions to a pharmacist or physician. *(CR-023)*
CORS now allows POST. *(CR-023)*
Settings: `CHAT_MODEL`, `ANTHROPIC_API_KEY` (optional), `CHAT_TOP_K`; compose passes the first two from the host environment. *(CR-023)*
Abuse limits *(CR-025)*: per-client-IP sliding-window rate limit, `CHAT_RATE_LIMIT_PER_MINUTE` (default 10, `0` disables) → `429` with `Retry-After`; applied before body validation, in-process (per worker). Only the newest `CHAT_HISTORY_MAX_MESSAGES` (10) messages totalling ≤ `CHAT_HISTORY_MAX_CHARS` (8000) are forwarded to the LLM, trimmed to start with a user turn (the last user message is always kept). `CHAT_MAX_TOKENS` (500) caps the model output. Retrieval runs in its own short connection scope, released before the LLM call. Production would add authentication, a shared limiter and an API-key spend cap.

Seed dependency: template descriptions from [03-seed.md](03-seed.md) are what make retrieval meaningful.
Frontend: a chat panel is added to the stage B app ([06-frontend.md](06-frontend.md)).

## Decisions

### D-08.1 pgvector in the existing Postgres
**Rejected:** a separate vector DB — another service to run for 1k documents.

### D-08.2 Local embeddings, Claude for generation
No second API key; works offline for retrieval. Without `ANTHROPIC_API_KEY` the endpoint degrades to a templated reply.

### D-08.3 In-process rate limit, no auth *(CR-025)*
**Context:** the endpoint is anonymous and every call can spend LLM tokens. **Decision:** a per-IP sliding window in process memory plus history/output caps. **Rejected:** an auth system (out of scope for an anonymous catalog demo) and a Redis-backed limiter (another service; per-worker counting is acceptable at this size — with N workers the effective limit is up to N× the setting).

## Change history

| CR | Date | Ticket | Change | Business reason | PR |
|---|---|---|---|---|---|
| CR-025 | 2026-11-26 | — | Chat abuse limits: per-IP rate limit (429), history cap (last 10 messages / 8k chars), configurable `max_tokens`, DB connection released before the LLM call | Bound cost and pool usage of the paid LLM call on an anonymous endpoint | — |
| CR-023 | 2026-11-26 | — | Chatbot implemented: embeddings job, bootstrap wiring, candidate-pool retrieval, `mode` and `category` in response, validation limits, retrieval-only fallback also on LLM failure | Spec refinements discovered while building stage C | — |
| CR-015 | 2026-11-26 | — | RAG chatbot: LangChain + pgvector + Claude | Product recommendations from availability + descriptions | — |
| CR-000 | 2026-11-26 | — | Baseline from assignment PDF | — | — |
