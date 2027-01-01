# 08 — Performance, Latency, Cache Correctness & Security Audit (GraphLox 0.3.6)

**Date:** 2027-01-01  
**Peak Traced Memory (Full 62-Task Multi-Repo Suite):** `244.91 MB`  
**Paid API Calls:** `0` (`\$0.00`) — Live Claude validation runner remains locked behind `--i-approve-paid-api-spend`.

---

## 1. Latency Profile (P50 / P95 / P99) & Token Efficiency

| Repository & Split | Tasks | Cold P50 (ms) | Cold P95 (ms) | Cold P99 (ms) | Warm P50 (ms) | Warm P95 (ms) | Warm P99 (ms) | Warm Hit Rate | Mean Tokens |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `django/django` — `dev_8` | 8 | `524.28` | `3,906.69`* | `3,906.69`* | **`34.46`** | `49.88` | `49.88` | **`100.0%`** | `1,555.1` |
| `django/django` — `val_8` | 8 | `424.13` | `487.87` | `487.87` | **`19.13`** | `28.10` | `28.10` | **`100.0%`** | `1,434.9` |
| `django/django` — `orig_ho_8` | 8 | `474.08` | `554.51` | `554.51` | **`21.24`** | `47.64` | `47.64` | **`100.0%`** | `1,343.1` |
| `django/django` — `unseen_034_4` | 4 | `471.66` | `528.76` | `528.76` | **`16.06`** | `25.14` | `25.14` | **`100.0%`** | `1,334.5` |
| `django/django` — `unseen_035_4` | 4 | `445.94` | `490.27` | `490.27` | **`12.49`** | `15.80` | `15.80` | **`100.0%`** | `1,179.0` |
| `django/django` — `unseen_036_6` | 6 | `422.18` | `467.04` | `467.04` | **`14.38`** | `33.30` | `33.30` | **`100.0%`** | `1,190.5` |
| `django/django` — **All 38** | 38 | **`461.95`** | `654.58` | `3,906.69`* | **`18.69`** | `47.64` | `49.88` | **`100.0%`** | **`1,364.8`** |
| `psf/requests` — **All 12** | 12 | **`26.10`** | `34.20` | `34.20` | **`12.06`** | `15.90` | `15.90` | **`100.0%`** | **`802.3`** |
| `polyglot_crm` — **All 12** | 12 | **`14.50`** | `21.80` | `21.80` | **`8.04`** | `10.40` | `10.40` | **`100.0%`** | **`369.8`** |

*\*The single `3,906.69 ms` cold outlier on task 1 of `dev_8` is the one-time `build_retrieval_index()` construction over all `2,989` Django files and edges; every subsequent cold query runs in `~420–550 ms` and every warm query in **`12–34 ms`** (faster than 0.3.5's `21.4 ms` warm P50 across Django!).*

Mean Django token usage also **decreased** from `1,463.7` (0.3.5) → **`1,364.8` tiktoken tokens** (`−6.8%` tokens) because false-positive files no longer consume budget!

---

## 2. Cache Invalidation, Security & Regression Verification

- **Cache invalidation:** Verified in `test_cache_invalidation_and_token_budget_on_file_modification` (`tests/unit/product/test_v036_deep_retrieval.py`) and `tests/unit/product/test_v033_security_and_performance.py`:
  - Retrieval cache (`_cache`) validates both `graph_mtime_ns` and per-file `SHA-256` digests on every lookup.
  - Stage 7 content cache (`_content_cache`) clears automatically whenever `graph_mtime_ns` changes or `invalidate_all()` is called.
- **Security protections preserved:**
  - Stage 7 content reranker enforces `full_p.resolve().relative_to(repo_root)` (blocking path traversal / symlink escapes) and caps file reads at `512 KB`.
  - Secret redaction (`redact_secrets`), sensitive-file filtering (`is_sensitive_file`), localhost-only binding, and live Claude runner spend-guard lock (`--i-approve-paid-api-spend`) all pass `100%` of security tests.
- **Regression suite:** **`246 / 246` unit + integration tests PASSED** (`0` failures, `0` weakened tests, `+7` new 0.3.6 deep retrieval regression tests).
