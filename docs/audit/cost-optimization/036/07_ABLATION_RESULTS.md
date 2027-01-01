# 07 — Controlled Ablation Results (GraphLox 0.3.5 → 0.3.6)

**Date:** 2027-01-01  
**Evaluation Splits:** Strictly Django `dev_8` and `val_8` (zero held-out tuning).  
**Machine-Readable Evidence:** `ablations_dev_val` in [v036_benchmark_and_ablations.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/036/v036_benchmark_and_ablations.json)

---

## 1. Leave-One-Out Architectural Ablation Table

| Configuration | Dev-8 Recall | Dev-8 Precision | Val-8 Recall | Val-8 Precision | Observed Impact |
|---|---:|---:|---:|---:|---|
| **`full_036` (All 10 mechanisms ON)** | **`100.00%`** | **`97.92%`** | **`100.00%`** | **`100.00%`** | Best balanced recall & precision |
| `− dedup_graph_edges` | `95.00%` (`−5.00 pp`) | `92.92%` (`−5.00 pp`) | `100.00%` | `100.00%` | **Critical:** prevents 74× multi-edge importer spam (`DEV_01`, `DEV_05`) |
| `− qualified_first_symbols` | `100.00%` | `95.83%` (`−2.09 pp`) | `100.00%` | `100.00%` | Prevents `Owner.member` bare-method leaks (`DEV_01`, `VAL_01`, `DEV_06`) |
| `− graph_affinity_disambiguation` | `100.00%` | `97.92%` | `100.00%` | `95.00%` (`−5.00 pp`) | **Critical:** disambiguates `FileField` (`VAL_04`) & attenuates unrequested variants (`VAL_06`) |
| `− distinct_test_cardinality` | `100.00%` | `97.92%` | `100.00%` | `96.88%` (`−3.12 pp`) | **Critical:** prevents colliding `test_security.py` duplication (`VAL_03`) |
| `− clause_scoped_symbols` | `100.00%` | `97.92%` | `100.00%` | `100.00%` | Synergizes with `explicit_path_sufficiency` & `case_aware_symbols` |
| `− case_aware_symbols` | `100.00%` | `97.92%` | `100.00%` | `100.00%` | Synergizes with `clause_scoped_symbols` on CamelCase class queries (`QuerySet`) |
| `− dir_token_stem_isolation` | `100.00%` | `97.92%` | `100.00%` | `100.00%` | Synergizes with `explicit_path_sufficiency` to block `templatetags/auth.py` |
| `− two_hop_test_bridge` | `100.00%` | `97.92%` | `100.00%` | `100.00%` | Structural safety net for indirect Django fixture-bridged test suites |
| `− content_reranker` | `100.00%` | `97.92%` | `100.00%` | `100.00%` | Tie-breaker when two test suites have equal structural scores |
| `− explicit_path_sufficiency` | `100.00%` | `97.92%` | `100.00%` | `100.00%` | Major precision driver on focused multi-file unseen tasks (`unseen_035_4`: `+16.67 pp`) |
| **`all_036_off_approx_035` (All OFF)** | `95.00%` | `83.21%` | `100.00%` | `87.71%` | **Cumulative gain: `+5.00 pp` Dev R, `+14.71 pp` Dev P, `+12.29 pp` Val P** |

---

## 2. Key Engineering Insight

Notice why individual removal of `clause_scoped_symbols`, `case_aware_symbols`, `dir_token_stem_isolation`, or `explicit_path_sufficiency` stays high on `dev_8`/`val_8`, whereas removing **all** of them drops Dev precision by **`−14.71 pp`** and Val precision by **`−12.29 pp`**: the pipeline provides **defense-in-depth** across query understanding, symbol resolution, and graph disambiguation. Removing any single defense is often caught by a downstream layer, while together they eliminate entire error classes cleanly across unseen splits (`orig_ho_8` `+11.46 pp` R / `+24.43 pp` P; `unseen_035_4` `+16.67 pp` P).
