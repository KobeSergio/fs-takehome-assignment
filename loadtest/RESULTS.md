# Load test results

Run on 2026-11-26. Thresholds for every run: `http_req_failed rate<0.01`, `http_req_duration p(95)<300`.

## Environment (read this before comparing to anything else)

- Laptop, Docker Desktop VM with 12 CPUs / 8 GB, **shared with many unrelated containers** (a local Supabase stack).
- The k6 generator runs in a Docker container **on the same host** as the system under test, so it competes for CPU.
- Baseline `api`: 1 uvicorn worker, container limit 1 CPU / 512 MB, direct to Postgres, no cache.
- Scaled `api-scaled`: gunicorn + 4 uvicorn workers, limit 4 CPU / 1 GB, via PgBouncer (transaction mode, pool 20),
  bestsellers cache TTL 60 s.
- Postgres 16 in a container, unconstrained, ~97k seeded rows. Both profiles share it.
- Numbers are one run each; expect noise of tens of percent. They show orders of magnitude, not a benchmark.

## Commands

```bash
make up                      # baseline on :8000 (+ db, frontend)
make up-scaled               # adds pgbouncer + api-scaled on :8001
make loadtest-smoke  TARGET=baseline|scaled
make loadtest-load   TARGET=baseline|scaled            # TARGET_RPS=3300 RAMP=60s DURATION=60s by default
make loadtest-stress TARGET=baseline|scaled            # STRESS_MAX_VUS=400 by default
```

Runs below used these environment overrides:

```bash
TARGET_RPS=400  RAMP=20s DURATION=40s make loadtest-load TARGET=baseline   # also TARGET=scaled
TARGET_RPS=1000 RAMP=30s DURATION=40s make loadtest-load TARGET=scaled
TARGET_RPS=2000 RAMP=20s DURATION=40s MAX_VUS=3000 make loadtest-load TARGET=scaled
TARGET_RPS=3000 RAMP=20s DURATION=40s MAX_VUS=3000 make loadtest-load TARGET=scaled
make loadtest-load TARGET=baseline                                         # full 3,300 req/s target, 60 s ramp + 60 s hold
make loadtest-load TARGET=scaled
STRESS_MAX_VUS=1600 make loadtest-stress TARGET=scaled
```

Raw k6 summaries are written to `loadtest/results/*.json` (not committed).

## Smoke (2 VUs, 30 s)

| Target | req/s | p95 | Errors |
|---|---|---|---|
| baseline | 9.4 | 29.5 ms | 0% |
| scaled | 9.5 | 12.9 ms | 0% |

## Load (open model, ramping-arrival-rate)

"Achieved req/s" is the run average including the ramp, so it is lower than the hold-phase rate.

| Target | Target req/s | Achieved req/s | p95 | p99 | Errors | Dropped iterations | Threshold |
|---|---|---|---|---|---|---|---|
| baseline | 400 | 337 (all of it) | 22 ms | 98 ms | 0% | 0 | pass |
| scaled | 400 | 337 (all of it) | 3 ms | 4 ms | 0% | 0 | pass |
| scaled | 1,000 | 796 (all of it) | 6 ms | 20 ms | 0% | 0 | pass |
| scaled | 2,000 | 1,679 (all of it) | 221 ms | 340 ms | 0% | 0 | pass |
| scaled | 3,000 | 2,500 | 345 ms | 567 ms | 0% | 1,117 | **fail** (p95) |
| baseline | 3,300 | 593 | 10.5 s | 15.5 s | 0.01% | 229,126 | **fail** |
| scaled | 3,300 | 2,198 | 1.9 s | 3.0 s | 0% | 34,727 | **fail** |

For the 3,300 rows the arrival rate could not be met: k6 reports the requests it could not start as dropped
iterations, and queued requests show up as multi-second latency. "All of it" means every scheduled request was sent.

## Stress (closed model, ramping VUs, no think time, 15 s per step)

| Target | VUs reached | Peak req/s | Result |
|---|---|---|---|
| scaled, `STRESS_MAX_VUS=400` | 400 | 3,756 (avg over run) | passed: p95 168 ms, p99 263 ms, 0% errors |
| scaled, `STRESS_MAX_VUS=1600` | aborted at ~54 s (about 700-800 VUs) | ~3,600 | p95 crossed 300 ms (314 ms at abort); 0% errors |

Ceiling of the scaled profile on this machine: roughly 3,600-3,800 req/s with a closed population of up to about
600 VUs under the 300 ms p95 budget. Throughput plateaus while latency keeps growing, which is saturation, not
failure: no errors were observed at any step. During the 3,300 req/s run the `api-scaled` container sat at its
4-CPU limit and Postgres at about 230% CPU.

## Reading the results

- Baseline ceiling is about 550-600 req/s (one worker on one CPU). At the 3,300 req/s target it queues without bound.
- The scaled profile sustains about 2,000 req/s inside the latency budget in the open model, and about 3,700 req/s in
  the closed model. That is roughly 3.5-6x the baseline, bounded by the 4 CPUs given to the API container and by the
  load generator competing for the same host.
- The full 16,384-user target (3,300 req/s open model) was **not** met on this machine. Meeting it needs more API CPU
  (the API is the bottleneck, then Postgres), a separate load-generator host, and horizontal replicas; see the README.
- The bestsellers cache removes ~20% of the traffic from the database entirely (the heaviest query); search traffic
  still reaches Postgres on every request.
