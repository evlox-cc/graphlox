# 04 — Mocked API Test Results (Phase 033.1)

**Date:** 2026-12-31  
**Test File:** [test_live_validation_harness.py](file:///Users/asifrec/Desktop/graphlox/tests/unit/product/test_live_validation_harness.py)  
**Network / Paid Calls:** `0` (100% injected mock `http_post`)

---

## 1. Test Execution Summary

| Test Function | Scenarios Verified | Status |
|---|---|---|
| `test_01_all_three_arms_completion_and_bc_parity` | All 3 arms (`A`, `B`, `C`) complete cleanly; Turn-1 cache write (`1,400`) & Turn-2 cache read (`1,400`) in Arm C; strict B vs C parity except `cache_control`; full 4-message transcript capture | **PASS** |
| `test_02_provider_http_error_zero_retries_and_charged_error_accounting` | HTTP 500 triggers zero retries (`calls == 1`), logs error, accounts for billed error usage (`\$0.002`), releases reservation (`reserved == 0.0`) | **PASS** |
| `test_03_malformed_and_missing_usage_rejected_safely` | Missing `output_tokens` triggers `MalformedUsageError`, aborts safely, logs `usage_malformed: True` | **PASS** |
| `test_04_budget_exhaustion_concurrent_protection_dedup_and_recovery` | Two-thread concurrent reservation race (`1` allowed, `1` blocked), duplicate `request_id` ignored, new ledger instance recovers exact prior spend and blocks over-cap request | **PASS** |
| `test_05_incomplete_max_tokens_zero_mcp_attribution_and_live_lock` | `stop_reason == "max_tokens"` classified as `incomplete_max_tokens`; `0` MCP calls sets `graphlox_attributed = False`; `--execute` blocked by missing approval flag, missing budget cap, and `LIVE_EXECUTION_LOCKED = True` | **PASS** |

- **Full Offline Suite:** **`230 / 230` unit tests passed** (`0` failures, `0` errors).
- **Preflight Verification:** `run_live_claude_032_validation.py --preflight-only` exited `0` (`PREFLIGHT_OK`, `0` paid API calls, `Live Execution Lock: True`).
