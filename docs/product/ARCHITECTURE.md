# GraphLox Product Architecture

GraphLox enforces a strict boundary between the **frozen research core** and the **developer-facing product layer**.

```text
+------------------------------------------------------------------------+
|                         Developer Interfaces                           |
|  CLI (`graphlox` / `python -m graphlox`) | STDIO MCP | Studio UI SPA   |
+---------------------+--------------------+-----------------------------+
                      |
                      v
+------------------------------------------------------------------------+
|          GraphLox Product Layer (`src/graphlox/studio_product/`)       |
|  GraphLoxProductService     |  AdaptiveRetrievalOverheadEstimator      |
|  AdaptiveContextOptimizer   |  Deep 10-Stage Retrieval Pipeline        |
|  GraphLoxProductMCPServer   |  GraphLoxLocalAPIRouter & Studio SPA     |
|  (full/compact/minimal/     |  TelemetryStore (SQLite WAL)             |
|   adaptive profiles)        |  ProductConfig & Security Utilities      |
+------------------------------------------------------------------------+
            |                                         |
            v                                         v
+--------------------------------+      +--------------------------------+
|  RepoIntelligenceEngine        |      |  Optional Frozen ADCO Adapter  |
|  (`src/graphlox/product/`)     |      |  `GraphLoxWorkspace`           |
|  Polyglot SQLite Graph (WAL)   |      |  `adco_v1_1` / `adco_v1_2_1`   |
|  Cross-platform fcntl/msvcrt   |      |  (unmodified frozen research)  |
+--------------------------------+      +--------------------------------+
```

## Module Responsibilities
- `src/graphlox/__main__.py` — Enables `python -m graphlox` module execution.
- `src/graphlox/studio_product/adaptive_strategy.py` — Multi-factor `RepoProfile` / `QueryProfile` overhead estimator selecting `direct_lightweight`, `direct_path_resolution`, `graphlox_minimal_mcp`, `graphlox_compact_mcp`, or `hybrid_retrieval`.
- `src/graphlox/studio_product/adaptive_context.py` — Bounded multi-layer caching (WAL-aware blake2b graph fingerprint + per-file SHA-256), `complete_source_included` sufficiency flag, deduplication, and Anthropic prompt-cache payload builder.
- `src/graphlox/studio_product/retrieval_pipeline.py` — 10-stage deep graph-grounded retrieval pipeline.
- `src/graphlox/studio_product/mcp_server.py` — Zero-dependency STDIO JSON-RPC 2.0 MCP server (`full`, `compact`, `minimal`, `adaptive` profiles, compact wire text formatting, strict secret scrubbing).
- `src/graphlox/studio_product/local_api.py` & `studio_ui/index.html` — Localhost-only REST API + zero-build 9-view Studio SPA with URL history routing (`studio/` also maintains the React/Vite/Cytoscape source tree).
- `src/graphlox/studio_product/service.py`, `config.py`, `telemetry.py`, `security_util.py`, `cli_ext.py` — Unified facade, validated `.graphlox/config.json`, WAL SQLite telemetry, defense-in-depth security, and CLI subcommands.
