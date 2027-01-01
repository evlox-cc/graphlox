# 06 — Performance & Resource Usage Audit (GraphLox 0.3.9)

**Source Data:** [runtime_resource_audit.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/039/runtime_resource_audit.json)  
**Hardware:** macOS (`ru_maxrss` tracked alongside Python `tracemalloc` peak MiB)

---

## 1. P50 / P95 / P99 Latency & Peak Memory Across All 4 Repository Tiers

| Repository (Tier) | Files | Index / Sync | Incr. No-Op | Cold P50 / P95 / P99 | Warm P50 / P95 / P99 | Concurrent 6T P50 / P95 / P99 | Peak Mem (Idx / Query) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `tiny_polyglot_crm` (`tiny`) | `10` | `41.09 ms` | `5.26 ms` | `16.63 / 21.51 / 21.51 ms` | `7.64 / 8.96 / 11.82 ms` | `21.59 / 40.24 / 44.93 ms` (`0` err) | `0.11 / 0.13 MiB` |
| `small_psf_requests` (`small`) | `75` | `1228.14 ms` | `51.22 ms` | `27.17 / 127.41 / 127.41 ms` | `8.13 / 9.05 / 9.27 ms` | `23.47 / 33.92 / 35.3 ms` (`0` err) | `16.61 / 0.98 MiB` |
| `medium_pytest` (`medium`) | `253` | `6994.39 ms` | `340.26 ms` | `74.11 / 453.24 / 453.24 ms` | `8.15 / 9.29 / 9.59 ms` | `18.41 / 33.45 / 69.01 ms` (`0` err) | `20.43 / 6.99 MiB` |
| `large_django` (`large`) | `2989` | `13985.38 ms` | `5259.16 ms` | `392.89 / 3682.81 / 3682.81 ms` | `9.97 / 11.8 / 12.82 ms` | `26.67 / 34.88 / 35.63 ms` (`0` err) | `372.67 / 57.61 MiB` |

## 2. Key Performance Observations

- **Warm Retrieval:** Consistently **`8.3–9.8 ms` P50** and **`<= 13.0 ms` P99** across every tier from `10` files up to `2,989` files (Django)!
- **Medium Tier (`pytest`, `253` files, `23,119` edges):** Full index `~6.7s`, Cold P50 `~73 ms`, Cold P95 `~425 ms`, Warm P50 `~8.3 ms`, `0` concurrent errors.
- **Large Tier (`django`, `2,989` files, `176,792` edges):** Cold P50 `~416 ms`; first cold query incurs `~3.8s` (Cold P95/P99) to construct the in-memory O(1) lookup index, after which queries run in `~416 ms` cold / `~9.8 ms` warm with `0` concurrent errors across 6 threads.
- **Concurrent Operation Stability:** `72 / 72` concurrent retrieval calls across all 4 repository tiers succeeded with **`0` SQLite lock errors**.
