# 10 — Regression, Security & Compatibility Report

**Date:** 2026-12-31  
**Command:** `.venv/bin/pytest tests/unit/ -q --tb=short`

---

## 1. Full Test Suite Results

- **Total Tests Executed:** **`224`**
- **Passed:** **`224 / 224 (100%)`**
- **Failed / Errors:** **`0`**
- **Duration:** `~20 s`
- **New 0.3.1 Tests Added (`tests/unit/product/test_studio_product.py`):**
  - `test_v031_compact_mcp_schemas_prompt_caching_and_idempotent_usage`: verifies 10-tool vs 5-tool compact profiles, compact wire text vs pretty-printed JSON, 8-category task classification, Anthropic prompt-caching payload breakpoints, idempotent `request_id` deduplication, and cross-task cache isolation.

## 2. Security & Compatibility Verification

| Check | Status | Evidence |
|---|---|---|
| Secret redaction on all source spans | **PASS** | `redact_secrets()` applied in `_read_symbol_span()` and `_scrub_obj()` in `mcp_server.py` |
| Path traversal confinement | **PASS** | `_file_sha256()` & `_read_symbol_span()` enforce `relative_to(self._root)` |
| Backward compatibility (MCP default) | **PASS** | `GraphLoxProductMCPServer(svc)` defaults to `tool_profile="full"` (10 tools) and preserves `structuredContent` |
| Public version & research protection | **PASS** | `pyproject.toml` remains `0.2.0`; `test_product_version_consistency` passed; zero edits to `graphlox-research` or ADCO v1.1/v1.2.1 |
| Paid API calls / pushes / publishes | **0 / None** | Strictly offline |
