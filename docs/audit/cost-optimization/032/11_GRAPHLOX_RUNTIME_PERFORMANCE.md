# 11 — GraphLox Runtime Performance Report

**Date:** 2026-12-31  
**Target:** `django/django` (`2,989` indexed source files)  
**Machine-Readable Evidence:** [performance_results.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/032/performance_results.json)

---

## 1. Runtime Bottlenecks Identified & Fixed

1. **Pre-retrieval warm-cache bypass (`service.py`):** In 0.3.1, `get_adaptive_task_context()` called slow `self._engine.context()` *before* checking `AdaptiveContextOptimizer`'s cache, causing `1,246.9 ms` warm latency. Checking `try_get_cached()` first dropped warm latency to **`38.94 ms` (`32.0×` faster)**!
2. **Pre-indexed graph lookup cache (`_get_graph_index`):** Eliminated repeated `O(V+E)` full-graph scans per query. Cold post-index retrieval latency dropped from **`1,741.64 ms` → `926.44 ms` (`1.88×` faster)** on 2,989-file Django (with one-time initial graph-index build on query 1 taking `~10.6 s`).
3. **Peak traced memory (`tracemalloc`):** `221.13 MB` across all 24 full Django queries + budget sweeps.

## 2. Before vs After Performance Table

| Metric | GraphLox 0.3 | GraphLox 0.3.1 | **GraphLox 0.3.2** | Speedup vs 0.3.1 |
|---|---:|---:|---:|---:|
| Cold retrieval latency (post-index) | `1,613.98 ms` | `1,741.64 ms` | **`926.44 ms`** | **`1.88×` faster** |
| Warm cached retrieval latency | — | `1,246.94 ms` | **`38.94 ms`** | **`32.0×` faster** |
| Full Django index build (`2,989` files) | `13.97 s` | `13.97 s` | **`13.97 s`** | No regression |
