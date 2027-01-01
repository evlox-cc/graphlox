# 01 — Independent Verification of GraphLox 0.3.6

**Date:** 2027-01-01  
**Audit Scope:** Full independent inspection of `retrieval_pipeline.py`, `adaptive_context.py`, `service.py`, `mcp_server.py`, `telemetry.py`, cache invalidation, `v036_benchmark_and_ablations.json`, and all unit/integration tests.

---

## 1. Mathematical & Statistical Verification of 0.3.6 Benchmark JSON

Recomputing micro/macro recall, micro/macro precision, macro F1, and mean MRR directly from per-task `hits_count`, `expected_count`, `selected_count`, and `mrr` in [v036_benchmark_and_ablations.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/036/v036_benchmark_and_ablations.json) matched every reported figure to `0.00` decimal error:

| Split | Verified Tasks | Verified Macro R | Verified Macro P | Verified Macro F1 | Verified MRR | Audit Result |
|---|---:|---:|---:|---:|---:|---|
| Django `dev_8` | 8 | `100.00%` | `97.92%` | `98.86%` | `1.0000` | **EXACT MATCH** |
| Django `val_8` | 8 | `100.00%` | `100.00%` | `100.00%` | `1.0000` | **EXACT MATCH** |
| Django `orig_ho_8` | 8 | `96.88%` | `97.50%` | `96.83%` | `1.0000` | **EXACT MATCH** |
| Django `unseen_034_4` | 4 | `100.00%` | `100.00%` | `100.00%` | `1.0000` | **EXACT MATCH** |
| Django `unseen_035_4` | 4 | `100.00%` | `91.67%` | `95.00%` | `1.0000` | **EXACT MATCH** |
| Django `unseen_036_6` | 6 | `100.00%` | `100.00%` | `100.00%` | `1.0000` | **EXACT MATCH** |
| `psf/requests` `all_12` | 12 | `100.00%` | `100.00%` | `100.00%` | `1.0000` | **EXACT MATCH** |
| `polyglot_crm` `all_12` | 12 | `100.00%` | `100.00%` | `100.00%` | `1.0000` | **EXACT MATCH** |

## 2. Dataset Separation, Leakage & Hidden-Assumption Audit

- **Dataset separation:** Zero duplicate task IDs across all `38` Django tasks (`dev_8`, `val_8`, `orig_ho_8`, `unseen_034_4`, `unseen_035_4`, `unseen_036_6`). Historical datasets (`031`–`035`) and research archives remain unmodified.
- **Benchmark leakage check:** Static scan of [retrieval_pipeline.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/retrieval_pipeline.py) confirmed **zero** benchmark task IDs, zero hardcoded benchmark file paths, and zero dataset-specific rules.
- **Hidden assumptions identified honestly:**
  1. `_SPECIALIZED_VARIANT_TOKENS` lists common backend/extension directory tokens (`gis`, `postgres`, `jinja2`, `xml`, `mysql`, `oracle`, `locmem`, etc.) — general across Python/Django backends, and properly bypassed whenever the token appears as a substring of a query identifier (e.g., `LocMemCache`).
  2. Cache invalidation across `_cache`, `_symbol_cache`, `_prefix_cache`, `_graph_index_cache`, and `_content_cache` is synchronized on `graph_mtime_ns` and per-file `SHA-256` digests, verified by `test_cache_invalidation_and_token_budget_on_file_modification`.
  3. **No new retrieval weakness was found**, so per 0.3.7 discipline we made **zero** changes to `retrieval_pipeline.py`.
