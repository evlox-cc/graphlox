# 07 — Cost Accounting & Telemetry Transparency (0.3.3)

**Date:** 2026-12-31  
**Verified Status:** `100%` accounting idempotency, `100%` missing-usage safety, `100%` pricing transparency, `0` paid API calls.

---

## 1. Cost Accounting Invariants Verified

- **Idempotency (`100%`):** Duplicate `request_id` ingestion is deduplicated in both `TelemetryStore.record_provider_usage()` and `ThreadSafeBudgetLedger.settle()` (`test_live_validation_harness.py`, `test_v033_security_and_performance.py`).
- **Missing & malformed usage (`100%`):** Unpriced models return `None`; missing provider tables return `None` (`Unavailable`); malformed live payloads raise `MalformedUsageError` and log `usage_malformed: True`.
- **No false claims:** Local `cache_reused` is strictly separated from provider `cache_read_input_tokens`; local `TiktokenTokenizer` counts are strictly separated from provider `input_tokens`; `LIVE_EXECUTION_LOCKED = True` remains active.
- **Comparison readiness (A / B / C / D):** Fully supported via `experiment_config.json`, `pricing_config.json`, and `run_live_claude_032_validation.py` once explicitly unlocked by the user.
