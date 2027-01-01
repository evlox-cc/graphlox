# 12 — Expanded Multi-Repository Benchmark Results (GraphLox 0.3.8)

**Source Data:** [per_repository_results.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/038/per_repository_results.json), [per_task_results.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/038/per_task_results.json)

---

## 1. Per-Task Breakdown Across All 16 Tasks (4 Repositories)

| Task ID | Repository | 0.3.8 Strategy (Profile) | Arm A Raw In | 0.3.7 Raw In | Arm B 0.3.8 Raw In (vs A) | Tool Calls (A → B) | Arm C Cache Read (Sim) |
|---|---|---|---:|---:|---:|---:|---:|
| `POLY_01_bug_phone_dedup` | `polyglot_crm` | `graphlox_minimal_mcp` (`minimal`) | `1681` | `3884` | **`1493`** (`-11.2%`) | `7` → **`1`** | `0` |
| `POLY_02_feature_lead_priority` | `polyglot_crm` | `graphlox_minimal_mcp` (`minimal`) | `1804` | `3856` | **`1477`** (`-18.1%`) | `7` → **`1`** | `0` |
| `POLY_03_localized_retry_backoff` | `polyglot_crm` | `direct_path_resolution` (`none`) | `1297` | `2648` | **`486`** (`-62.5%`) | `5` → **`1`** | `0` |
| `POLY_04_cross_lang_api_contract` | `polyglot_crm` | `graphlox_minimal_mcp` (`minimal`) | `1718` | `3538` | **`1307`** (`-23.9%`) | `7` → **`1`** | `0` |
| `REQ_01_hooks_dispatch` | `psf/requests` | `graphlox_minimal_mcp` (`minimal`) | `6738` | `3700` | **`1317`** (`-80.5%`) | `7` → **`1`** | `0` |
| `REQ_02_cookie_merge_refactor` | `psf/requests` | `graphlox_minimal_mcp` (`minimal`) | `8191` | `5332` | **`4156`** (`-49.3%`) | `6` → **`2`** | `1463` |
| `REQ_03_auth_digest_diagnosis` | `psf/requests` | `hybrid_retrieval` (`compact`) | `8364` | `5042` | **`5042`** (`-39.7%`) | `6` → **`2`** | `1678` |
| `REQ_04_api_request_entry` | `psf/requests` | `graphlox_minimal_mcp` (`minimal`) | `7787` | `5741` | **`4565`** (`-41.4%`) | `7` → **`2`** | `1617` |
| `FLASK_01_blueprint_empty_name` | `pallets/flask` | `graphlox_minimal_mcp` (`minimal`) | `10800` | `5863` | **`1899`** (`-82.4%`) | `6` → **`1`** | `0` |
| `FLASK_02_app_request_dispatch` | `pallets/flask` | `graphlox_minimal_mcp` (`minimal`) | `10105` | `5928` | **`4752`** (`-53.0%`) | `7` → **`2`** | `1675` |
| `FLASK_03_config_from_mapping` | `pallets/flask` | `graphlox_minimal_mcp` (`minimal`) | `9871` | `5090` | **`1553`** (`-84.3%`) | `6` → **`1`** | `0` |
| `FLASK_04_session_cookie_flow` | `pallets/flask` | `graphlox_minimal_mcp` (`minimal`) | `11658` | `6049` | **`4873`** (`-58.2%`) | `7` → **`2`** | `1712` |
| `DJ_01_security_hsts` | `django/django` | `hybrid_retrieval` (`minimal`) | `9044` | `4913` | **`3745`** (`-58.6%`) | `7` → **`2`** | `1470` |
| `DJ_02_csrf_trusted_origins` | `django/django` | `hybrid_retrieval` (`minimal`) | `9868` | `5416` | **`1679`** (`-83.0%`) | `7` → **`1`** | `0` |
| `DJ_03_url_resolver_reverse` | `django/django` | `hybrid_retrieval` (`minimal`) | `6924` | `5927` | **`4759`** (`-31.3%`) | `7` → **`2`** | `1750` |
| `DJ_04_password_hasher_tests` | `django/django` | `hybrid_retrieval` (`minimal`) | `7209` | `4873` | **`1498`** (`-79.2%`) | `6` → **`1`** | `0` |

## 2. Highlights Across All 4 Repositories

- **16 / 16 individual tasks** achieved negative raw input token delta under GraphLox 0.3.8 Arm B vs Baseline Arm A (including **4 / 4** tasks on tiny `polyglot_crm`!).
- Mean raw input tokens across all 16 tasks dropped from **`7066.2`** (Arm A) and **`4862.5`** (0.3.7) to **`2787.6`** (`-60.55%` vs A, `-42.67%` vs 0.3.7).
