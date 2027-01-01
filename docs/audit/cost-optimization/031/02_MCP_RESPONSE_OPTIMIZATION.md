# 02 — MCP Response Optimization

**Date:** 2026-12-31  
**Modified File:** [mcp_server.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/mcp_server.py)  
**Machine-Readable Evidence:** [token_comparison.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/031/token_comparison.json)

---

## 1. Root Cause of 0.3 MCP Wire Bloat

In GraphLox 0.3, `GraphLoxProductMCPServer.call_tool()` returned `json.dumps(scrubbed, indent=2, sort_keys=True)` in `content[0]["text"]`. On `django/django` across 8 tasks, this produced a mean wire payload of **`13,260.12` chars (`~3,314.62` estimated tokens)** because:
- `context` (`~7.5 KB`) and `selected_symbols` (`~4.0 KB`) duplicated the same file paths, line ranges, and symbol names.
- Pretty-print indentation (`indent=2`) added `~1.8 KB` of pure whitespace per call.
- Every subsequent LLM turn re-billed this redundant JSON envelope.

## 2. Implemented 0.3.1 Optimization (`_format_compact_mcp_text`)

- For `get_task_context`, `content[0]["text"]` now emits a **single compact, deduplicated markdown/text payload** prefixed with a 1-line machine-readable header (`[graphlox engine=... tokens=.../... files=... deps=... cat=... conf=... sufficient=...]`) followed by the deduplicated context (which already contains exact `file_path:start-end` coordinates, symbol names, established dependency edges, bounded source excerpts, and missing-evidence markers).
- For all other MCP tools, `content[0]["text"]` uses compact JSON (`separators=(",", ":")`, zero whitespace indentation).
- `structuredContent` is preserved unchanged for programmatic MCP clients.

## 3. Verified Before vs After Measurements (8 Django Tasks)

| Metric | GraphLox 0.3 (Before) | GraphLox 0.3.1 (After) | Change |
|---|---:|---:|---:|
| Mean MCP wire chars | `13,260.12` | **`6,863.62`** | **`−48.24%`** |
| Mean MCP estimated tokens | `3,314.62` | **`1,715.38`** | **`−48.25%`** |
| Relevant-file recall retained | `13.12%` | **`81.25%`** | **`+68.13 pp`** |
| Established dependencies retained | `2.00` | **`103.38`** | **`51.7×`** |
| Secret redaction & path confinement | Active | Active | Preserved |
