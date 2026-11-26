# Chatbot (Stage C)

> Part of the [spec index](README.md).

## Stack

LangChain, `langchain-anthropic` (default model `claude-sonnet-5-5`, env `CHAT_MODEL`), `fastembed` local embeddings, pgvector

## Migration

- `0003_chat_embeddings` (stage C only) — `vector` extension, `product_embeddings(product_id PK/FK, embedding vector(384), content text)` + HNSW index.

## `POST /api/chat` (stage C)
Request: `{"messages": [{"role": "user"|"assistant", "content": "..."}]}` (stateless; client sends history).
Flow: embed last user message (fastembed, 384-d) → pgvector similarity search restricted to products with `SUM(stock_quantity) > 0` → top-k (5) with stock + cheapest price → Claude generates recommendation citing only retrieved products; flags Rx-only items, never gives dosing advice.
Response: `{"reply": "...", "products": [{id, name, generic_name, requires_prescription, in_stock_units, cheapest_price}]}`.
No `ANTHROPIC_API_KEY` → `reply` is a deterministic templated summary of retrieved products (endpoint still works).

Seed dependency: template descriptions from [03-seed.md](03-seed.md) are what make retrieval meaningful.
Frontend: a chat panel is added to the stage B app ([06-frontend.md](06-frontend.md)).

## Decisions

### D-08.1 pgvector in the existing Postgres
**Rejected:** a separate vector DB — another service to run for 1k documents.

### D-08.2 Local embeddings, Claude for generation
No second API key; works offline for retrieval. Without `ANTHROPIC_API_KEY` the endpoint degrades to a templated reply.

## Change history

| CR | Date | Ticket | Change | Business reason | PR |
|---|---|---|---|---|---|
| CR-015 | 2026-11-26 | — | RAG chatbot: LangChain + pgvector + Claude | Product recommendations from availability + descriptions | — |
| CR-000 | 2026-11-26 | — | Baseline from assignment PDF | — | — |
