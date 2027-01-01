# 04 — Task Definitions & Evaluation Rubric

**Date:** 2026-12-31  
**Target Snapshot:** `django/django` (`bb4be85f88aa6535bcebf2cf2f7ea5661d8b45b5`)

---

## 1. Four Real-World Django Investigation Tasks

All 18 expected ground-truth source files were independently verified present in `django_snapshot_ab` prior to the first paid call and were never revealed to Claude in either arm:

| Task ID | Category | Execution Order | Expected Important Files |
|---|---|---|---|
| **`T1_feature_flow`** | Feature flow tracing (HTTP/WSGI request → middleware → URL resolver → view → exception handler) | `A → B` | `django/core/handlers/wsgi.py`, `django/core/handlers/base.py`, `django/core/handlers/exception.py`, `django/urls/resolvers.py`, `tests/handlers/tests.py` |
| **`T2_cross_module_deps`** | Cross-module dependency investigation (`QuerySet.filter().select_related()` → `sql/query.py` → `SQLCompiler` → `WhereNode` → DB backend) | `B → A` | `django/db/models/query.py`, `django/db/models/sql/query.py`, `django/db/models/sql/compiler.py`, `django/db/backends/base/base.py`, `django/db/models/sql/where.py` |
| **`T3_bug_investigation`** | Bug investigation (`CsrfViewMiddleware` HTTPS reverse proxy / `CSRF_TRUSTED_ORIGINS` wildcards & ports) | `A → B` | `django/middleware/csrf.py`, `django/http/request.py`, `django/conf/global_settings.py`, `tests/csrf_tests/tests.py` |
| **`T4_change_impact`** | Change-impact analysis (adding `strict_same_site` to `SessionMiddleware` & `SessionBase`) | `B → A` *(halted at Turn 1 by `\$1.70` cap)* | `django/contrib/sessions/middleware.py`, `django/contrib/sessions/backends/base.py`, `django/conf/global_settings.py`, `django/http/response.py`, `tests/sessions_tests/tests.py` |

---

## 2. Independent 6-Dimension Quality Rubric (`0`–`5` Each, Max `30`)

1. **Correctness (`0–5`):** Technical accuracy verified against actual Django snapshot source code.
2. **Relevant source files identified (`0–5`):** Coverage of the independently verified expected files.
3. **Dependency understanding (`0–5`):** Accurate cross-module call chains, interfaces, and callers/callees.
4. **Completeness (`0–5`):** Whether all parts of the prompt (including tests/edge cases) were answered.
5. **Unsupported claims (`0–5`):** `5` = zero fabricated paths or unsupported claims; `0` = missing output or unsupported claims.
6. **Technical usefulness (`0–5`):** Practical value to a senior engineer acting on the report.
