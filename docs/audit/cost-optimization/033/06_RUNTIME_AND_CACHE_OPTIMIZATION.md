# 06 — Runtime & Cache Performance Optimization (0.3.3)

**Date:** 2026-12-31  
**Modified File:** [service.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/service.py)  
**Machine-Readable Evidence:** [v033_multi_repo_benchmark.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/033/v033_multi_repo_benchmark.json)

---

## 1. P50 / P95 / P99 Latency Across Small, Polyglot & Large Repositories

| Repository (Size) | Cold P50 (ms) | Cold P95 (ms) | Cold P99 (ms) | Warm P50 (ms) | Warm P95 (ms) | Warm P99 (ms) | Warm Hit Rate |
|---|---:|---:|---:|---:|---:|---:|---:|
| `polyglot_crm` (`10` files, Py/Go/TS/TSX) | **`13.94`** | `18.71` | `18.71` | **`8.15`** | `10.06` | `10.06` | **`100.0%`** |
| `psf/requests` (`75` files, Python) | **`28.88`** | `64.57` | `64.57` | **`12.27`** | `14.62` | `14.62` | **`100.0%`** |
| `django/django` (`2,989` files, All-24) | **`262.0`** *(3.5× faster than 0.3.2's 926 ms!)* | `663.9` | `2,603.1` *(1st idx build)* | **`30.3`** | `61.5` | `63.7` | **`100.0%`** (`24/24`) |
| **Combined 20-Task Held-Out** | **`31.56`** | `340.67` | `361.22` | **`14.80`** | `61.54` | `63.72` | **`100.0%`** (`20/20`) |

- **Key 0.3.3 Speedup:** Caching `get_repository_summary()` per `graph_mtime_ns` in `service.py` eliminated full-graph `O(V+E)` scans on cold queries, cutting steady-state Django cold latency **`3.5×`** (`926.4 ms → 262.0 ms` P50) while preserving **`100%` cache invalidation correctness** and `221.17 MB` peak traced memory.
