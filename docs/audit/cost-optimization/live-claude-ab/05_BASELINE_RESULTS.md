# 05 — Condition A (Baseline) Results

**Date:** 2026-12-31  
**Raw Files:** `run_T1_feature_flow_A_baseline.json`, `run_T2_cross_module_deps_A_baseline.json`, `run_T3_bug_investigation_A_baseline.json`

---

## 1. Per-Task Actual Provider Usage (`A_baseline`, No GraphLox)

| Task ID | Status | Final Stop Reason | Requests | Input Tokens | Output Tokens | Total Tokens | Actual Cost (USD) | API Latency (s) | Tool Calls |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| `T1_feature_flow` | completed | `max_tokens` *(1200)* | 6 | 103,906 | 3,700 | 107,606 | `\$0.244812` | 25.00 s | 22 (`1` list, `11` search, `10` read) |
| `T2_cross_module_deps` | completed | `max_tokens` *(1200)* | 7 | 163,153 | 5,703 | 168,856 | `\$0.383336` | 38.81 s | 37 (`12` search, `25` read) |
| `T3_bug_investigation` | completed | `max_tokens` *(1200)* | 3 | 37,196 | 2,798 | 39,994 | `\$0.102372` | 18.09 s | 15 (`5` search, `10` read) |
| `T4_change_impact` | *not run (budget cap)* | — | — | — | — | — | — | — | — |
| **Matched Total (`T1`–`T3`)** | **3 runs** | — | **16** | **304,255** | **12,201** | **316,456** | **`\$0.730520`** | **81.90 s** | **74** |

---

## 2. Behavioral Observations

- Turn 1 baseline input tokens were compact (`1,034`–`1,114` tokens) because only the 3 standard repository tools were registered.
- On `T3_bug_investigation`, Claude located the relevant CSRF files rapidly in just 2 exploration turns (`3` total requests, `\$0.102372`).
- **Critical harness limitation observed:** On all 3 baseline runs, the final synthesis turn hit `stop_reason = "max_tokens"` at `1,200` output tokens before emitting a complete final text answer (`final_answer` length = `0` chars), because `claude-sonnet-5-6` consumed the `1,200`-token output budget on internal reasoning/tool continuation blocks.
