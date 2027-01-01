# 03 — Budget Control & Persistent Spend Ledger

**Date:** 2026-12-31  
**Raw Ledger:** [spend_ledger.jsonl](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/live-claude-ab/spend_ledger.jsonl)

---

## 1. Budget Enforcement Summary

| Limit / Metric | Amount (USD) | Status |
|---|---:|---|
| **Hard Maximum Budget** | `\$2.000000` | Strictly respected (`\$0.323596` unspent) |
| **Internal Operating Cap** | `\$1.700000` | Strictly respected (`\$0.023596` unspent) |
| **Protected Reserve** | `\$0.300000` | 100% intact |
| **Actual Total Spend** | **`\$1.676404`** | **Budget guard triggered cleanly before `T4` Turn 2** |

---

## 2. Spend Breakdown by Phase & Run

| Phase / Task | Condition | Requests | Input Tokens | Output Tokens | Cache W / R | Actual Cost (USD) | Cumulative (USD) |
|---|---|---:|---:|---:|---:|---:|---:|
| Pilot (`PILOT_01`, attempt 1) | `pilot` | 1 *(HTTP 400)* | 0 | 0 | 0 / 0 | `\$0.000000` | `\$0.000000` |
| Pilot (`PILOT_01`, attempt 2) | `pilot` | 1 | 35 | 9 | 0 / 0 | `\$0.000160` | `\$0.000160` |
| `T1_feature_flow` | `A_baseline` | 6 | 103,906 | 3,700 | 0 / 0 | `\$0.244812` | `\$0.244972` |
| `T1_feature_flow` | `B_graphlox` | 7 | 154,998 | 4,180 | 0 / 0 | `\$0.351796` | `\$0.596768` |
| `T2_cross_module_deps` | `B_graphlox` | 8 | 217,170 | 6,179 | 0 / 0 | `\$0.496130` | `\$1.092898` |
| `T2_cross_module_deps` | `A_baseline` | 7 | 163,153 | 5,703 | 0 / 0 | `\$0.383336` | `\$1.476234` |
| `T3_bug_investigation` | `A_baseline` | 3 | 37,196 | 2,798 | 0 / 0 | `\$0.102372` | `\$1.578606` |
| `T3_bug_investigation` | `B_graphlox` | 3 | 33,717 | 2,315 | 0 / 0 | `\$0.090584` | `\$1.669190` |
| `T4_change_impact` *(partial)* | `B_graphlox` | 1 | 2,077 | 306 | 0 / 0 | `\$0.007214` | **`\$1.676404`** |
| **TOTAL** | **All** | **37** *(36 HTTP 200)* | **712,252** | **25,190** | **0 / 0** | **`\$1.676404`** | **`\$1.676404`** |

- **Budget guard halt:** Before `T4_change_impact | B_graphlox` Turn 2, projected cost (`\$0.032592`) plus cumulative spend (`\$1.676404`) equaled `\$1.708996 > \$1.70` operating cap. Execution halted immediately without sending the request. No further paid calls (including the optional Phase 6 caching test) were executed.
