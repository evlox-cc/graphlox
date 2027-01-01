# 04 — Context Quality & Token Optimization (0.3.3)

**Date:** 2026-12-31  
**Tokenizer:** Real `TiktokenTokenizer` (`cl100k_base`)

---

## 1. Context Size & Relevance Progression

| Dataset | 0.3 Mean Tokens | 0.3.2 Mean Tokens | **0.3.3 Mean Tokens** | Reduction vs 0.3 | Recall Retained |
|---|---:|---:|---:|---:|---:|
| Django All-24 | `~3,315` *(est)* | `1,712.2` | **`1,566.0`** | **`−52.8%`** | **`94.51%`** |
| Django Held-Out (8) | `~3,315` *(est)* | `1,722.5` | **`1,483.9`** | **`−55.2%`** | **`88.54%`** (`64.90%` prec) |
| `psf/requests` (6) | — | — | **`926.5`** | — | **`100.00%`** (`80.56%` prec) |
| `polyglot_crm` (6) | — | — | **`427.0`** | — | **`100.00%`** (`88.89%` prec) |
| **Combined 20 Held-Out** | — | — | **`999.6`** | — | **`95.42%`** (`76.79%` prec) |

- **Score-gap pruning effect:** Removing irrelevant tail files simultaneously increased Django Held-Out precision by **`+28.96 pp`** (`35.94% → 64.90%`) AND trimmed another **`−13.9%`** off real `TiktokenTokenizer` context tokens (`1,722.5 → 1,483.9`).
- **Budget adherence:** `100%` of responses stayed within configured budgets with zero blind budget-filling, `100%` stable-prefix determinism, and zero secret leakage.
- *Reminder:* Offline token reductions are NOT treated as proven live Claude API financial savings.
