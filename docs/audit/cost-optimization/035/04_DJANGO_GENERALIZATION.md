# 04 — Django Generalization Evaluation (32 Tasks Across 5 Splits)

**Date:** 2026-12-31  
**Snapshot:** `django/django` @ `bb4be85f88aa6535bcebf2cf2f7ea5661d8b45b5` (`2,989` indexed files)  
**Machine-Readable Evidence:** [v035_cross_repo_benchmark.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/035/v035_cross_repo_benchmark.json)

---

## 1. Per-Split Django Performance (Zero Held-Out Tuning)

| Django Split | Tasks | Micro Recall | Macro Recall | Macro Precision | Macro F1 | Mean MRR | Mean Tiktoken Tok | Cold P50 (ms) | Warm P50 (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `dev_8` | 8 | `94.59%` | **`95.00%`** | `81.13%` | `86.70%` | **`1.0000`** | `1,642.9` | `533.2` | `33.9` |
| `val_8` | 8 | **`100.00%`** | **`100.00%`** | **`86.52%`** | **`92.03%`** | `0.9375` | `1,475.2` | `411.2` | `20.3` |
| `orig_ho_8` *(unseen, never tuned)* | 8 | `84.62%` | `85.42%` | `73.07%` | `77.98%` | `0.9375` | `1,395.0` | `475.0` | `30.2` |
| `unseen_034_4` *(unseen)* | 4 | **`100.00%`** | **`100.00%`** | **`100.00%`** | **`100.00%`** | **`1.0000`** | `1,342.5` | `454.4` | `14.9` |
| `unseen_035_4` *(brand-new subsystems)* | 4 | **`100.00%`** | **`100.00%`** | `75.00%` | `85.00%` | **`1.0000`** | `1,340.8` | `455.9` | `13.8` |
| **`django_comb_ho_12` (`orig_8` + `034_4`)** | **12** | `88.89%` | **`90.28%`** | `82.04%` | `85.32%` | **`0.9583`** | `1,377.5` | `475.0` | `18.5` |
| **`django_all_ho_16` (All 16 unseen)** | **16** | **`91.11%`** | **`92.71%`** | `80.28%` | `85.24%` | **`0.9688`** | **`1,368.3`** | `458.4` | **`16.6`** |
| **`django_all_32` (All 32 Django)** | **32** | **`94.55%`** | **`95.10%`** | **`82.05%`** | **`87.30%`** | **`0.9688`** | `1,463.7` | `455.9` | **`21.4`** |
