# 08 — Context Reuse & Five-Layer Cache Validation

**Date:** 2026-12-31  
**Machine-Readable Evidence:** [cache_validation.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/031/cache_validation.json)

---

## 1. Distinct Five-Layer Caching Architecture

| Layer | Implementation | Key | Invalidation Trigger |
|---|---|---|---|
| 1. Repository Index Cache | `IncrementalSyncEngine` (`product/`) | File path + content SHA-256 | File content/mtime change |
| 2. Retrieval-Result Cache | `AdaptiveContextOptimizer._cache` | `(task, flags, mode, max_budget, cache_friendly)` | Graph DB `mtime_ns` OR any referenced file SHA-256 change |
| 3. Symbol-Context Cache | `AdaptiveContextOptimizer._symbol_cache` | `(file_path, start, end, max_lines, file_sha256)` | File SHA-256 change (never serves stale lines) |
| 4. Repo-Stable Prefix Cache | `AdaptiveContextOptimizer._prefix_cache` | `(repo_name, graph_mtime_ns)` | Graph rebuild/sync |
| 5. Provider Prompt Cache | `build_anthropic_cached_payload()` | Anthropic ephemeral `cache_control` breakpoints | 5-min TTL or prefix byte change *(unverified live until authorized)* |

## 2. Verified Validation Tests

- **Unchanged content reuse:** `PASS` (`8/8` warm hits on Django, `100.0%` hit rate; warm latency dropped `1,741.6 ms → 1,246.9 ms`).
- **Cross-task isolation:** `PASS` (`Explain alpha in a.py` never reused for `Explain beta in b.py`, `cache_reused = False`).
- **File-mutation invalidation:** `PASS` (single-line edit to `a.py` immediately evicted cached bundle, `cache_reused = False`).
- **Graph-mutation invalidation:** `PASS` (`graph_mtime_ns` mismatch forces fresh retrieval).
