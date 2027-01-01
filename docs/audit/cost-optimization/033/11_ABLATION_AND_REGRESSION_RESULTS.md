# 11 — Ablation & Regression Results (0.3.2 vs 0.3.3)

**Date:** 2026-12-31  
**Machine-Readable Evidence:** [v033_ablation_and_regression.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/033/v033_ablation_and_regression.json)

---

## 1. Controlled 0.3.2 → 0.3.3 Ablation Comparison (Identical 24 Django Tasks)

| Metric | GraphLox 0.3.2 | **GraphLox 0.3.3** | Isolated Improvement Driver |
|---|---:|---:|---|
| Django All-24 Macro Recall | `88.61%` | **`94.51%`** (`+5.90 pp`) | Importer-IDF + primary test-suite boost + singular/plural match |
| Django Val Macro Recall | `85.42%` | **`100.00%`** (`+14.58 pp`) | Lower `dir_prefix` weight (`VAL_04`) + primary test-suite boost |
| Django Held-Out Precision | `35.94%` | **`64.90%`** (`+28.96 pp`) | Adaptive relative score-gap pruning (`prod_cutoff`, `test_cutoff`) |
| Django Held-Out Mean Tokens | `1,722.5` | **`1,483.9`** (`−13.9%`) | Score-gap pruning removes irrelevant tail snippets |
| Django Cold P50 Latency | `926.4 ms` | **`262.0 ms`** (`3.5×` faster) | `graph_mtime_ns` summary cache in `service.py` |
| Django Warm P50 Latency | `38.9 ms` | **`30.3 ms`** (`100%` hit rate) | Pre-retrieval `try_get_cached()` |

## 2. Full Automated Regression Suite

- **Command:** `.venv/bin/pytest tests/unit/ -q --tb=short`
- **Result:** **`233 / 233` passed (`100.0%`)**, `0` failed, `0` errors, zero weakened tests.
- **Live runner lock:** Verified `LIVE_EXECUTION_LOCKED = True` (`test_05_incomplete_max_tokens_zero_mcp_attribution_and_live_lock` passed).
