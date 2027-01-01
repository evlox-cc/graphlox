# 10 — Local Cache Correctness & Performance

**Date:** 2026-12-31  
**Machine-Readable Evidence:** [cache_validation_results.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/032/cache_validation_results.json)

---

## 1. Five Distinct Cache Layers Verified

1. **Repository Index Cache** (`IncrementalSyncEngine`)
2. **Retrieval-Result Cache** (`AdaptiveContextOptimizer._cache`, checked pre-retrieval via `try_get_cached()`)
3. **Symbol-Context Cache** (`AdaptiveContextOptimizer._symbol_cache`, keyed by file SHA-256)
4. **Stable Prompt-Prefix Cache** (`AdaptiveContextOptimizer._prefix_cache`, keyed by `repo_name + graph_mtime_ns`)
5. **Anthropic Provider Cache** (`build_anthropic_cached_payload()` — offline verified, live pending)

## 2. Correctness & Latency Results

| Test Case | Result |
|---|---|
| Unchanged file reuse (temp repo) | **PASS** (`cache_reused = True`) |
| Cross-task isolation (`alpha` vs `beta`) | **PASS** (`cache_reused = False`) |
| Single-line file edit invalidation | **PASS** (`cache_reused = False`, stale entry evicted) |
| 24-task Django warm cache hit rate | **`100.0%` (`24/24`)** |
| Warm retrieval latency (0.3.1 → 0.3.2) | **`1,246.94 ms → 38.94 ms` (`32.0×` speedup!)** |
