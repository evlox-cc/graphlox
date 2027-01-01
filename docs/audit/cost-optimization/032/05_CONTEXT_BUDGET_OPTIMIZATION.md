# 05 — Context Budget & Mode Optimization

**Date:** 2026-12-31  
**Tokenizer:** Real `TiktokenTokenizer` (`cl100k_base`) — no rough `chars/4` substitutes  
**Machine-Readable Evidence:** [context_budget_results.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/032/context_budget_results.json)

---

## 1. Multi-Budget Sweep (Django Dev, 8 Tasks)

| Configured Budget | Mean Recall | Actual Tiktoken Tokens | Mean Chars | Observation |
|---:|---:|---:|---:|---|
| `500` | **91.88%** | `727.6` | `2,644.1` | Recall guardrail preserves full symbol/dep index; bodies trimmed cleanly. |
| `1,000` | **91.88%** | `1,004.0` | `3,877.5` | Tight budget with compact 10-line signature excerpts. |
| `2,000` | **91.88%** | `1,436.9` | `5,806.6` | **Sweet spot:** rich multi-file source excerpts under 1.5K tokens. |
| `3,000` | **91.88%** | `1,986.2` | `8,288.5` | Full bounded excerpts for all top anchors. |
| `4,000` | **91.88%** | `2,039.5` | `8,546.0` | Natural ceiling — GraphLox stops filling once useful evidence is complete! |
| `6,000` | **91.88%** | `2,039.5` | `8,546.0` | **Zero blind budget-filling** (`2,039.5` tokens even with 6,000 ceiling). |

## 2. Mode Comparison at 2,400 Budget

| Mode | Mean Recall | Actual Tiktoken Tokens |
|---|---:|---:|
| `minimal` | **91.88%** *(eliminated 0.3 `29.4%` collapse!)* | **`1,015.1`** |
| `balanced` | **91.88%** | `1,494.6` |
| `adaptive` | **91.88%** | `1,704.6` |
| `deep` | **91.88%** | `2,038.5` |
