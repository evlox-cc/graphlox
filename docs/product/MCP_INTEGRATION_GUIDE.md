# GraphLox MCP Integration Guide (`MCP_INTEGRATION_GUIDE.md`)

**Product:** GraphLox by EVLOX (`https://evlox.cc`)  
**Version:** `0.2.0`  
**Transport:** STDIO JSON-RPC 2.0 (zero external dependencies; `stdout` = protocol frames only, `stderr` = logs)

---

## 1. Quick Configuration (Claude Desktop, Claude Code, Cursor, Windsurf, VS Code)

```json
{
  "mcpServers": {
    "graphlox": {
      "command": "graphlox",
      "args": ["mcp", "--root", "/absolute/path/to/your/repo"]
    }
  }
}
```

If using a virtual environment, set `"command"` to `"/path/to/.venv/bin/graphlox"`.  
If using the npm launcher (on a host with Node.js >= 18):
```json
{
  "mcpServers": {
    "graphlox": {
      "command": "npx",
      "args": ["-y", "graphlox", "mcp", "--root", "/absolute/path/to/your/repo"]
    }
  }
}
```

## 2. Exposed Tools (10)
1. `index_repository` — Index or incrementally re-index the repository (`force_full` optional).
2. `get_repository_summary` — Metadata, indexing status, counts, languages, top modules.
3. `search_code_graph` — Search symbols with `file_path`, `entity_type`, and `limit` filters.
4. `get_symbol_details` — Metadata, bounded secret-redacted source snippet, incoming/outgoing edges.
5. `get_dependencies` — Direct/reverse dependencies, callers, callees, importers, transitive impact.
6. `get_task_context` — Real token-budgeted context retrieval with provenance, warnings, and telemetry logging.
7. `get_related_files` — Directly connected repository files.
8. `get_graph_data` — Bounded module/file/symbol graph data (`level`, `module`, `search`, `limit`, `offset`).
9. `get_context_metrics` — Real indexing/retrieval metrics (`"Not measured"` when no ground truth exists).
10. `get_task_history` — Paginated retrieval history from local SQLite telemetry.

## 3. Verified Compatibility
- Verified end-to-end against the official MCP Python SDK client (`mcp==1.30.0`, `ClientSession` + `stdio_client`), negotiating `protocolVersion=2025-03-26`, executing all 10 tools, enforcing `additionalProperties: false`, scrubbing secrets, rejecting path traversal, and exiting cleanly (`0`) on EOF.
- Optional official `FastMCP` adapter (`build_official_mcp_app()`) is available when `pip install "graphlox[product]"` is installed.
- External desktop IDE client click-throughs (Claude Desktop, Cursor, Windsurf, VS Code) should be performed on the target developer workstation.
