# 10 — Expanded Multi-Repository Benchmark Results (0.3.3)

**Date:** 2026-12-31  
**Paid API Calls:** `0` (`\$0.00`)  
**Machine-Readable Evidence:** [v033_multi_repo_benchmark.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/033/v033_multi_repo_benchmark.json)

---

## 1. Full Multi-Repository Metric Table (With Exact Numerators & Denominators)

| Repository & Split | Languages | Tasks | Micro Recall (Hits/Exp) | Macro Recall | Micro Prec (Hits/Sel) | Macro Prec | Macro F1 | Mean MRR | Mean Tiktoken Tok | Cold P50 / P95 (ms) | Warm P50 (ms) | Warm Hit Rate |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `django/django` — Dev (`2,989` files) | Py + JS | 8 | `94.59%` (`35/37`) | **`95.00%`** | `63.64%` (`35/55`) | `64.27%` | `76.19%` | **`1.0000`** | `1,679.2` | `289.3` / `2,603.1` | `40.2` | `100%` |
| `django/django` — Val (`2,989` files) | Py + JS | 8 | **`100.00%`** (`28/28`) | **`100.00%`** | `57.14%` (`28/49`) | `59.81%` | `74.13%` | `0.9375` | `1,534.9` | `217.8` / `262.0` | `23.2` | `100%` |
| `django/django` — Held-Out (`2,989` files) | Py + JS | 8 | `88.46%` (`23/26`) | `88.54%` | `57.50%` (`23/40`) | **`64.90%`** | `73.77%` | `0.9375` | `1,483.9` | `263.8` / `361.2` | `30.3` | `100%` |
| `django/django` — All 24 | Py + JS | 24 | **`94.51%`** (`86/91`) | **`94.51%`** | `59.72%` (`86/144`) | `62.99%` | `74.70%` | **`0.9583`** | `1,566.0` | `262.0` / `663.9` | `30.3` | `100%` |
| `psf/requests` — Held-Out (`75` files) | Python | 6 | **`100.00%`** (`12/12`) | **`100.00%`** | `75.00%` (`12/16`) | **`80.56%`** | `87.78%` | **`1.0000`** | `926.5` | `28.9` / `64.6` | `12.3` | `100%` |
| `polyglot_crm` — Held-Out (`10` files) | Py+Go+TS+TSX | 6 | **`100.00%`** (`13/13`) | **`100.00%`** | `86.67%` (`13/15`) | **`88.89%`** | `93.33%` | **`1.0000`** | `427.0` | `13.9` / `18.7` | `8.2` | `100%` |
| **Combined 20-Task Multi-Repo Held-Out** | **4 langs / 3 repos** | **20** | **`94.12%`** (`48/51`) | **`95.42%`** | `67.61%` (`48/71`) | **`76.79%`** | **`83.84%`** | **`0.9750`** | **`999.6`** | **`31.6` / `340.7`** | **`14.8`** | **`100%`** |

- **Peak traced memory (`tracemalloc`):** `221.17 MB`.
- **Methodology & Limitations:** Zero held-out leakage (improvements were motivated solely by Dev/Val misses); small sample sizes per individual repo (`6–8` tasks per split) limit statistical generalization.
