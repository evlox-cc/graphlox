# 07 — Security & Automated Regression Report (0.3.4)

**Date:** 2026-12-31  
**Command:** `.venv/bin/pytest tests/unit/ -q --tb=short`

---

## 1. Full Test Suite Results

- **Total Tests Executed:** **`234`**
- **Passed:** **`234 / 234 (100.0%)`**
- **Failed / Errors:** **`0`**
- **New 0.3.4 Test Added (`tests/unit/product/test_v033_security_and_performance.py`):**
  - `test_v034_intent_driven_test_exclusion_and_vendored_attenuation`: verifies that non-test queries exclude `tests/test_router.py` and `app/vendor/third/router.py`, while explicit test queries reliably retrieve both `app/router.py` and `tests/test_router.py`.

## 2. Preserved Security & Safety Guarantees

- Relative & absolute symlink escapes rejected in both `security_util.py` and `mcp_server.py` (`PASS`).
- LLM API keys (`sk-ant-`, `sk-or-v1-`), `Bearer` tokens, GitHub PATs, and URL credentials redacted (`PASS`).
- 6-thread concurrent retrieval + SQLite WAL telemetry safety (`PASS`).
- Live Claude validation runner remains locked (`LIVE_EXECUTION_LOCKED = True`, `0` paid API calls, `PASS`).
- Zero edits to `graphlox-research`, frozen ADCO algorithms, or public version `0.2.0` (`PASS`).
