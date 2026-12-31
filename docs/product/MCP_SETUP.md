# MCP Setup Guide

GraphLox ships a zero-dependency STDIO MCP server implementing JSON-RPC 2.0 (`protocolVersion: 2024-11-05`). All diagnostic logs are written strictly to `stderr`; `stdout` emits protocol frames only.

## Exposed Tools (10)
1. `index_repository` — Index or incrementally re-index the repository.
2. `get_repository_summary` — Metadata, status, languages, counts, top modules.
3. `search_code_graph` — Search symbols with optional `file_path` and `entity_type` filters.
4. `get_symbol_details` — Metadata, secret-redacted source snippet, incoming/outgoing edges.
5. `get_dependencies` — Direct/reverse dependencies, callers, callees, importers, transitive impact.
6. `get_task_context` — Real token-budgeted context retrieval with provenance and warnings (logs telemetry).
7. `get_related_files` — Files directly connected in the dependency graph.
8. `get_graph_data` — Bounded module/file/symbol graph data for architecture views.
9. `get_context_metrics` — Real telemetry metrics (`"Not measured"` when no ground truth exists).
10. `get_task_history` — Paginated retrieval history from local SQLite telemetry.

## Client Configuration Examples

### Claude Desktop / Claude Code / Cursor / Windsurf / Cline
```json
{
  "mcpServers": {
    "graphlox": {
      "command": "/path/to/.venv/bin/graphlox",
      "args": ["mcp", "--root", "/absolute/path/to/your/repo"]
    }
  }
}
```

If `graphlox` is installed globally on `PATH`, replace `command` with `"graphlox"`.

## Optional Official MCP Python SDK
When `graphlox[product]` is installed (`pip install -e ".[product]"`), `graphlox.studio_product.mcp_server.build_official_mcp_app(service)` exposes the same 10 tools via `FastMCP`.

## Troubleshooting
- Run `graphlox doctor --root /path/to/repo` to verify Python, databases, and dependencies.
- Never redirect `stderr` into `stdout` when launching `graphlox mcp`.
- First call `get_repository_summary`; if `indexed` is `false`, call `index_repository`.
