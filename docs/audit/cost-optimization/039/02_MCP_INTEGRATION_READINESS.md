# 02 — Real MCP Integration Readiness Audit (GraphLox 0.3.9)

**Source Data:** [mcp_integration_audit.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/039/mcp_integration_audit.json)  
**Test Suite:** [test_v039_production_readiness.py](file:///Users/asifrec/Desktop/graphlox/tests/unit/product/test_v039_production_readiness.py)

---

## 1. Real Subprocess STDIO JSON-RPC 2.0 Contract Verification

Executed directly against `.venv/bin/graphlox mcp --root <repo>` over real `stdin`/`stdout`/`stderr` pipes:

| Contract Check | Status |
|---|---|
| CLI `--tool-profile` flag exposed (`full`, `compact`, `minimal`, `adaptive`) + `GRAPHLOX_MCP_TOOL_PROFILE` | **PASS** |
| `initialize` & protocol negotiation (`2025-06-18`, `2025-03-26`, `2024-11-05`) | **PASS** |
| `notifications/initialized` emits zero spurious response | **PASS** |
| `ping` returns empty result object `{}` | **PASS** |
| Turn-1 `tools/call` (`get_task_context`) returns grounded context (`isError=false`) | **PASS** |
| Turn-2 repeat `get_task_context` returns byte-identical context & `cache_reused=true` | **PASS** |
| Unknown tool -> `isError=true` (`code=unknown_tool`) | **PASS** |
| Path traversal (`../../etc/passwd`) -> `isError=true` | **PASS** |
| Unexpected extra parameter (`additionalProperties: false`) -> `isError=true` | **PASS** |
| Malformed JSON -> JSON-RPC `-32700` parse error without crashing server | **PASS** |
| Wrong JSON-RPC version (`1.0`) -> `-32600` invalid request | **PASS** |
| Unknown method -> `-32601` method not found | **PASS** |
| STDIO purity (`stdout` = valid JSON-RPC frames only; logs strictly on `stderr`) | **PASS** |
| Repository `--root` isolation across two distinct repositories | **PASS** |
| Graceful EOF process shutdown (exit code `0`) | **PASS** |

## 2. Profile Matrix Verified via Real CLI Subprocess (Tiny Repo)

| Requested Profile | Resolved Profile | Python API Tools | CLI Subprocess Tools | CLI Exit | Advertised Tools |
|---|---|---:|---:|---:|---|
| `full` | `full` | `10` | `10` | `0` | `index_repository, get_repository_summary, search_code_graph, get_symbol_details, get_dependencies, get_task_context, get_related_files, get_graph_data, get_context_metrics, get_task_history` |
| `compact` | `compact` | `5` | `5` | `0` | `search_code_graph, get_symbol_details, get_dependencies, get_task_context, get_related_files` |
| `minimal` | `minimal` | `1` | `1` | `0` | `get_task_context` |
| `adaptive` | `minimal` | `1` | `1` | `0` | `get_task_context` |

## 3. Honest Compatibility Statement

- **Directly Tested & Verified:** Real STDIO JSON-RPC 2.0 subprocess client (`graphlox mcp` and `python -m graphlox.cli mcp`), plus prior verified compatibility with official MCP Python SDK (`mcp==1.30.0`, `ClientSession` + `stdio_client`).
- **Not Yet Directly Click-Tested on This Host:** External GUI/IDE clients (Claude Desktop, Claude Code, Cursor, Windsurf, VS Code). Their JSON MCP configuration blocks follow the standard STDIO contract, but end-to-end GUI testing should be executed on target developer machines before claiming certified IDE-specific integration.
