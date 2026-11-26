# Scaling (Stage D)

> Part of the [spec index](README.md).

**Built:** multi-worker server, per-worker pool sizing, PgBouncer, 60 s in-process TTL cache + `Cache-Control` on bestsellers.
- Workers: gunicorn with `uvicorn.workers.UvicornWorker`, count from `WEB_CONCURRENCY` (default 4) *(CR-022)*.
- Pool sizing: each worker has its own SQLAlchemy pool (`DB_POOL_SIZE` + `DB_MAX_OVERFLOW`; scaled profile 3 + 2). Client connections = workers × (pool + overflow) = 20, below PgBouncer `MAX_CLIENT_CONN` (400); PgBouncer multiplexes them onto `DEFAULT_POOL_SIZE` (20) Postgres connections, far under `max_connections` *(CR-022)*.
- PgBouncer in `transaction` pool mode; the engine sends no server-side prepared statements (`prepare_threshold=None`), which transaction pooling requires *(CR-022)*.
- Bestsellers cache: in-process, per worker, keyed by `(days, limit)`, TTL `BESTSELLERS_CACHE_TTL` seconds (0 = disabled, the default and baseline). A hit does not touch the database. When enabled the response carries `Cache-Control: public, max-age=<ttl>` *(CR-022)*.
**k6 suite** (`loadtest/`, run via `grafana/k6` image), thresholds p95 < 300 ms and errors < 1%:
- smoke — 2 VUs, 30 s.
- load — `ramping-arrival-rate` modeling 16,384 users × ~5 s think time ≈ 3.3k req/s; 80% search (randomized q/category/sort/page) / 20% bestsellers.
- stress — ramping VUs until thresholds break (find the ceiling).
Load parameters are env-driven: `TARGET_RPS` (default 3300), `RAMP`, `DURATION`, `MAX_VUS` *(CR-022)*. Each run against baseline (:8000) and scaled (:8001) profiles; commands and numbers in `loadtest/RESULTS.md`, summarized in README *(CR-022)*.
**Described only:** read replicas, Redis shared cache, stored `min_effective_price` + keyset pagination, materialized view for bestsellers (with code example), horizontal API replicas behind a load balancer, CDN for images, distributed load generation.


## Decisions

### D-07.1 Open-model load test for the 16,384-user target
`ramping-arrival-rate` keeps sending at the target rate even when the server slows, exposing queueing. **Rejected:** VU-only test as the main measure — slow responses throttle VUs and hide latency (kept as the stress test to find the ceiling).

### D-07.2 Build cheap wins, describe the rest
Workers, pool sizing, PgBouncer, bestsellers TTL cache are built; replicas/Redis/MV/stored price are described with trade-offs.

## Change history

| CR | Date | Ticket | Change | Business reason | PR |
|---|---|---|---|---|---|
| CR-022 | 2026-11-26 | — | Built scaling pieces: gunicorn workers, per-worker pool env, PgBouncer (transaction mode), bestsellers TTL cache with `Cache-Control`; k6 scripts parameterized by env; results in `loadtest/RESULTS.md` | Measurable before/after for the 16,384-user scenario | — |
| CR-014 | 2026-11-26 | — | k6 smoke/load/stress suite with thresholds | Demonstrate and measure the 16k-user scenario | — |
| CR-000 | 2026-11-26 | — | Baseline from assignment PDF | — | — |
