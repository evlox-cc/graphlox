# 16 — Implementation Changelog (GraphLox 0.3.2)

**Date:** 2026-12-31  
**Modified Files (3 files only; zero frozen research edits):**

1. [adaptive_context.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/adaptive_context.py)
   - Fixed acronym-prefixed CamelCase symbol extraction (`WSGIHandler`, `URLResolver`, `SQLCompiler`, `ASGIHandler`, `HttpRequest`).
   - Added `_get_graph_index()` pre-indexed `O(1)` symbol/file/edge lookup cache keyed by `graph_mtime_ns`.
   - Added `try_get_cached()` fast pre-retrieval cache validator and `bypass_cache` flag for fallback calls.
   - Added directory-prefix matching, anchor-importer test boosting, and dedicated test-suite anchor slots (up to 2 test slots + 6 production slots).
2. [service.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/service.py)
   - Checked `try_get_cached()` before calling `_engine.context()` (`32×` faster warm latency: `1,246.9 ms → 38.9 ms`).
   - Skipped redundant `_engine.context()` when graph-grounded retrieval already finds `≥2` anchors; used `bypass_cache=True` on `<2`-anchor fallback.
3. [test_studio_product.py](file:///Users/asifrec/Desktop/graphlox/tests/unit/product/test_studio_product.py)
   - Added `test_v032_acronym_symbols_fast_warm_cache_and_test_anchor_preservation` (`225/225` unit tests passing).
