# 07 — Security & Automated Regression Verification (0.3.5)

**Date:** 2026-12-31  
**Command:** `.venv/bin/pytest tests/unit/ -q --tb=short`

---

## 1. Automated Suite Summary

- **Total Tests Executed:** **`235`**
- **Passed:** **`235 / 235 (100.0%)`**
- **Failed / Errors:** **`0`**
- **New 0.3.5 Regression Test (`tests/unit/product/test_v033_security_and_performance.py`):**
  - `test_v035_test_fixture_attenuation_and_exact_path_basename_isolation`: locks in test-fixture helper attenuation (`tests/fixtures/compiler.py` excluded) and exact-path basename isolation (`other/compiler.py` excluded when `core/sql/compiler.py` is explicitly referenced).
- **Security Guarantees Preserved:** Relative/absolute symlink escape protection (`security_util.py` + `mcp_server.py`), LLM API key & Bearer token redaction, 6-thread SQLite WAL concurrency safety, and `LIVE_EXECUTION_LOCKED = True` (`0` paid API calls).
