# 07 — MCP Payload Validation

**Date:** 2026-12-31  
**Machine-Readable Evidence:** [mcp_payload_comparison.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/032/mcp_payload_comparison.json)

---

## 1. Exact Wire Payload Comparison

| Version | Mean Chars | Mean Real Tiktoken Tokens | Change vs 0.3 | Information Retained |
|---|---:|---:|---:|---|
| GraphLox 0.3 (`indent=2` duplicated JSON) | `13,260.1` | `~3,315` | `0.0%` | `13.12%` recall, `2.0` deps |
| GraphLox 0.3.1 (compact wire, 8 Dev tasks) | `6,863.6` | `~1,715` | `−48.24%` | `81.25%` recall, `103.4` deps |
| **GraphLox 0.3.2 (Dev 8 / All 24 tasks)** | **`7,014.9` / `7,068.7`** | **`1,704.6` / `1,712.2`** | **`−47.10%`** | **`91.88%` Dev / `88.54%` Held-Out recall, `208.0` deps** |

Every response preserves exact file paths, line ranges, symbol names, established dependency edges, confidence level, and missing-context indicators, while removing pretty-print indentation, duplicate `selected_symbols` JSON arrays, and unrequested boilerplate.
