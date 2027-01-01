# 01 — Architectural Root-Cause Analysis (GraphLox 0.3.5 → 0.3.6)

**Date:** 2027-01-01  
**Discipline:** All root-cause forensics and parameter/mechanism design were conducted strictly on Django Development (`dev_8`) and Validation (`val_8`) splits plus general Django architectural structure. Original Held-Out (`orig_ho_8`), `unseen_034_4`, `unseen_035_4`, and brand-new `unseen_036_6` were never used for tuning.

---

## 1. Executive Diagnosis

In GraphLox 0.3.5, Django validation reached `100.0%` recall / `86.52%` precision while `orig_ho_8` remained at `85.42%` recall / `73.07%` precision and `unseen_035_4` at `100.0%` recall / `75.00%` precision. Deep tracing of `dev_8` and `val_8` candidate scoring proved that **score thresholds were NOT the root cause**. Instead, **seven distinct architectural defects** in query understanding, symbol indexing, dependency-graph aggregation, and test-selection cardinality accounted for nearly all false positives and false negatives:

| # | Root Cause Class | Pipeline Stage | Concrete Dev/Val Evidence | Architectural Mechanism |
|---|---|---|---|---|
| **RC-1** | **Duplicate symbol-edge inflation (`74×` spam)** | Dependency graph construction & test discovery | `DEV_01` (`FN: tests/handlers/tests.py`), `DEV_05` (`FN: tests/urlpatterns/tests.py`) | `file_in_edges[pfp]` stored a raw `list` of every symbol-level call/import edge rather than a deduplicated `set` of importing files. `tests/urlpatterns_reverse/tests.py` had `74` edges into `django/urls/resolvers.py`, multiplying its importer boost `74×` (`>110 pts`) and overriding exact test suites. |
| **RC-2** | **Plural/singular test-suite gate bug** | Test discovery | `DEV_01` (`"plus handler tests"` → `tests/handlers/tests.py`) | The test-scoring block was gated on `if is_test and non_generic:` where `non_generic` required exact token intersection; `"handler"` (singular) vs `"handlers"` (plural) left `non_generic=[]`, preventing `tests/handlers/tests.py` from ever entering `exact_test_suite`. |
| **RC-3** | **Dotted symbol decomposition leak** | Query understanding & symbol resolution | `DEV_01` (`StaticFilesHandlerMixin.load_middleware`), `VAL_01` (`get_response_async`), `DEV_06` (`full_clean`/`save`/`clean`), `VAL_06` (`Serializer`/`serialize` → `migrations/serializer.py`, `writer.py`, `xml_serializer.py`, `MRR=0.5`) | `_extract_query_signals` split `Owner.member` (`BaseHandler.load_middleware`, `base.Serializer`, `json.Serializer`) and broadcast bare `member` globally even when `Owner.member` already resolved cleanly in `qname_to_files`. |
| **RC-4** | **Case-insensitive class-to-method collision** | Symbol extraction & matching | `DEV_02` (`QuerySet` matching `django/contrib/admin/filters.py::ListFilter.queryset`) | Lowercasing CamelCase class queries (`QuerySet` → `queryset`) allowed unrelated lowercase methods to match with full symbol weight. |
| **RC-5** | **Clause-bound & directory-token broadcast leak** | Query understanding & lexical matching | `DEV_07` (`check_password in django/contrib/auth/hashers.py` leaking to `base_user.py`, `models.py`; `auth` dir segment pulling `templatetags/auth.py`) | Symbols explicitly scoped via `"S in path/to/file.py"` were still broadcast globally across all 2,989 files, and directory segments that only appeared inside explicit file paths triggered unrelated `stem:<dir>` hits. |
| **RC-6** | **Ambiguous multi-definition symbol without graph disambiguation** | Dependency graph & candidate reranking | `VAL_04` (`FileField` matching both `django/db/models/fields/files.py` and disconnected `django/forms/fields.py`); `VAL_06` (`contrib/postgres/serializers.py`) | Any symbol with `df <= 2` received an unconditional `unique_symbol` cutoff bypass regardless of whether one definition imported the primary anchor package (`django/core/files/storage`) while the other had zero graph/package affinity or sat inside an unrequested extension (`postgres`, `gis`, `jinja2`, `xml`). |
| **RC-7** | **Colliding test-basename cardinality inflation** | Final context selection | `VAL_03` (`test_security` selecting both `tests/middleware/test_security.py` and `tests/check_framework/test_security.py`) | `max_tests` counted the number of *matching files* (`len(explicit_tests) == 2`) instead of the number of *distinct explicitly requested test targets* (`len({"test_security"}) == 1`). |

---

## 2. Classification by Origin

- **Query understanding (RC-3, RC-5, RC-7):** 3 of 7 root causes.
- **Symbol extraction & resolution (RC-3, RC-4):** 2 of 7 root causes.
- **Dependency graph & framework relationships (RC-1, RC-6):** 2 of 7 root causes.
- **Test discovery & selection (RC-1, RC-2, RC-7):** 3 of 7 root causes.
- **Threshold tuning:** **0 of 7** — every single defect was structural and resolved with general, repository-agnostic algorithms.
