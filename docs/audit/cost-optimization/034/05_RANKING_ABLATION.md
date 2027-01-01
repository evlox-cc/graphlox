# 05 — Ranking Ablation Analysis (0.3.3 → 0.3.4)

**Date:** 2026-12-31

---

## 1. Incremental Ablation Progression (Apples-to-Apples on Original 20 Held-Out Tasks)

| Stage / Configuration | Orig-20 Macro Recall | Orig-20 Macro Precision | Orig-20 Macro F1 | Django HO-8 Precision | New-12 Unseen Recall / Precision |
|---|---:|---:|---:|---:|---:|
| **GraphLox 0.3.3 (Baseline)** | `95.42%` | `76.79%` | `83.84%` | `64.90%` | — |
| **0.3.4 Draft A** *(intent-driven tests + vendored attenuation + strict `0.35×` cutoff, before `_tests` regex & 1-file fallback fix)* | `92.50%` | `92.08%` | `91.94%` | `80.21%` | `94.44%` / `83.33%` |
| **0.3.4 Final** *(+ `[a-z0-9_]+_tests?` intent regex + calibrated `0.26×` cutoff + `len==0` fallback fix)* | **`94.17%`** *(+1.67 pp recovery)* | **`91.73%`** *(+14.94 pp vs 0.3.3!)* | **`92.67%`** *(+8.83 pp vs 0.3.3!)* | **`79.32%`** *(+14.42 pp vs 0.3.3!)* | **`100.00%` / `97.92%`** |

## 2. Key Ablation Insights

1. **Intent-driven test filtering + vendored/generic stem attenuation** was the #1 precision driver (`+15 pp` on Django Held-Out, `80.56% → 100.00%` on `psf/requests`, `88.89% → 100.00%` on `polyglot_crm`).
2. **Fixing `_tests` word-boundary regex + calibrated `0.26×` score-gap cutoff** recovered `+1.67 pp` recall on Orig-20 and lifted Brand-New 12 Unseen recall from `94.44% → 100.00%`.
3. **Fixing `service.py` 1-file fallback (`len == 0` instead of `< 2`)** lifted Brand-New 12 Unseen precision from `83.33% → 97.92%` (`+14.59 pp`!) and Polyglot `new_4` precision from `62.50% → 100.00%`!
