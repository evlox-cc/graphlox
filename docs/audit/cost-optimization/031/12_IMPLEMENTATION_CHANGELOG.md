# 12 — GraphLox 0.3.1 Implementation Changelog

**Date:** 2026-12-31  
**Modified Product Files (5 source/test files; zero frozen research edits):**

1. [adaptive_context.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/adaptive_context.py)
   - Updated `PRICING_SNAPSHOTS` with verified `2026-12-31` `claude.com` rates (`claude-sonnet-5-6` cache read `0.10/1M`, added `claude-haiku-5-5` & `claude-opus-5-6`).
   - Added `classify_task_category()` (8 categories) and IDF-weighted `_retrieve_graph_grounded()` (explicit paths, exact stems, symbols, 1-hop graph dependencies, config/test routing, sufficiency & missing-evidence reporting).
   - Added recall guardrail & per-snippet body line caps to `format_cache_friendly_context()` (eliminating `minimal` mode recall collapse).
   - Separated retrieval cache, symbol-span cache, and repo-stable prefix cache (`cache_stats()`).
   - Added `build_anthropic_cached_payload()` with 3 `cache_control: {"type": "ephemeral"}` breakpoints and `1,024`-token eligibility check.
2. [mcp_server.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/mcp_server.py)
   - Added `_format_compact_mcp_text()` eliminating indented-JSON and duplicated-context bloat (`−48.25%` MCP wire size).
   - Tightened all 10 tool schemas (`−36.51%`) and added `tool_profile="compact"` (`5` core tools, `−63.80%` schema size).
3. [service.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/service.py)
   - Passed live graph object and `repo_file_count` into `AdaptiveContextOptimizer.optimize()`, surfaced `task_category`, `confidence`, `sufficient_to_proceed`, `missing_evidence`, and forwarded `request_id` to `record_provider_usage()`.
4. [telemetry.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/telemetry.py)
   - Added idempotent `request_id` deduplication in `record_provider_usage()` and 8-decimal USD precision.
5. [index.html](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/studio_ui/index.html) & [test_studio_product.py](file:///Users/asifrec/Desktop/graphlox/tests/unit/product/test_studio_product.py)
   - Updated `AI Cost Optimization` view with Cache W/R & Cost/Task; added 0.3.1 regression test suite (`224/224` passing).
