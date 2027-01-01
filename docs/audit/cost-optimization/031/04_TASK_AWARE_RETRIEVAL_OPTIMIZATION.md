# 04 — Task-Aware Retrieval Optimization

**Date:** 2026-12-31  
**Modified Files:** [adaptive_context.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/adaptive_context.py), [service.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/service.py)  
**Machine-Readable Evidence:** [retrieval_quality.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/031/retrieval_quality.json)

---

## 1. Root Cause of 0.3 Retrieval Failure (`13.12%` Recall on Django)

In GraphLox 0.3, `AdaptiveContextOptimizer` consumed only `RepoIntelligenceEngine.context()` without querying the indexed repository graph for explicit path mentions, CamelCase/snake_case symbol names, IDF-weighted symbol specificity, 1-hop cross-module dependencies, config modules, or matching test suites. As a result, 0.3 achieved **`0.0%` recall on 4 of 8 Django tasks** (`T2`, `T3`, `T6`, `T7`), forcing Claude into full fallback exploration.

## 2. Implemented 0.3.1 Task-Aware Graph-Grounded Retrieval

Added `classify_task_category()` (all 8 task categories) and `_retrieve_graph_grounded()` inside `AdaptiveContextOptimizer`:
1. **Explicit path & exact filename stem matching** (disambiguated by Inverse Document Frequency `idf = 1 / (1 + log2(df))`).
2. **IDF-weighted exact & qualified symbol matching** so unique symbols (`WSGIHandler`, `CsrfViewMiddleware`, `SQLCompiler`, `LazySettings`) dominate over ubiquitous methods (`process_view`) or generic filenames (`base.py`, `__init__.py`).
3. **1-hop graph dependency expansion** across `graph.edges()` capturing callers, callees, importers, and cross-file dependency edges.
4. **Test-suite & configuration-module routing** (preferring `tests.py` / `test_*.py` over empty `__init__.py` stubs; prioritizing `global_settings.py` / `conf/__init__.py` on config/constant queries).
5. **Explicit sufficiency & missing-evidence reporting** (`confidence`, `sufficient_to_proceed`, `missing_evidence`) — never claiming complete coverage without evidence.

## 3. Verified 8-Category Django Retrieval Results (`2,989` Indexed Files)

| Task ID | Category | 0.3 Recall | **0.3.1 Recall** | 0.3 Precision | **0.3.1 Precision** | 0.3.1 MRR | 0.3 Deps | **0.3.1 Deps** |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `T1_feature_flow` | `feature_flow` | 20.0% | **60.0%** | 14.3% | **42.9%** | 1.00 | 0 | **26** |
| `T2_cross_module_deps` | `cross_module_deps` | 0.0% | **100.0%** | 0.0% | **71.4%** | 1.00 | 7 | **213** |
| `T3_bug_investigation` | `bug_investigation` | 0.0% | **75.0%** | 0.0% | **42.9%** | 1.00 | 0 | **27** |
| `T4_change_impact` | `change_impact` | 20.0% | **80.0%** | 16.7% | **57.1%** | 1.00 | 5 | **48** |
| `T5_api_route_tracing` | `api_route_tracing` | 40.0% | **60.0%** | 40.0% | **42.9%** | 1.00 | 2 | **32** |
| `T6_data_flow` | `data_flow` | 0.0% | **100.0%** | 0.0% | **71.4%** | 1.00 | 0 | **254** |
| `T7_test_discovery` | `test_discovery` | 0.0% | **100.0%** | 0.0% | **57.1%** | 1.00 | 2 | **159** |
| `T8_config_investigation` | `config_investigation` | 25.0% | **75.0%** | 20.0% | **42.9%** | 1.00 | 0 | **68** |
| **Mean (8 Categories)** | — | **13.12%** | **`81.25%`** *(+68.13 pp)* | **11.37%** | **`53.57%`** *(+42.20 pp)* | **`1.00`** | **2.00** | **`103.38`** |

*Honest limitation:* Mean recall jumped `+68.13 pp` (`13.12% → 81.25%`), though it remains below the `95%` aspiration target on 2,989-file Django because 7 companion files (e.g., `django/core/handlers/wsgi.py`, `django/http/request.py`, `tests/handlers/tests.py`) fell just outside the top-7 anchor cap.
