# GraphLox Studio — User Guide (`STUDIO_USER_GUIDE.md`)

**Product:** GraphLox by EVLOX (`https://evlox.cc`)  
**Version:** `0.2.0`  
**Supported OS:** macOS, Linux, Windows (Python >= 3.12)

---

## 1. Quick Start

```bash
# 1. Install GraphLox (Python >= 3.12)
pip install graphlox
# or from local source:
pip install -e .

# 2. Initialize & launch GraphLox Studio in your repository
graphlox init --root .
graphlox open --root . --auto-index
```

Or via npm (once Node.js >= 18 is installed and `packages/npm-graphlox` is linked/published):
```bash
npx graphlox open
```

### `graphlox open` Options
| Flag | Default | Description |
|---|---|---|
| `--root <path>` | `.` | Target repository directory |
| `--host <addr>` | `127.0.0.1` | Localhost bind address (`127.0.0.1`, `localhost`, or `::1` only) |
| `--port <int>` | `8765` | Preferred port (auto-selects next free port if busy) |
| `--no-browser` | `false` | Print URL without opening the system browser |
| `--auto-index` | `false` | Automatically run initial index if repository is unindexed |

- **Duplicate-instance reuse:** If GraphLox Studio is already running on `host:port` for the same repository, `graphlox open` reuses the existing server instead of spawning a duplicate.
- **Shutdown:** Press `Ctrl+C` (or send `SIGTERM`) to stop the server cleanly.

---

## 2. Dashboard Views (8)
1. **Overview:** Repository KPIs (Files, Symbols, Classes, Functions, Relationships, Last Indexing Duration), Symbol/Relationship/Language distribution bars, Major Modules, and Recent Task Retrievals.
2. **Code Graph:** Interactive force-directed graph defaulting to **module-level aggregation** (prevents large-repo freezes). Supports zoom, pan, search, edge filters, click-to-inspect, double-click module drill-down, and direct links to Symbols & Dependencies.
3. **Symbols:** Searchable, paginated symbol directory with file/module and entity-type filters, redacted source preview, and dependency links.
4. **Dependencies:** Dedicated explorer showing Direct Outgoing Dependencies, Incoming/Reverse Dependencies, and Related Files with click-through navigation.
5. **Task Context:** Natural-language task prompt box with token budget & engine selection, provenance reasons, selected files, token utilization bar, warnings, exact returned context preview, and **Copy Context** button.
6. **Context Metrics:** Real indexing runs, retrieval counts, latency/token bar charts, and honest **`Not measured`** panels when ground truth or verification runs are absent.
7. **Task History:** Local SQLite telemetry log of CLI, MCP, and Studio retrievals; click any row to inspect its snapshot in Task Context.
8. **Settings:** Edit `.graphlox/config.json` (engine, budget, privacy mode, retention, log level), view read-only server/version metadata, and inspect live `graphlox doctor` diagnostics.

---

## 3. Local API Endpoints (Localhost Only)
- `GET /api/health`, `/api/doctor`, `/api/index/status`, `/api/repository`, `/api/repository/stats`
- `GET /api/graph`, `/api/graph/nodes`, `/api/graph/nodes/{id}`, `/api/graph/edges`
- `GET /api/symbols`, `/api/symbols/{id}`, `/api/dependencies/{id}`, `/api/related-files/{id}`
- `GET /api/tasks`, `/api/tasks/{id}`, `/api/tasks/{id}/context`, `/api/metrics`, `/api/config`
- `POST /api/index`, `POST /api/tasks/retrieve`, `PATCH /api/config`

## 4. Troubleshooting
- **Port already in use:** `graphlox open` automatically picks the next free localhost port and prints the actual URL.
- **Browser did not open:** Copy the printed `http://127.0.0.1:<port>` URL into your browser manually, or pass `--no-browser`.
- **Empty graph / no symbols:** Click **Index** in the top bar or run `graphlox index --product --root .`.
- **Diagnostics:** Run `graphlox doctor --root .` or check the Diagnostics panel in Settings.
