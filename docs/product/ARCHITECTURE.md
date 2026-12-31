# GraphLox Product Architecture

GraphLox keeps a strict boundary between the **frozen research core** and the **developer-facing product layer**.

```text
+----------------------------------------------------------------------+
|                        Developer Interfaces                          |
|   CLI (graphlox)   |   STDIO MCP Server   |   GraphLox Studio UI     |
+--------------------+----------------------+--------------------------+
                                |
                                v
+----------------------------------------------------------------------+
|           GraphLox Product Layer (src/graphlox/studio_product/)      |
|  GraphLoxProductService  |  ProductConfig  |  TelemetryStore (WAL)   |
|  GraphLoxProductMCPServer (10 tools)  |  GraphLoxLocalAPIRouter (18) |
+----------------------------------------------------------------------+
            |                                       |
            v                                       v
+------------------------------+      +--------------------------------+
|  RepoIntelligenceEngine      |      |  Optional Frozen ADCO Adapter  |
|  (src/graphlox/product/)     |      |  GraphLoxWorkspace             |
|  Polyglot SQLite graph store |      |  adco_v1_1 / adco_v1_2_1       |
+------------------------------+      +--------------------------------+
```

## Module Responsibilities
- `src/graphlox/studio_product/config.py` — Validated `.graphlox/config.json` persistence, ignore/secret exclusion patterns, localhost-only API guard, `.graphlox/.gitignore`.
- `src/graphlox/studio_product/telemetry.py` — Separate local SQLite telemetry DB (`.graphlox/telemetry.sqlite`, WAL mode, schema migrations) tracking `repositories`, `index_runs`, `tasks`, `retrieval_events`, `retrieved_entities`, `context_snapshots`, `verification_runs`, and `metric_snapshots`.
- `src/graphlox/studio_product/service.py` — Single shared `GraphLoxProductService` facade used by CLI, MCP, Local API, and Studio so retrieval logic is never duplicated.
- `src/graphlox/studio_product/mcp_server.py` — Zero-dependency STDIO JSON-RPC 2.0 MCP server exposing 10 typed tools (plus optional `build_official_mcp_app()` for the official `mcp` SDK).
- `src/graphlox/studio_product/local_api.py` — Localhost-only HTTP server (`127.0.0.1`) serving all 16 core REST endpoints, `/api/config`, and the live Studio SPA (plus optional `create_fastapi_app()` factory).
- `src/graphlox/studio_product/studio_ui/index.html` — Zero-build interactive GraphLox Studio SPA served directly by `graphlox open`.
- `studio/` — React + TypeScript + Vite + Tailwind + Cytoscape.js source tree ready for `npm install && npm run build` when Node.js is available.
- `src/graphlox/studio_product/cli_ext.py` — Registers `status`, `mcp`, `open`, and `doctor` CLI commands while preserving all existing ADCO/eval/pilot/repo commands.

## Separation from Research Artifacts
- Product telemetry is stored strictly inside `<repo>/.graphlox/telemetry.sqlite`.
- Frozen research implementations (`ADCO v1.1`, `ADCO v1.2.1`, Spec 37), benchmark datasets, and historical results under `experiments/` and `research/` are never modified or overwritten by product operations.
