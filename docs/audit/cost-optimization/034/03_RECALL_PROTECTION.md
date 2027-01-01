# 03 — Recall Protection & Remaining Django Misses (0.3.4)

**Date:** 2026-12-31  
**Machine-Readable Evidence:** [v034_generalization_benchmark.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/034/v034_generalization_benchmark.json)

---

## 1. Recall Protection Mechanisms

- **Compound `_tests` intent detection:** Fixed `\b` regex boundary so `sessions_tests`, `settings_tests`, `logging_tests`, `messages_tests`, `syndication_tests`, and `template_tests` reliably trigger test-suite retrieval (`unseen_new_4` Django jumped from `83.34% → 100.00%` recall!).
- **Exact test-suite directory priority (`+42.0`):** Preserves intact directory segments (`admin_views`, `user_commands`, `handlers`, `urlpatterns`) over partial prefix matches (`urlpatterns_reverse`) and secondary test files (`test_context.py`).
- **Calibrated production threshold (`max(11.5, top_prod_sc * 0.26)`):** Protected secondary production anchors (`HttpResponse`, `FileField`, `exception.py`, `api_client.ts`) from being over-pruned while keeping precision high.

## 2. Honest Analysis of Remaining Django Recall Gaps

- On **Django `unseen_new_4`**, recall is **`100.00%`** (`10/10` files).
- On **Django `ho_12`** (8 original + 4 new), macro recall is **`90.28%`** (`micro 88.89%`).
- On **Django `orig_8`** alone, macro recall is **`85.42%`** (missing 3 test files whose symbol-overlap competitors inside `tests/` outscored `tests/<dir>/tests.py`, e.g., `HO_05` `tests/modeladmin/tests.py` beating `tests/admin_views/tests.py`, and `HO_02` `tests/dispatch/tests.py` when `dispatch` wasn't paired with `tests` in the prompt). This explains why we report Django `orig_8` separately rather than hiding it behind small-repo `100%` scores.
