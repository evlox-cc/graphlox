# 03 — Retrieval Quality Improvements (0.3.2 → 0.3.3)

**Date:** 2026-12-31  
**Modified File:** [adaptive_context.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/adaptive_context.py)  
**Machine-Readable Evidence:** [v033_multi_repo_benchmark.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/033/v033_multi_repo_benchmark.json)

---

## 1. Principled Algorithmic Improvements (Developed on Dev/Val ONLY — Held-Out Sealed)

1. **Adaptive Score-Gap Precision Pruning:** Replaced blind top-6/top-2 padding with dynamic relative cutoffs (`prod_cutoff = max(9.0, top_prod_sc * 0.24)`, `test_cutoff = max(12.0, top_test_sc * 0.55)`) while always preserving explicit path/stem/config/qualified-symbol matches.
2. **Importer-IDF Test Boosting:** Weighted reverse-import boosts by `10.0 / (1 + log2(num_importers))`, eliminating noise from ubiquitous modules (like `global_settings.py`) while strongly surfacing unit tests that directly test specific anchors.
3. **Primary Test-Suite Detection + Singular/Plural Matching:** Prioritized `tests/<suite>/tests.py` and `test_<name>.py` over helper stubs and matched singular/plural directory stems (`handler` ↔ `handlers`).
4. **Balanced Directory-Prefix Weighting:** Lowered `dir_prefix` (`8.5 → 5.0`) so sibling files in a mentioned directory cannot crowd out explicit unique-symbol matches in other modules.

## 2. Verified Multi-Repository Results (`0.3.2` vs `0.3.3`)

| Dataset (Repo / Split) | Tasks | Recall (Macro / Micro) | Precision (Macro / Micro) | Macro F1 | Mean MRR |
|---|---:|---:|---:|---:|---:|
| Django Dev (`2,989` files) — 0.3.2 → **0.3.3** | 8 | `91.88%` → **`95.00%`** / `94.59%` | `53.12%` → **`64.27%`** | `76.19%` | **`1.0000`** |
| Django Val (`2,989` files) — 0.3.2 → **0.3.3** | 8 | `85.42%` → **`100.00%`** / `100.00%` | `37.50%` → **`59.81%`** | `74.13%` | `0.9375` |
| Django Held-Out (`2,989` files) — 0.3.2 → **0.3.3** | 8 | `88.54%` → **`88.54%`** / `88.46%` | `35.94%` → **`64.90%`** *(+28.96 pp!)* | `73.77%` | `0.9375` |
| **Django All-24** — 0.3.2 → **0.3.3** | **24** | `88.61%` → **`94.51%`** / `94.51%` | `42.19%` → **`62.99%`** *(+20.80 pp!)* | `74.70%` | **`0.9583`** |
| `psf/requests` (Small Python, Held-Out) — **0.3.3** | 6 | **`100.00%`** / `100.00%` | **`80.56%`** / `75.00%` | `87.78%` | **`1.0000`** |
| `polyglot_crm` (Py+Go+TS+TSX, Held-Out) — **0.3.3** | 6 | **`100.00%`** / `100.00%` | **`88.89%`** / `86.67%` | `93.33%` | **`1.0000`** |
| **Combined 20-Task Multi-Repo Held-Out** | **20** | **`95.42%`** / **`94.12%`** (`48/51`) | **`76.79%`** / `67.61%` (`48/71`) | **`83.84%`** | **`0.9750`** |

*Honest gap analysis:* Combined 20-task multi-repo held-out recall (`95.42%`) and MRR (`0.9750`) exceed `≥90%` and `≥0.95`. On **Django Held-Out alone (8 tasks)**, recall remained `88.54%` (`23/26` files; 3 missed `tests/<app>/tests.py` files whose names didn't share a stem with the implementation module, e.g., `user_commands` vs `management`, `admin_views` vs `admin/sites`), and precision on 2,989-file Django reached `64.90%` (below `90%`). Next iteration should add reverse-import test-file discovery from `tests/<dir>/tests.py` via 2-hop test-runner references.
