# 09 — Runtime, Memory & 5-Mutation Cache Performance (GraphLox 0.3.8)

**Source Data:** [runtime_performance.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/038/runtime_performance.json), [cache_validation.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/038/cache_validation.json)

---

## 1. Indexing, Cold/Warm Query Latency & Peak Memory Across 4 Repositories

| Repository (Tier) | Files | Symbols | Edges | Index / Sync | Incremental No-Op | Cold P50 / P95 | Warm P50 / P95 | Peak Mem (Idx / Query) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `polyglot_crm` (`tiny`) | `14` | `18` | `93` | `41.77 ms` | `6.49 ms` | `25.43 / 45.14 ms` | `9.15 / 9.59 ms` | `0.16 / 0.21 MiB` |
| `psf_requests` (`small`) | `75` | `720` | `2701` | `1256.5 ms` | `50.6 ms` | `35.8 / 75.23 ms` | `9.79 / 10.17 ms` | `15.36 / 0.87 MiB` |
| `pallets_flask` (`small`) | `80` | `1735` | `5365` | `1445.57 ms` | `110.2 ms` | `39.85 / 127.12 ms` | `9.58 / 10.21 ms` | `8.2 / 1.91 MiB` |
| `django_django` (`large`) | `2989` | `45726` | `176792` | `14261.43 ms` | `5482.01 ms` | `471.85 / 3835.95 ms` | `10.55 / 11.71 ms` | `374.56 / 56.42 MiB` |

### Performance Observations
- **Warm Cache Latency:** Sub-`12 ms` P95 across ALL 4 repositories — including **`10.55 ms` P50 / `11.71 ms` P95** on the 2,989-file Django codebase!
- **Cold Latency:** `< 150 ms` P95 on Tiny/Small repositories; on 2,989-file Django, first-query graph-index construction makes Cold P95 `3835.95 ms` (first query initializes the O(1) in-memory symbol/edge index) while subsequent cold queries run in `~490 ms` P50.

## 2. Complete 5-Mutation Cache Invalidation Audit

Upgraded `AdaptiveContextOptimizer._graph_mtime()` to compute a WAL-aware blake2b fingerprint of both `graph.sqlite` and `graph.sqlite-wal` (`mtime_ns` + byte size) and wired explicit cache invalidation into `GraphLoxProductService.index_repository()` on any file addition, modification, deletion, or full rebuild.

| Mutation Scenario | Result | Observed State |
|---|---|---|
| `baseline_warm_hit` | **PASS** | `cache_reused=True` |
| `1_file_modification` | **PASS** | `cache_reused=False` |
| `2_file_deletion` | **PASS** | `cache_reused=False` |
| `3_file_rename` | **PASS** | `cache_reused=False` |
| `4_dependency_change` | **PASS** | `cache_reused=False` |
| `5_graph_rebuild` | **PASS** | `cache_reused=False` |

**Overall 5-Mutation Verification:** **`ALL PASSED (5/5)`** — zero stale context entries served.
