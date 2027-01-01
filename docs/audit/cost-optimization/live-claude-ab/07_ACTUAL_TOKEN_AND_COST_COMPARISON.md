# 07 — Actual Provider Token & Cost Comparison

**Date:** 2026-12-31  
**Machine-Readable Record:** [cost_and_token_comparison.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/live-claude-ab/cost_and_token_comparison.json)  
**Measurement Source:** **100% Actual Anthropic Provider-Reported Usage (`claude-sonnet-5-6`)**

---

## 1. Per-Task Matched Comparison (`T1`–`T3`)

*(Positive percentage = GraphLox reduction/savings; negative percentage = GraphLox **increased** usage/cost.)*

| Task ID | Arm A Input | Arm B Input | Input Reduction | Arm A Total Tok | Arm B Total Tok | Total Tok Reduction | Arm A Cost | Arm B Cost | **Actual Cost Reduction** | Req Reduction |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `T1_feature_flow` | 103,906 | 154,998 | **`−49.17%`** *(worse)* | 107,606 | 159,178 | **`−47.93%`** | `\$0.244812` | `\$0.351796` | **`−43.70%`** *(+43.7% cost)* | `−16.67%` (`6→7`) |
| `T2_cross_module_deps` | 163,153 | 217,170 | **`−33.11%`** *(worse)* | 168,856 | 223,349 | **`−32.27%`** | `\$0.383336` | `\$0.496130` | **`−29.42%`** *(+29.4% cost)* | `−14.29%` (`7→8`) |
| `T3_bug_investigation` *(0 MCP)* | 37,196 | 33,717 | `+9.35%` | 39,994 | 36,032 | `+9.91%` | `\$0.102372` | `\$0.090584` | `+11.51%` *(0 MCP calls!)* | `0.00%` (`3→3`) |
| **Aggregate (`T1`–`T3`)** | **304,255** | **405,885** | **`−33.40%`** | **316,456** | **418,559** | **`−32.26%`** | **`\$0.730520`** | **`\$0.938510`** | **`−28.47%`** *(+28.5% cost)* | **`−12.50%`** (`16→18`) |

---

## 2. Critical Statistical & Methodological Notes

1. **Sample size limitation:** With only **3 completed matched tasks** (and `T4` halted by the `\$1.70` operating cap after Turn 1), **statistical generalization is strictly limited** — no statistical significance is claimed.
2. **Where GraphLox increased cost:** On **both tasks where Claude actually invoked GraphLox MCP (`T1` and `T2`)**, GraphLox **materially increased** input tokens (`+49.17%`, `+33.11%`), total tokens (`+47.93%`, `+32.27%`), request count (`+1` turn each), and actual USD cost (`+43.70%`, `+29.42%`).
3. **Why `T3` was cheaper in Condition B:** On `T3`, Claude called **`0` GraphLox MCP tools**, so the `−11.51%` cost difference (`\$0.090584` vs `\$0.102372`) reflects natural tool-path variance, not GraphLox retrieval savings.
4. **Cost per successfully completed task:** Cannot be reliably computed as a ratio because **0/3 Baseline runs** and **0/3 GraphLox runs** produced a non-truncated final synthesis (`stop_reason = max_tokens` at `1,200` output tokens; only `T1_B` emitted a partial `2,879`-character answer).
