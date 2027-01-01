# 04 — Failure, Fault-Injection & Recovery Testing (GraphLox 0.3.9)

**Source Data:** [failure_recovery_audit.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/039/failure_recovery_audit.json)  
**Result:** **`12 / 12` scenarios PASSED** (`0` silent data corruptions).

---

## 1. 12-Scenario Chaos & Recovery Matrix

| # | Scenario | Status | Verified Behavior |
|---|---|---|---|
| 1 | `1_interrupted_indexing` | **PASS** | `detected_status_before=corrupted, recovered_files=10` |
| 2 | `2_corrupt_graph_db` | **PASS** | `corrupted_detected_in_summary=True, doctor_flagged_unhealthy=True, retrieval_behavior=DatabaseError: file is not a database, full_rebuild_recovered=Tr` |
| 3 | `3_sqlite_wal_recovery` | **PASS** | `fresh_content_loaded=True, telemetry_persisted_count=2` |
| 4 | `4_deleted_files` | **PASS** | `deleted_recorded=['worker/retry.go'], cache_invalidated=True` |
| 5 | `5_renamed_files` | **PASS** | `renamed_files=[['worker/retry.go', 'worker/backoff_v2.go']], added=[], deleted=[]` |
| 6 | `6_concurrent_retrieval` | **PASS** | `calls=32, errors=[]` |
| 7 | `7_concurrent_indexing` | **PASS** | `same_service_errors=[], multi_instance_errors=[], post_integrity_ok=True` |
| 8 | `8_cache_invalidation` | **PASS** | `` |
| 9 | `9_process_restart` | **PASS** | `codes=[0, 0, 0]` |
| 10 | `10_malformed_mcp_requests` | **PASS** | `cases_tested=7` |
| 11 | `11_large_responses` | **PASS** | `source_lines=10003, response_tokens=432, secret_scrubbed=True` |
| 12 | `12_permission_errors` | **PASS** | `index_status=success, files_indexed=10, error=None` |

## 2. Production Bug Found & Fixed During Chaos Testing

- **Caught on Initial Run (`5_renamed_files`):** When a file was renamed with identical SHA-256 content, `IncrementalSyncEngine` accurately recorded it in `sync_res.renamed_files`, but `GraphLoxProductService.index_repository()` did not check `sync_res.renamed_files` for adaptive cache eviction or include `renamed_files` in its JSON response.
- **Fixed in 0.3.9:** Updated [service.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/service.py) to expose `renamed_files` and invalidate adaptive caches on pure renames; re-tested `12/12` PASS and locked with regression test `test_renamed_file_reported_and_invalidates_adaptive_cache`.
