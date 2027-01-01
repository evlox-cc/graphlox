# 03 — Precision & Recall Ablation (0.3.4 → 0.3.5)

**Date:** 2026-12-31

---

## 1. Controlled Ablation Table on Django Splits

| Configuration | Dev-8 (R / P / F1) | Val-8 (R / P / F1) | Unseen-034-4 (R / P / F1) | Unseen-035-4 (R / P / F1) | Django All-32 (R / P / F1) |
|---|---|---|---|---|---|
| **0.3.4 Baseline** | `95.0%` / `74.8%` / `83.0%` | `88.5%` / `75.2%` / `80.5%` | `100.0%` / `93.8%` / `96.4%` | — | `91.1%` / `78.9%` / `83.8%` *(28 tasks)* |
| **0.3.5 Draft A** *(unguarded `package_graph_coherence` at `sc>=4.0`, `exact_test_suite +46`)* | `95.0%` / `81.1%` / `86.7%` | `100.0%` / `76.5%` / `85.0%` | `91.7%` / `91.7%` / `91.7%` | `87.5%` / `66.7%` / `75.0%` | `92.5%` / `77.5%` / `83.3%` |
| **0.3.5 Final** *(guarded coherence `sc>=6.5` + non-dir signal + `exact_test_suite +65` + no-`tests.py` guard on `test_<stem>`)* | **`95.0%` / `81.1%` / `86.7%`** | **`100.0%` / `86.5%` / `92.0%`** *(+11.5 pp R, +11.3 pp P!)* | **`100.0%` / `100.0%` / `100.0%`** | **`100.0%` / `75.0%` / `85.0%`** | **`95.1%` / `82.1%` / `87.3%`** |

## 2. Key Ablation Takeaway

Adding `package_graph_coherence` without a non-`dir_prefix` evidence guard lifted Val recall from `88.5% → 100.0%`, **but** flooded sibling backends (`VAL_07`, `VAL_04`). Requiring genuine lexical/symbol evidence (`sc >= 6.5`) + raising `exact_test_suite` priority (`+65.0`) kept **`100.0%` Val recall** while jumping Val precision **`+10.0 pp`** (`76.5% → 86.5%`, F1 **`92.03%`**) and lifting **both unseen Django splits to `100.0%` recall** (`unseen_034_4` hit **`100% R / 100% P / 100% F1`**!).
