# Scaling (Stage D)

> Part of the [spec index](README.md).

**Built:** multi-worker server, per-worker pool sizing, PgBouncer, 60 s in-process TTL cache + `Cache-Control` on bestsellers.
**k6 suite** (`loadtest/`, run via `grafana/k6` image), thresholds p95 < 300 ms and errors < 1%:
- smoke — 2 VUs, 30 s.
- load — `ramping-arrival-rate` modeling 16,384 users × ~5 s think time ≈ 3.3k req/s; 80% search (randomized q/category/sort/page) / 20% bestsellers.
- stress — ramping VUs until thresholds break (find the ceiling).
Each run against baseline and scaled profiles; results summarized in README.
**Described only:** read replicas, Redis shared cache, stored `min_effective_price` + keyset pagination, materialized view for bestsellers (with code example), horizontal API replicas behind a load balancer, CDN for images, distributed load generation.


## Decisions

### D-07.1 Open-model load test for the 16,384-user target
`ramping-arrival-rate` keeps sending at the target rate even when the server slows, exposing queueing. **Rejected:** VU-only test as the main measure — slow responses throttle VUs and hide latency (kept as the stress test to find the ceiling).

### D-07.2 Build cheap wins, describe the rest
Workers, pool sizing, PgBouncer, bestsellers TTL cache are built; replicas/Redis/MV/stored price are described with trade-offs.

## Change history

| CR | Date | Ticket | Change | Business reason | PR |
|---|---|---|---|---|---|
| CR-014 | 2026-11-26 | — | k6 smoke/load/stress suite with thresholds | Demonstrate and measure the 16k-user scenario | — |
| CR-000 | 2026-11-26 | — | Baseline from assignment PDF | — | — |
