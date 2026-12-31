# GraphLox — Complete Repository & Product Readiness Audit (`PROJECT_AUDIT.md`)

**Date:** 2026-12-31  
**Git Branch / HEAD:** `main` @ `efcfc1575b89162159012dd3b7c69396669260ee`  
**Audit Scope:** Full read-only inspection of repository structure, Python packages, CLI, MCP, persistence, security, tests, toolchain, and protected research boundaries prior to product-layer implementation.

---

## 1. Existing Architecture

GraphLox currently comprises two clearly separated layers inside `src/graphlox/`:

1. **Research Core (Frozen, Protected):**
   - `optimization/` — Frozen **ADCO v1.1** context optimization engine, objective, and tokenizer (`TiktokenTokenizer`).
   - `adco_v121/` — Frozen **ADCO v1.2.1** engine (with accelerated CSR/PPR equivalence helper `accel.py`).
   - `adco_v13/` — Isolated research prototype.
   - `intelligence/`, `ingestion/`, `parsing/`, `graph/`, `assembly/`, `persistence/` — Python Tree-sitter ingestion, canonical 5-relation graph, PPR candidate intelligence, and UDD-1 two-zone context assembly.
   - `live_eval/`, `pilot/`, `benchmarks/` — Evaluation runners and statistical analysis.
   - `research/` & `experiments/` — Frozen specifications (including Spec 37), dataset manifests, and historical benchmark outputs (`v2.6`–`v3.3`).
2. **Product / Repository Intelligence Layer (`src/graphlox/product/`):**
   - Core polyglot repository intelligence (`repo_intel.py`, `graph_model.py`, `discovery_repo.py`, `resolver.py`, `storage.py`, `sync.py`, `traversal.py`, `security.py`, `parsers/`, `task_understanding/`).
   - Versioned product-retrieval candidates (`v27/`, `v28_candidate/`, `v28_coding_reliability/`, `v29_debug/`, `v30_coding_intelligence/`, `v31_context_investigation/`, `v32_bottleneck_corrections/`, `v33_engineering_campaign/`).
   - Zero-dependency JSON-RPC 2.0 MCP server (`product/mcp_server.py`, 12 tools).

---

## 2. Reusable Components

- **Polyglot Discovery & Security:** `discovery_repo.py` (`.gitignore` handling, 14 language extensions, default excluded dirs, shebang detection) and `security.py` (`is_sensitive_file`, `redact_secrets`).
- **Incremental SQLite Graph Storage:** `storage.py` (`RepoGraphStore` with WAL SQLite, `fcntl` locking, lazy indexed queries: `get_stats_lazy`, `resolve_node_lazy`, `get_neighbors_lazy`, `get_related_nodes_lazy`).
- **Unified Engine & Retrieval:** `RepoIntelligenceEngine` (`repo_intel.py`) + `HybridRepoIntelligenceEngine` (`v27/`) + `V29DebugEngine` + `V33RetrievalRefiner` (`v33_engineering_campaign/`) + `GraphLoxWorkspace` (`api.py` wrapping frozen ADCO v1.1/v1.2.1).
- **Token Accounting:** `TiktokenTokenizer` (`src/graphlox/optimization/tokenizer.py`).
- **Existing MCP Handler:** `ProductMCPServer` (`product/mcp_server.py`) and `MCPToolHandler` (`integrations/mcp_adapter.py`).

---

## 3. Missing Components (Product Gaps)

1. **Product Configuration Schema:** No unified `.graphlox/config.json` managing ignore patterns, secret exclusions, API host/port, telemetry retention, and privacy controls.
2. **Product Task Telemetry Store:** No separate SQLite telemetry database (`.graphlox/telemetry.sqlite`) tracking `Repository`, `IndexRun`, `Task`, `RetrievalEvent`, `RetrievedEntity`, `ContextSnapshot`, `VerificationRun`, and `MetricSnapshot`.
3. **Unified Product Service Layer:** CLI, MCP, and API did not share one service facade wrapping indexing, search, graph aggregation, dependencies, task context, history, metrics, and health diagnostics.
4. **Target Developer CLI Commands:** Missing top-level `graphlox status`, `graphlox mcp`, `graphlox open`, and `graphlox doctor`. Existing `init`, `index`, `inspect` target `GraphLoxWorkspace` directly without product telemetry or `.graphlox/config.json`.
5. **Target MCP Tool Contract:** Existing `product/mcp_server.py` exposes `graphlox_*` tools, but lacks `index_repository`, `get_repository_summary`, `search_code_graph`, `get_symbol_details`, `get_dependencies`, `get_task_context`, `get_related_files`, `get_graph_data`, `get_context_metrics`, `get_task_history` — and lacks persistent retrieval telemetry and an optional official `mcp` SDK factory.
6. **Local API & GraphLox Studio UI:** Zero local HTTP API and zero frontend UI exist in the repository.
7. **Reusable Agent Skill (`graphlox-repository-intelligence`):** Only the older `skills/graphlox/SKILL.md` exists.
8. **Packaging Preparation:** `pyproject.toml` has no `[product]` optional extras group; no `packages/npm-graphlox/` launcher exists.

---

## 4. Environment & Toolchain Findings

