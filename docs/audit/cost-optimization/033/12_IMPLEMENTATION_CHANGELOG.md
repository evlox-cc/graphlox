# 12 — Implementation Changelog (GraphLox 0.3.3)

**Date:** 2026-12-31  
**Modified Product Files (5 source/UI files + 1 new security/concurrency test suite; zero frozen research edits):**

1. [security_util.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/security_util.py)
   - Enforced symlink resolution inside `repo_root` for BOTH relative and absolute paths in `validate_repo_relative_path()`.
   - Added Anthropic (`sk-ant-`), OpenRouter (`sk-or-v1-`), and `Bearer` token redaction patterns.
2. [mcp_server.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/mcp_server.py)
   - Delegated `_validate_rel_path()` to `validate_repo_relative_path()` closing the MCP relative symlink escape gap.
3. [adaptive_context.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/adaptive_context.py)
   - Added adaptive relative score-gap precision pruning (`prod_cutoff`, `test_cutoff`), Importer-IDF test boosting, primary `tests/<suite>/tests.py` + singular/plural directory matching, and balanced `dir_prefix` weight (`8.5 → 5.0`).
4. [service.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/service.py)
   - Added `graph_mtime_ns`-keyed `_summary_mtime_cache` cutting Django cold P50 latency `3.5×` (`926.4 ms → 262.0 ms`).
5. [index.html](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/studio_ui/index.html) & [test_v033_security_and_performance.py](file:///Users/asifrec/Desktop/graphlox/tests/unit/product/test_v033_security_and_performance.py)
   - Upgraded Studio `AI Cost Optimization` financial vs non-financial transparency badges; added symlink, API-key redaction, and 6-thread concurrency regression tests (`233/233` passing).
