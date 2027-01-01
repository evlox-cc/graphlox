# GraphLox MCP Setup Guide

GraphLox ships a zero-dependency STDIO MCP server implementing JSON-RPC 2.0 with protocol negotiation supporting `2025-06-18`, `2025-03-26`, and `2024-11-05`. All diagnostic logs are written strictly to `stderr`; `stdout` emits newline-delimited JSON-RPC frames only.

---

## 1. Choosing a Tool Profile

Pass `--tool-profile <profile>` or set `GRAPHLOX_MCP_TOOL_PROFILE=<profile>`:

| Profile | Tools Exposed | Measured Schema Tokens / Turn (`tiktoken`) | When to Use |
|---|---:|---:|---|
| `adaptive` | `1` (`tiny`/`small` repo) or `5` (`medium`/`large` repo) | `80` or `422` | **Recommended for coding agents** — automatically prevents schema bloat on small repos |
| `minimal` | `1` (`get_task_context`) | `80` | Small repositories or single-pass context retrieval (`-81.0%` vs `compact`, `-89.0%` vs `full`) |
| `compact` | `5` (`get_task_context`, `search_code_graph`, `get_dependencies`, `get_symbol_details`, `get_related_files`) | `422` | Medium/large repositories needing multi-hop symbol and dependency navigation |
| `full` *(default)* | `10` (all tools below) | `725` | Backward-compatible full toolset including indexing, graph pagination, metrics, and task history |

---

## 2. Full Tool Catalog (10 Tools)

1. `index_repository` — Index or incrementally re-index (`force_full` optional).
2. `get_repository_summary` — Metadata, indexing status, counts, languages, top modules.
3. `search_code_graph` — Search symbols with `file_path`, `entity_type`, and `limit` filters.
4. `get_symbol_details` — Metadata, bounded secret-redacted source snippet, incoming/outgoing edges.
5. `get_dependencies` — Direct/reverse dependencies, callers, callees, importers, transitive impact.
6. `get_task_context` — Adaptive, deduplicated, dependency-aware context (`mode`: `adaptive`, `minimal`, `balanced`, `deep`; returns `complete=true` in wire header when full target bodies are included).
7. `get_related_files` — Files directly connected in the dependency graph.
8. `get_graph_data` — Bounded module/file/symbol graph data (`level`, `module`, `search`, `limit`, `offset`).
9. `get_context_metrics` — Local indexing and retrieval telemetry metrics.
10. `get_task_history` — Paginated retrieval history from local SQLite telemetry.

---

## 3. Quick STDIO Command

```bash
# Recommended adaptive profile
graphlox mcp --root /absolute/path/to/your/repo --tool-profile adaptive

# Or via module entrypoint
python -m graphlox mcp --root /absolute/path/to/your/repo --tool-profile adaptive

# Or via environment variable
GRAPHLOX_MCP_TOOL_PROFILE=minimal graphlox mcp --root /absolute/path/to/your/repo
```

---

## 4. Troubleshooting

- Run `graphlox doctor --root /path/to/repo` to verify Python `>= 3.12`, config, graph DB, and telemetry DB.
- Never merge `stderr` into `stdout` (`2>&1`) when starting `graphlox mcp`; clients parse `stdout` strictly as JSON-RPC 2.0.
- Index the repository first (`graphlox index --product --root /path/to/repo`) so `get_task_context` returns immediate grounded results.
- Optional official MCP Python SDK adapter (`build_official_mcp_app()`) is available when `pip install "graphlox[product]"` is installed.
