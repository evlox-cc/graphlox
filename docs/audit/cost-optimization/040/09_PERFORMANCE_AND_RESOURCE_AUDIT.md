# 09 — Performance & Resource Audit (0.3.10 Phase I)

**Source Data:** [performance_results.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/040/performance_results.json)

---

## 1. Process Startup, Cache Bounds & Database Growth

| Metric | Measured Result | Verdict |
|---|---|---|
| MCP STDIO cold startup (`initialize`, 5 runs) | P50 `645.04 ms` / P95 `675.77 ms` / P99 `675.77 ms` | **PASS** |
| Studio HTTP server startup (`/api/health == 200`, 3 runs) | P50 `623.99 ms` / P95 `628.82 ms` / P99 `628.82 ms` | **PASS** |
| Bounded retrieval cache after `100` unique queries (`max=64`) | `64` entries (`<= 64`), peak `0.28 MiB`, current `0.26 MiB` | **PASS (No Leak)** |
| Graph DB growth across `10` incremental no-op syncs | `65,536` B → `65,536` B (`stable=True`) | **PASS (Zero Bloat)** |
| Telemetry DB growth across `100` logged retrievals | `135,168` B → `438,272` B (auto-pruned at `max_events=500`) | **PASS** |

## 2. Four-Tier Repository Latency Summary (Small, Medium, Large + Tiny)

| Repository (Tier) | Files | Index / Sync | Cold P50 / P95 / P99 | Warm P50 / P95 / P99 | Concurrent 6T Errors |
|---|---:|---:|---:|---:|---:|
| `tiny_polyglot_crm` (`tiny`) | `10` | `41.09 ms` | `16.63 / 21.51 / 21.51 ms` | `7.64 / 8.96 / 11.82 ms` | `0` |
| `small_psf_requests` (`small`) | `75` | `1228.14 ms` | `27.17 / 127.41 / 127.41 ms` | `8.13 / 9.05 / 9.27 ms` | `0` |
| `medium_pytest` (`medium`) | `253` | `6994.39 ms` | `74.11 / 453.24 / 453.24 ms` | `8.15 / 9.29 / 9.59 ms` | `0` |
| `large_django` (`large`) | `2989` | `13985.38 ms` | `392.89 / 3682.81 / 3682.81 ms` | `9.97 / 11.8 / 12.82 ms` | `0` |
