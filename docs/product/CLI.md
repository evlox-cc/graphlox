# GraphLox Developer CLI

All existing research and legacy subcommands remain backward-compatible. The product layer adds and enriches the following commands:

| Command | Purpose |
|---|---|
| `graphlox init --root .` | Initializes `.graphlox/` workspace, `.graphlox/config.json`, `.graphlox/.gitignore`, graph DB, and telemetry DB. Pass `--force` to overwrite an existing config. |
| `graphlox index --product --root .` | Runs polyglot repository indexing via `RepoIntelligenceEngine` and records an `IndexRun` in telemetry. Add `--full` to force a clean rebuild. Omit `--product` for legacy ADCO Python indexing. |
| `graphlox status --root .` | Prints repository indexing status, file/symbol/edge counts, engine config, retrieval count, and honest metric status (`Not measured` for ground truth). |
| `graphlox inspect --product --root .` | Prints product graph summary (`--format json` or `markdown`). Omit `--product` for legacy ADCO workspace inspection. |
| `graphlox mcp --root .` | Starts the STDIO MCP server (10 typed tools; protocol frames on `stdout`, logs strictly on `stderr`). |
| `graphlox open --root .` | Starts the localhost-only Local API and serves GraphLox Studio at `http://127.0.0.1:8765`. Options: `--host`, `--port`, `--no-browser`. |
| `graphlox doctor --root .` | Diagnoses Python version, required/optional dependencies, config file, graph DB, telemetry DB, MCP readiness, and Local API reachability. |

## Examples
```bash
graphlox init --root .
graphlox index --product --root . --format json
graphlox status --root .
graphlox doctor --root .
graphlox open --root . --port 8765 --no-browser
```
