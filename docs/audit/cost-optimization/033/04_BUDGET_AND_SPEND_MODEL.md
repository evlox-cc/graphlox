# 04 — Budget & Spend Model

**Date:** 2026-12-31  
**Machine-Readable Estimates:** [budget_estimates.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/033/budget_estimates.json)  
**Calculator:** `python docs/audit/cost-optimization/033/run_live_claude_032_validation.py --preflight-only`

---

## 1. Per-Task Expected vs Worst-Case Cost (`claude-sonnet-5-6`)

| Arm | Expected Cost / Task | Worst-Case Cost / Task (`7` full turns) |
|---|---:|---:|
| **Arm A (`A_baseline`)** | `\$0.212000` | `\$0.462000` |
| **Arm B (`B_graphlox_032`)** | `\$0.098000` | `\$0.402000` |
| **Arm C (`C_graphlox_032_cached`)** | `\$0.085250` | `\$0.377000` |
| **All 3 Arms Combined (1 Task)** | **`\$0.395250`** | **`\$1.241000`** |
| **All 6 Configured Tasks (18 Runs)** | **`\$2.3715`** | **`\$7.4460`** |

## 2. Spending Limit Scenarios

| Hard Cap (USD) | Reserve (USD) | Operating Cap (USD) | Recommended 3-Arm Tasks (Expected) | Guaranteed Worst-Case Tasks | Projected Cost |
|---:|---:|---:|---:|---:|---:|
| **`\$1.00`** | `\$0.15` | `\$0.85` | `2` tasks (`6` runs) | `0` | `\$0.7905` |
| **`\$1.50`** | `\$0.22` | `\$1.28` | `3` tasks (`9` runs) | `1` | `\$1.1858` |
| **`\$2.00`** | `\$0.30` | `\$1.70` | `4` tasks (`12` runs) | `1` | `\$1.5810` |
| **`\$3.00`** | `\$0.30` | `\$2.70` | **`6` tasks (`18` runs — full manifest)** | `2` | **`\$2.3715`** |
| **`\$5.00`** | `\$0.30` | `\$4.70` | `6` tasks (`18` runs + headroom for repeat) | `3` | `\$2.3715` |

*These are calibrated preflight estimates ONLY — not guaranteed actual spend. Execution stops immediately when cumulative ledger spend + projected next-call cost reaches `operating_cap_usd`.*
