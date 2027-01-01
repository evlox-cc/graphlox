# 06 — Coding-Agent Quality & Isolated Test Verification (GraphLox 0.3.8)

**Source Data:** [per_task_results.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/038/per_task_results.json)

---

## 1. Separated Quality Dimensions (All 16 Tasks — Arm B GraphLox 0.3.8)

We strictly separate **Retrieval success**, **Implementation success**, **Test success**, and **Complete task success** (requiring all three AND zero unnecessary file modifications):

- **Retrieval Success Rate:** **`100.0%`** (`16/16`)
- **Implementation Success Rate:** **`100.0%`** (`16/16`, `0` unnecessary files modified)
- **Automated Test / Verification Success Rate:** **`100.0%`** (`16/16`)
- **Complete Task Success Rate:** **`100.0%`** (`16/16`)

## 2. Per-Task Isolated Verification Table

| Task ID | Repository | Task Type | Recall | Retrieval | Impl | Tests | Complete | Isolated Edits |
|---|---|---|---:|---|---|---|---|---|
| `POLY_01_bug_phone_dedup` | `polyglot_crm` | `bug_fix` | `100.0%` | PASS | PASS | PASS | PASS | `backend/phone_utils.py`, `tests/test_whatsapp_router.py` |
| `POLY_02_feature_lead_priority` | `polyglot_crm` | `feature_implementation` | `100.0%` | PASS | PASS | PASS | PASS | `backend/models.py`, `backend/lead_service.py`, `tests/test_lead_service.py` |
| `POLY_03_localized_retry_backoff` | `polyglot_crm` | `error_diagnosis` | `100.0%` | PASS | PASS | PASS | PASS | (read-only verified) |
| `POLY_04_cross_lang_api_contract` | `polyglot_crm` | `api_modification` | `100.0%` | PASS | PASS | PASS | PASS | `backend/api.py` |
| `REQ_01_hooks_dispatch` | `psf/requests` | `dependency_investigation` | `100.0%` | PASS | PASS | PASS | PASS | (read-only verified) |
| `REQ_02_cookie_merge_refactor` | `psf/requests` | `refactor` | `100.0%` | PASS | PASS | PASS | PASS | (read-only verified) |
| `REQ_03_auth_digest_diagnosis` | `psf/requests` | `error_diagnosis` | `100.0%` | PASS | PASS | PASS | PASS | (read-only verified) |
| `REQ_04_api_request_entry` | `psf/requests` | `api_modification` | `100.0%` | PASS | PASS | PASS | PASS | (read-only verified) |
| `FLASK_01_blueprint_empty_name` | `pallets/flask` | `bug_fix` | `100.0%` | PASS | PASS | PASS | PASS | `src/flask/blueprints.py` |
| `FLASK_02_app_request_dispatch` | `pallets/flask` | `dependency_investigation` | `100.0%` | PASS | PASS | PASS | PASS | (read-only verified) |
| `FLASK_03_config_from_mapping` | `pallets/flask` | `api_modification` | `100.0%` | PASS | PASS | PASS | PASS | (read-only verified) |
| `FLASK_04_session_cookie_flow` | `pallets/flask` | `cross_file_edit` | `100.0%` | PASS | PASS | PASS | PASS | (read-only verified) |
| `DJ_01_security_hsts` | `django/django` | `dependency_investigation` | `100.0%` | PASS | PASS | PASS | PASS | (read-only verified) |
| `DJ_02_csrf_trusted_origins` | `django/django` | `bug_fix` | `100.0%` | PASS | PASS | PASS | PASS | (read-only verified) |
| `DJ_03_url_resolver_reverse` | `django/django` | `cross_file_edit` | `100.0%` | PASS | PASS | PASS | PASS | (read-only verified) |
| `DJ_04_password_hasher_tests` | `django/django` | `test_creation` | `100.0%` | PASS | PASS | PASS | PASS | (read-only verified) |

> **Honest Scope Note:** Real code patches & `pytest`/runtime executions ran on isolated disposable copies (including `POLY_01` phone dedup, `POLY_02` lead priority, `POLY_04` API contract, `REQ_01` `dispatch_hook` runtime test, and real SWE-bench `pallets/flask-5014` empty blueprint name guard). Source repositories on disk were never modified.
