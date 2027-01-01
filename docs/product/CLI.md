# GraphLox Developer CLI Reference

Entry points: `graphlox` and `python -m graphlox` (both support identical arguments and exit codes).

---

## Product Subcommands

| Command | Options | Purpose |
|---|---|---|
| `graphlox --version` | — | Print installed version (`graphlox 0.2.0`). |
| `graphlox init` | `--root`, `--budget`, `--force`, `--format {markdown,json}` | Initialize `.graphlox/`, `config.json`, `.gitignore`, graph DB, and telemetry DB. |
| `graphlox index` | `--root`, `--product`, `--full`, `--format {markdown,json}` | Index or incrementally sync the repository. Use `--product` for the polyglot Studio/MCP engine + telemetry; add `--full` to force a full rebuild (also recovers a corrupted DB). |
| `graphlox status` | `--root`, `--format {markdown,json}` | Display indexing status, file/symbol/edge counts, retrieval config, and telemetry summary. |
| `graphlox inspect` | `--root`, `--product`, `--format {markdown,json}` | Inspect indexed repository graph summary. |
| `graphlox mcp` | `--root`, `--timeout`, `--tool-profile {full,compact,minimal,adaptive}` | Start the STDIO JSON-RPC 2.0 MCP server (`stdout` = frames only, `stderr` = logs). Also reads `GRAPHLOX_MCP_TOOL_PROFILE`. Default profile: `full`. |
| `graphlox open` | `--root`, `--host`, `--port`, `--no-browser`, `--auto-index` | Start the localhost-only Local API and GraphLox Studio UI (`http://127.0.0.1:8765`, auto-selects free port if busy, reuses an existing instance for the same repo). |
| `graphlox doctor` | `--root`, `--format {markdown,json}` | Verify Python `>= 3.12`, required/optional dependencies, config file, graph DB integrity, telemetry schema, MCP readiness, and Local API port reachability. |

---

## Verified Examples

```bash
python -m graphlox --version
graphlox init --root . --format json
graphlox index --product --root . --format json
graphlox status --root .
graphlox doctor --root . --format json
graphlox mcp --root . --tool-profile adaptive
graphlox open --root . --port 8765 --no-browser
```

All legacy ADCO subcommands (`context`, `export`, `session`, `validate`, `repo`) remain backward-compatible.