- **Python:** `3.12.16` (`.venv/bin/python`) with `tree-sitter 0.25+`, `tree-sitter-python`, `networkx`, `tiktoken 0.14.0`, `scipy`, `pytest 9.2.0`, `ruff`, `mypy`, and `uv 0.14.0`.
- **Optional Python packages NOT installed locally:** `mcp`, `fastapi`, `uvicorn`, `starlette`, `httpx`, `pydantic`.
- **Node.js / npm / npx:** **NOT installed anywhere on this host** (`node not found`).
- **Implication:**
  - The Python product layer, CLI, STDIO MCP server, local HTTP API, and live interactive GraphLox Studio UI MUST run out-of-the-box with zero new external package installations required.
  - We additionally ship optional `mcp` SDK and `FastAPI` adapter factories in `pyproject.toml` (`[project.optional-dependencies].product`), a full React + TypeScript + Vite + Tailwind + Cytoscape.js source tree in `studio/`, and a lightweight npm launcher in `packages/npm-graphlox/` — while transparently documenting that `npm run build` requires Node.js to be installed externally.

---

## 5. Protected Research Modules (Must Remain 100% Untouched)

- **11 Core Protected Artifacts:** `ADCO v1.1` spec, `ADCO v1.2.1` spec, Spec 37, `phase_4_dataset_manifest.json`, `swebench_test_patches.json`, Django v2 tasks/labels, `adco_v121/models.py`, `intelligence/ppr.py`, `optimization/engine.py`, `optimization/objective.py`.
- **30 Frozen Candidate Artifacts:** `v2.8` (`3`), `v28-CR` (`6`), `v2.9` (`6`), `v3.0` (`9`), `v3.1` (`6`).
- **9 Frozen `v3.3.0-rc1` Artifacts:** `V33_FROZEN_MANIFEST.json`.
- **10 Pre-`v3.3` Locked `v3.2` Workspace Artifacts:** `v32_bottleneck_corrections/*` & `test_v32_*`.
- **All `research/` and `experiments/` historical benchmark outputs.**

---

## 6. Recommended Product Architecture (`src/graphlox/studio_product/`)

A single, strictly isolated package **`src/graphlox/studio_product/`** wraps reusable modules from `src/graphlox/product/` and `src/graphlox/api.py` (adapter-only; zero edits to frozen research code):

- `config.py` — `.graphlox/config.json` schema, ignore/secret policies, retention & privacy settings.
- `telemetry.py` — `.graphlox/telemetry.sqlite` schema + migrations (`Repository`, `IndexRun`, `Task`, `RetrievalEvent`, `RetrievedEntity`, `ContextSnapshot`, `VerificationRun`, `MetricSnapshot`).
- `service.py` — Single shared `GraphLoxProductService` used identically by CLI, MCP, Local API, and Studio (supports `engine="repo_intel"` default and `engine="adco_v1_2_1"` adapter option).
- `mcp_server.py` — STDIO JSON-RPC 2.0 MCP server exposing all 10 required tools (+ stderr-only logging, timeouts, pagination, validation, secret redaction, telemetry recording) + optional official `mcp` SDK factory.
- `local_api.py` — Localhost-only HTTP API implementing all 16 endpoints, serving GraphLox Studio SPA at `/` (stdlib `ThreadingHTTPServer` runtime + optional `create_fastapi_app()` factory).
- `studio_ui/index.html` — Live zero-build GraphLox Studio web UI (Overview, Repository Graph with module aggregation & lazy expansion, Symbols, Task History, Context Inspector, Metrics, Settings; dark & light themes).
- `cli_ext.py` — Clean handlers for `init`, `index`, `status`, `mcp`, `open`, `inspect`, `doctor` wired cleanly into `src/graphlox/cli.py` without breaking any existing CLI command.

---

## 7. Implementation Sequence

1. Phase 0: Audit (complete — this document).
2. Phase 1: `config.py`, `telemetry.py`, `service.py`.
3. Phase 2: `cli_ext.py` + thin wiring in `src/graphlox/cli.py`.
4. Phase 3: `mcp_server.py` (10 required tools, STDIO transport, stderr logging, optional `mcp` SDK factory).
5. Phase 4: `local_api.py` (16 endpoints, localhost binding, CORS, path confinement, optional FastAPI factory).
6. Phase 5–7: Live `studio_ui/` SPA + full React/TS/Vite/Tailwind/Cytoscape.js source tree in `studio/`.
7. Phase 8: `skills/graphlox-repository-intelligence/SKILL.md`.
8. Phase 9: `pyproject.toml` `[product]` extra + `packages/npm-graphlox/`.
9. Phase 10: Comprehensive test suite, end-to-end live local demo, checksum verification, docs, `README.md`, and `docs/product/IMPLEMENTATION_REPORT.md`.

---

## 8. Known Limitations at Baseline

- Optional packages (`mcp`, `fastapi`, `uvicorn`, `pydantic`) and Node.js/npm are not installed on this machine.
- Existing `src/graphlox/cli.py` has 2 existing `init`/`index`/`inspect` commands designed for the Python-only `GraphLoxWorkspace`; we preserve full backward compatibility via flags and tests.
- Research accuracy/resolve metrics only exist for evaluated benchmarks and must NEVER be fabricated or presented as general product accuracy.
