# 12 — Regression, Security & Compatibility Report

**Date:** 2026-12-31  
**Machine-Readable Evidence:** [regression_results.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/032/regression_results.json)

---

## 1. Automated Test Suite Results

- **Command:** `.venv/bin/pytest tests/unit/ -q --tb=short`
- **Result:** **`225 / 225 passed`, `0` failed, `0` errors**.
- **Bug Caught & Fixed by Regression Suite:** During initial 0.3.2 testing, 3 tests caught a subtle fallback-cache interaction where `service.py` re-entered `optimize()` on small repos (`< 2` anchors) and hit the cache entry it had just written 1 ms earlier. Adding `bypass_cache=True` on the fallback call fixed all 3 tests cleanly.
- **New 0.3.2 Regression Test (`test_v032_acronym_symbols_fast_warm_cache_and_test_anchor_preservation`):** Verifies acronym-prefixed CamelCase extraction (`WSGIHandler`, `URLResolver`, `SQLCompiler`, `ASGIHandler`, `HttpRequest`), fast warm-cache bypass (`< 50 ms`), and test-file anchor preservation.

## 2. Security, Privacy & Packaging Verification

- Secret redaction (`redact_secrets`) active on all file spans and MCP payloads (`PASS`).
- Path traversal confinement enforced on all file reads and SHA-256 checks (`PASS`).
- Public version `0.2.0` unchanged; `test_product_version_consistency` passed; zero edits to `graphlox-research` or frozen ADCO algorithms (`PASS`).
