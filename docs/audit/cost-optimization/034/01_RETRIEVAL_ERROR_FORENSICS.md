# 01 — Retrieval Error Forensics (GraphLox 0.3.3 Baseline)

**Date:** 2026-12-31  
**Source Data:** [v033_multi_repo_benchmark.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/033/v033_multi_repo_benchmark.json)

---

## 1. Complete False-Positive & False-Negative Root-Cause Classification

Inspection of every single FP and FN across all 36 tasks in 0.3.3 (`24` Django + `6` Requests + `6` Polyglot) revealed **five exact, generalizable ranking defects** (zero benchmark-specific exceptions):

| Root Cause | Affected Tasks in 0.3.3 | Mechanism Verified in Source |
|---|---|---|
| **RC-1: Unconditional test injection** | `DEV_02`, `VAL_02`, `REQ_06`, `POLY_01`, `POLY_06` (+ 2nd test FPs across 11 Django tasks) | `wants_tests` defaulted to `True` for 7 of 8 categories even when the query never mentioned tests, forcing `test_*.py`/`tests.py` into non-test tasks. |
| **RC-2: Compound test-suite & prefix tie-breaking** | All 5 Django FNs (`DEV_01`, `DEV_05`, `HO_01`, `HO_05`, `HO_06`) | Partial prefix matches (`urlpatterns_reverse`) and secondary files (`test_context.py`) received equal weight to exact primary suites (`tests/<exact_dir>/tests.py`), and `_` splitting broke compound names (`admin_views`, `user_commands`). |
| **RC-3: Gratuitous `conf/__init__.py` boost** | 6 Django tasks (`DEV_03`, `DEV_04`, `VAL_03`, `VAL_08`, `HO_04`, `HO_08`) | `config_investigation` boosted `django/conf/__init__.py` even when only `global_settings.py` was referenced. |
| **RC-4: Generic stems & vendored/static subtrees** | `VAL_04` & `VAL_07` (`admin/js/core.js`, `commands/test.py`), `REQ_02` & `REQ_06` (`packages/urllib3/*`) | Generic stems (`core`, `test`, `django`) received `+20` exact-stem points, and vendored third-party directories (`/packages/`, `/vendor/`, `/static/`) received full weight. |
| **RC-5: Single-file legacy fallback pollution** | Single-file tasks (`NEW_POLY_07`, `NEW_POLY_09`, `test_v034`) | `service.py` triggered `_engine.context()` fallback whenever `len(selected_files) < 2`, flooding 1-file tasks with unrelated files. |
