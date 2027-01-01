# 03 — Task-Aware Retrieval Improvements (GraphLox 0.3.2)

**Date:** 2026-12-31  
**Modified Files:** [adaptive_context.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/adaptive_context.py), [service.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/service.py)  
**Machine-Readable Evidence:** [ranking_ablation_results.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/032/ranking_ablation_results.json)

---

## 1. Four Principled Engineering Improvements Implemented

1. **Acronym-Aware CamelCase Extraction (`_extract_query_signals`):** Updated regex to `\b[A-Z][A-Za-z0-9]*[a-z][A-Za-z0-9]*\b` so `WSGIHandler`, `ASGIHandler`, `URLResolver`, `SQLCompiler`, `HttpRequest`, etc. are extracted identically across all languages.
2. **Pre-Indexed Graph Lookup Structure (`_get_graph_index`):** Builds `O(1)` maps (`sym_to_files`, `qname_to_files`, `file_out_edges`, `file_in_edges`, `basename_df`, `sym_df`) once per `graph_mtime_ns`, eliminating full-graph `O(V+E)` scans per query.
3. **Directory-Prefix + Dedicated Test-Suite Anchor Allocation:** Matches explicit directory paths (`django/template`, `django/core/files/storage`), boosts test files that directly import top production anchors via `file_in_edges`, and reserves up to 2 test-suite slots alongside top 6 production anchors (max 8 anchors total).
4. **Fast Pre-Retrieval Cache Bypass + High-Confidence Graph Path (`service.py`):** Checks `try_get_cached()` before calling `_engine.context()` and falls back to `_engine.context()` (with `bypass_cache=True`) only when graph-grounded retrieval finds `< 2` anchors.

## 2. Verified Retrieval Progression on Django Dev (8 Tasks)

| Version | Macro Recall | Micro Recall | Precision | Mean MRR | Mean Dependencies |
|---|---:|---:|---:|---:|---:|
| GraphLox 0.3 (baseline) | `13.12%` | — | `11.37%` | — | `2.00` |
| GraphLox 0.3.1 (IDF only) | `81.25%` | — | `53.57%` | `1.0000` | `103.38` |
| **GraphLox 0.3.2 (acronym + test slots + dir prefix)** | **`91.88%`** *(+78.76 pp)* | **`91.89%`** | **`53.12%`** (`67.5%` P@5) | **`1.0000`** | **`252.88`** |
