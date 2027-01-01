# 03 — MCP Tool Schema Optimization

**Date:** 2026-12-31  
**Modified File:** [mcp_server.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/mcp_server.py)  
**Machine-Readable Evidence:** [token_comparison.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/031/token_comparison.json)

---

## 1. Schema Overhead Diagnosed in Live Experiment

In `live-claude-ab`, registering 5 verbose GraphLox MCP tools + system addon added **`+1,029` actual Claude input tokens on Turn 1** (`2,063–2,143` vs `1,034–1,114`), compounding to `7,200–8,232` extra input tokens across 7–8 uncached turns.

## 2. Implemented 0.3.1 Schema Improvements

1. **Concise descriptions across all 10 tools** (zero capability removal, 100% parameter & backward compatibility preserved).
2. **Optional `tool_profile="compact"` (`5` core tools)** alongside default `tool_profile="full"` (`10` tools):
   - Primary tool: `get_task_context`
   - Specialized tools: `search_code_graph`, `get_dependencies`, `get_symbol_details`, `get_related_files`

## 3. Verified Before vs After Schema Measurements

| Schema Configuration | Chars | Est. Tokens / Turn | Reduction vs 0.3 Full (10 tools) |
|---|---:|---:|---:|
| GraphLox 0.3 — Full 10 tools | `5,218` | `1,304` | `0.00%` |
| GraphLox 0.3 — 5 core tools (unoptimized) | `2,986` | `746` | `−42.79%` |
| **GraphLox 0.3.1 — Full 10 tools (lean)** | **`3,313`** | **`828`** | **`−36.51%`** |
| **GraphLox 0.3.1 — Compact 5-tool profile** | **`1,889`** | **`472`** | **`−63.80%`** *(−36.74% vs 0.3 5-core)* |
