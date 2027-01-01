# 02 — Retrieval Miss Forensics (GraphLox 0.3.1)

**Date:** 2026-12-31  
**Machine-Readable Evidence:** [retrieval_miss_analysis.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/032/retrieval_miss_analysis.json)

---

## 1. Complete Missed-File Audit (All 7 Misses Across 37 Expected Files in 0.3.1)

| Task ID | Missed Expected File | Indexed? | Symbols in File | Root Cause Verified |
|---|---|---|---:|---|
| `T1_feature_flow` | `django/core/handlers/wsgi.py` | **Yes** | 19 | Acronym-prefixed `WSGIHandler` was ignored by CamelCase regex. |
| `T1_feature_flow` | `tests/handlers/tests.py` | **Yes** | 51 | Crowded out of top-7 cutoff by production files. |
| `T3_bug_investigation` | `tests/csrf_tests/tests.py` | **Yes** | 119 | Crowded out of top-7 cutoff by production files. |
| `T4_change_impact` | `tests/sessions_tests/tests.py` | **Yes** | 161 | Crowded out of top-7 cutoff by production files. |
| `T5_api_route_tracing` | `django/urls/resolvers.py` | **Yes** | 63 | Acronym-prefixed `URLResolver` was ignored by CamelCase regex. |
| `T5_api_route_tracing` | `tests/urlpatterns/tests.py` | **Yes** | 51 | Crowded out of top-7 cutoff by production files. |
| `T8_config_investigation` | `tests/settings_tests/tests.py` | **Yes** | 91 | Crowded out of top-7 cutoff by production files. |

## 2. Key Forensic Conclusion

**100% (`7/7`) of missed files were indexed and rich in symbols (`19–161` symbols each).** Zero misses were caused by indexing failure, budget truncation, or deduplication. Every single miss traced to two exact retrieval defects:
1. **Acronym-prefixed CamelCase regex blind spot** (`2/7` misses: `WSGIHandler`, `URLResolver`).
2. **No reserved test-suite anchor slots** (`5/7` misses: `tests/<suite>/tests.py`).
