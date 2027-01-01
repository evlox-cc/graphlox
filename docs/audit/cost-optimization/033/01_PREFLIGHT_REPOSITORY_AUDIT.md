# 01 — Preflight Repository & Version Audit

**Date:** 2026-12-31  
**Repository:** `/Users/asifrec/Desktop/graphlox`  
**Branch / HEAD:** `main` @ `2cb22b18fea9f5968a0defad5252b28b0be4284e`  
**Paid API Calls Executed:** `0` (`\$0.00`)

---

## 1. Version & Working-Tree Integrity

- **Installed & source package version:** `0.2.0` (`pyproject.toml`, `graphlox.__version__`, and `PRODUCT_VERSION` are 100% consistent — public `0.2.0` release preserved).
- **0.3.2 development changes (uncommitted, product layer only):**
  - `src/graphlox/studio_product/adaptive_context.py` *(new)*
  - `src/graphlox/studio_product/mcp_server.py`
  - `src/graphlox/studio_product/service.py`
  - `src/graphlox/studio_product/telemetry.py`
  - `src/graphlox/studio_product/local_api.py`
  - `src/graphlox/studio_product/studio_ui/index.html`
  - `tests/unit/product/test_studio_product.py`
- **Frozen research protection:** Zero edits to `src/graphlox/adco_v121/`, `src/graphlox/adco/`, or `/Users/asifrec/Desktop/graphlox-research/`.
- **0.3.2 artifacts verified:** `17` markdown reports + `13` JSON files in `docs/audit/cost-optimization/032/`; `225/225` unit tests passed (`regression_results.json`).

## 2. Discrepancy Check (Implementation vs 0.3.2 Claims)

- **Confirmed:** Compact MCP wire text, `tool_profile="compact"` (`5` tools, `416` tiktoken tokens), acronym-aware CamelCase + IDF + test-slot retrieval (`91.88%` Dev / `88.54%` Held-Out recall on `django/django`), `32×` faster warm cache (`38.9 ms`), and idempotent `request_id` cost accounting are all genuinely present in source and verified by tests.
- **Discrepancy flagged:** `PRICING_SNAPSHOTS` in `adaptive_context.py` still carries `claude-sonnet-4-5` dated `2026-12-30` (marked historical/deprecated in `pricing_config.json`), and live Claude API savings / live Anthropic `cache_read_input_tokens` remain **unproven** until an authorized paid run executes.
