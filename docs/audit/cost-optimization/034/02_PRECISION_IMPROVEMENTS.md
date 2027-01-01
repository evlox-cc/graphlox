# 02 — Precision Improvements (GraphLox 0.3.4)

**Date:** 2026-12-31  
**Modified Files:** [adaptive_context.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/adaptive_context.py), [service.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/service.py)

---

## 1. Five Principled Precision Upgrades Implemented

1. **Intent-Driven Test Inclusion (`wants_tests`):** Only includes test files when `task_category == "test_discovery"` OR the query explicitly references testing (`\b(tests?|testing|test_[a-z0-9_]+|[a-z0-9_]+_tests?|pytest|unittest|spec)\b`), and defaults to `max_tests = 1` unless 2+ distinct test stems/paths are explicitly named.
2. **Vendored & Static Subtree Attenuation (`0.30×`):** Down-weights `/vendor/`, `/third_party/`, `/packages/`, `/static/`, `/node_modules/` unless explicitly requested by path.
3. **Generic & Repo-Name Stem Filtering:** Excludes `core`, `test`, `main`, `index`, `app`, `common`, `helpers`, `types`, `constants`, `compat`, and the repo root name from receiving high-IDF exact-stem bonuses.
4. **Calibrated Score-Gap Pruning (`prod_cutoff = max(11.5, top_prod_sc * 0.26)`):** Removes weak lexical tail noise while always preserving explicit path, qualified-symbol, and config matches, plus removes gratuitous `conf/__init__.py` injection.
5. **Exact Zero-Anchor Fallback (`len(selected_files) == 0` in `service.py`):** Prevents 1-file localized queries from falling back to noisy legacy retrieval.

## 2. Precision Impact (`0.3.3` → `0.3.4`)

| Dataset | 0.3.3 Macro Precision | **0.3.4 Macro Precision** | Gain |
|---|---:|---:|---:|
| `psf/requests` (Orig 6 / All 10) | `80.56%` | **`100.00%`** / **`100.00%`** | **`+19.44 pp`** |
| `polyglot_crm` (Orig 6 / All 10) | `88.89%` | **`100.00%`** / **`100.00%`** | **`+11.11 pp`** |
| Django Held-Out (`orig_8` / `ho_12`) | `64.90%` | **`79.32%`** / **`84.13%`** | **`+14.42 pp` / `+19.23 pp`** |
| **Combined Orig 20 Held-Out** | `76.79%` | **`91.73%`** | **`+14.94 pp`** |
| **Combined All 32 Held-Out** | — | **`94.05%`** | **>90% achieved** |
