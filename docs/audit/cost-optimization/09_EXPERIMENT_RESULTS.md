# 09 — Controlled Offline Experiment Results

**Date:** 2026-12-31  
**Raw Data:** [ablation_results.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/ablation_results.json)  
**Measurement Sources:** `GraphLox telemetry` (latency, reuse hits, duplicates removed, recall) & `Estimated tokens` (`chars/4`). **Paid API calls: `0`.**

---

## 1. Eight-Arm Comparison Table (10 Polyglot Tasks)

| Arm | Total Est. Tokens | Mean Est. Tokens / Task | Change vs Arm A | Expected-File Recall | Mean Latency (ms) | Mean Stable Prefix (tok) | Reuse Hits | Dup Spans Removed |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **`A_existing_graphlox`** *(baseline)* | 22,543 | 2,254.3 | `0.00%` | **100.0%** | 5.94 | 0.0 | 0 | 0 |
| **`B_minimal_symbol`** | 11,573 | 1,157.3 | `−48.66%` | **29.4%** *(severe drop)* | 11.84 | 1,008.5 | 0 | 0 |
| **`C_adaptive_budget`** | 20,255 | 2,025.5 | `−10.15%` | 94.1% | 14.24 | 1,008.5 | 0 | 0 |
| **`D_balanced_deps`** | 20,387 | 2,038.7 | `−9.56%` | **100.0%** | 12.56 | 1,008.5 | 0 | 0 |
| **`E_dedup_only`** | 15,838 | 1,583.8 | **`−29.74%`** | **100.0%** | 10.93 | 896.7 | 0 | **49** |
| **`F_reuse_second_pass`** | 15,838 | 1,583.8 | **`−29.74%`** | **100.0%** | **7.67** | 896.7 | **10 / 10** | **49** |
| **`G_cache_prefix_only`** | 21,453 | 2,145.3 | `−4.84%` | **100.0%** | 12.62 | 1,008.5 | 0 | 0 |
| **`H_combined_adaptive`** | 15,838 | 1,583.8 | **`−29.74%`** | **100.0%** | 11.93 | 896.7 | 0 *(cold)* | **49** |

- **Cache invalidation on file mutation:** **`PASS` (`cache_invalidation_verified: true`)**.

---

## 2. Engineering Defect Discovered & Fixed During Ablation

During the initial ablation run, Arms `B`–`H` returned `0.0%` recall and `0` reuse hits. Forensic inspection revealed that `RepoIntelligenceEngine.context()` returns snippet coordinate dicts (`file_path`, `start_line`, `end_line`, `context_start_line`, `context_end_line`) without inline `"content"` text, causing `format_cache_friendly_context()` to skip every snippet.

We fixed this in `adaptive_context.py` by adding `_read_symbol_span(snippet, tight=...)` which reads the exact line range from disk (with strict `repo_root` path confinement and `redact_secrets()`), restoring **100.0% expected-file recall** and verifying **49 duplicate/overlapping spans removed**.

---

## 3. Honest Interpretation of Results

1. **What worked best:** **Span & symbol deduplication (`E` / `H`)** delivered **`−29.74%` estimated context tokens** (`2,254.3 → 1,583.8`) while preserving **`100.0%` expected-file recall** and adding only `~6 ms` of local processing time (`5.94 ms → 11.93 ms` cold; `7.67 ms` warm reuse).
2. **What failed (negative result preserved):** **Aggressive minimal truncation (`B_minimal_symbol`)** cut tokens by `−48.66%` but **destroyed file recall (`100.0% → 29.4%`)**. It must **never** be used as the default mode.
3. **What remains unproven:** Because `0` live paid LLM API calls were executed in this phase, **actual live dollar reduction on Claude/OpenAI APIs and live task-resolution impact remain unproven** until an explicitly authorized live benchmark is run.
