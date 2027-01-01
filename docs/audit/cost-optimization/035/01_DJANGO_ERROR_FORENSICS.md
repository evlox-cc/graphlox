# 01 — Django Retrieval Error Forensics (0.3.4 Baseline)

**Date:** 2026-12-31  
**Discipline:** Development (`dev_8`) and Validation (`val_8`) splits were inspected for algorithmic root causes; Original Held-Out (`orig_ho_8`) was strictly NOT used for weight tuning.

---

## 1. Error Taxonomy Diagnosed on Django Dev & Val

| Error Class | Examples Observed in 0.3.4 Dev/Val | Classification | Root Cause in Source |
|---|---|---|---|
| **Test-fixture helper masquerading** | `tests/sitemaps_tests/urls/https.py`, `tests/test_client_regress/session.py`, `tests/model_fields/storage.py`, `tests/admin_scripts/.../settings.py` | **Ranking failure** | Non-test helper files sitting inside `tests/` received full `+26.0 * idf` stem bonuses despite not being test modules (`tests.py` / `test_*.py`). |
| **Body keyword hijacking exact test suite** | `tests/dispatch/tests.py` beating `tests/generic_views/test_base.py` on `VAL_05` (`"dispatch HTTP requests ... generic_views tests"`) | **Ranking failure** | `parent_dir in kw_set` awarded `+42.0` exact-suite points to ordinary body words (`dispatch`, `request`) rather than restricting exact-suite priority to explicit test-intent words (`test_topic_words` / `*_tests`). |
| **Explicit path broadcasting its basename** | `django/db/backends/mysql/compiler.py` (`DEV_02`), `django/contrib/auth/forms.py` (`DEV_06`) | **Retrieval/Ranking failure** | `for bn in basenames` broadcast `compiler.py` / `forms.py` across the entire repo even when an exact path (`django/db/models/sql/compiler.py`) already matched. |
| **Single-file score dominance starving companions** | `django/http/response.py` (`HttpResponseNotAllowed`, `df=1`) dropped on `VAL_05`; `django/core/handlers/exception.py` dropped on `VAL_01` | **Context selection failure** | Uncapped `top_prod_sc * 0.26` exceeded `24.0` when one file accumulated explicit-path + 3 symbols (`~95` pts), pruning valid unique-symbol (`df<=2`) and same-package graph-linked companions. |
| **Duplicate test-module stem tie** | `tests/check_framework/test_security.py` alongside `tests/middleware/test_security.py` on `VAL_03` | **Ranking failure** | No package-token alignment tie-breaker between `django/middleware/security.py` and `tests/middleware/test_security.py`. |
