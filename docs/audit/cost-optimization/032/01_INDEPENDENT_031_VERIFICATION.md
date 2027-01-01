# 01 — Independent Verification of GraphLox 0.3.1

**Date:** 2026-12-31  
**Repository:** `/Users/asifrec/Desktop/graphlox` (`main`, HEAD `2cb22b1`, public version `0.2.0` preserved)  
**Machine-Readable Evidence:** [independent_verification.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/032/independent_verification.json), [schema_comparison.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/032/schema_comparison.json)

---

## 1. Confirmed Findings (Verified Directly in Source & Runtime)

1. **Compact MCP wire format active:** `_format_compact_mcp_text()` in `mcp_server.py` is invoked on every `tools/call` and cuts `get_task_context` wire payloads from `13,260` chars to `~6,864` chars while preserving `structuredContent`.
2. **Compact 5-tool MCP profile active:** `GraphLoxProductMCPServer(svc, tool_profile="compact")` exposes the 5 core tools (`1,889` chars) while preserving backward-compatible `tool_profile="full"` (`10` tools, `3,313` chars).
3. **Idempotent `request_id` cost accounting active:** Duplicate `request_id` posts return the same `usage_id` and do not double-count tokens or USD.
4. **Missing usage represented as `None`/`Unavailable`:** Never fabricated as `0`.
5. **All 0.3.1 regression tests reproduced (`224/224`, expanded to `225/225` in 0.3.2).**

## 2. Discrepancies & Weaknesses Uncovered by Independent Audit

| Issue | What 0.3.1 Reported | Independent Finding | Fixed in 0.3.2? |
|---|---|---|---|
| **Rough token estimator** | `chars // 4` (`828` full / `472` compact schema) | Real `TiktokenTokenizer` (`cl100k_base`) measures **`714` full / `416` compact / `117` primary-only** tokens. | **Yes** — all 0.3.2 measurements use `TiktokenTokenizer`. |
| **Acronym-prefixed CamelCase regex bug** | Not detected in 0.3.1 | `\b[A-Z][a-z0-9]+[A-Z]...` failed to extract `WSGIHandler`, `URLResolver`, `SQLCompiler`, `ASGIHandler`. | **Yes** — fixed in `_extract_query_signals()`. |
| **Test-file eviction in top-7 cutoff** | Noted `81.25%` recall without isolating cause | **5 of 7 missed files** were `tests/<suite>/tests.py` crowded out by production symbol hits. | **Yes** — dedicated test-suite anchor slots + importer boost. |
| **Slow warm-cache path (`1,247 ms`)** | Reported warm reuse `8/8` | `service.py` called `_engine.context()` *before* checking optimizer cache! | **Yes** — pre-retrieval `try_get_cached()` cut warm latency **`32×`** (`1,247 ms → 38.9 ms`). |
| **Live API savings & caching** | Offline only | Still unverified live (`0` paid API calls). | Deferred to approved paid validation plan. |
