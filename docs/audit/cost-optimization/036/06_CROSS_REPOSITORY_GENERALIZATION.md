# 06 — Cross-Repository & Multi-Language Generalization (GraphLox 0.3.6)

**Date:** 2027-01-01  
**Machine-Readable Evidence:** [v036_benchmark_and_ablations.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/036/v036_benchmark_and_ablations.json)  
**Benchmark Integrity:** Dev, Validation, Historical Held-Out, and Brand-New Unseen 0.3.6 splits are reported strictly separately. Zero tuning was performed against any held-out or unseen split.

---

## 1. Independent Per-Split & Per-Repository Results (62 Total Tasks)

| Repository & Split | Languages | Tasks | Micro Recall | Macro Recall | Macro Precision | Macro F1 | Mean MRR | Mean Tokens |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| **`django/django` — Dev (`dev_8`, used for design)** | Python | 8 | `100.00%` | **`100.00%`** | **`97.92%`** | **`98.86%`** | **`1.0000`** | `1,555.1` |
| **`django/django` — Val (`val_8`, used for design)** | Python | 8 | `100.00%` | **`100.00%`** | **`100.00%`** | **`100.00%`** | **`1.0000`** | `1,434.9` |
| **`django/django` — Orig Held-Out (`orig_ho_8`, NEVER tuned)** | Python | 8 | `96.15%` | **`96.88%`** | **`97.50%`** | **`96.83%`** | **`1.0000`** | `1,343.1` |
| **`django/django` — Unseen-034 (`unseen_034_4`)** | Python | 4 | `100.00%` | **`100.00%`** | **`100.00%`** | **`100.00%`** | **`1.0000`** | `1,334.5` |
| **`django/django` — Unseen-035 (`unseen_035_4`)** | Python | 4 | `100.00%` | **`100.00%`** | **`91.67%`** | **`95.00%`** | **`1.0000`** | `1,179.0` |
| **`django/django` — Brand-New Unseen-036 (`unseen_036_6`)** | Python | 6 | `100.00%` | **`100.00%`** | **`100.00%`** | **`100.00%`** | **`1.0000`** | `1,190.5` |
| *Django Historical Combined Held-Out (`16` tasks: orig+034+035)* | Python | 16 | `97.78%` | **`98.44%`** | **`96.67%`** | **`97.16%`** | **`1.0000`** | `1,299.9` |
| *Django All Held-Out (`22` tasks: orig+034+035+036)* | Python | 22 | `98.25%` | **`98.86%`** | **`97.58%`** | **`97.94%`** | **`1.0000`** | `1,270.1` |
| **`psf/requests` — Historical (`10` tasks)** | Python | 10 | `100.00%` | **`100.00%`** | **`100.00%`** | **`100.00%`** | **`1.0000`** | `811.5` |
| **`psf/requests` — All (`12` tasks, +2 new unseen)** | Python | 12 | `100.00%` | **`100.00%`** | **`100.00%`** | **`100.00%`** | **`1.0000`** | `802.3` |
| **`polyglot_crm` — Historical (`10` tasks)** | Py+Go+TS+TSX | 10 | `100.00%` | **`100.00%`** | **`100.00%`** | **`100.00%`** | **`1.0000`** | `340.6` |
| **`polyglot_crm` — All (`12` tasks, +2 new unseen)** | Py+Go+TS+TSX | 12 | `100.00%` | **`100.00%`** | **`100.00%`** | **`100.00%`** | **`1.0000`** | `369.8` |

---

## 2. Remaining Held-Out / Unseen Errors (Full Transparency — Only 3 Across 46 Held-Out Tasks)

1. `orig_ho_8` — `HO_01_feature_flow` (`100%` R / `80%` P): Selected `django/template/backends/django.py` alongside `engine.py`, `base.py`, `context.py` (genuine template backend wrapper).
2. `orig_ho_8` — `HO_02_cross_module_deps` (`75%` R / `100%` P): Prompt did not mention the word `"test"` or `"tests"`, so intent-driven test filtering intentionally did not attach `tests/dispatch/tests.py`.
3. `unseen_035_4` — `V035_DJ_02_humanize` (`100%` R / `66.67%` P): Prompt mentioned `"template filters"` and `"humanize"`, pulling in `django/utils/translation/template.py` via lexical stem `"template"`.

Zero errors occurred on `val_8` (8/8), `unseen_034_4` (4/4), `unseen_036_6` (6/6), `psf/requests` (12/12), or `polyglot_crm` (12/12).
