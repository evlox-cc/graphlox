# 02 — Existing Telemetry & Product Layer Audit

**Date:** 2026-12-31  
**Target Repository:** `/Users/asifrec/Desktop/graphlox` (version `0.2.0`, unchanged)

---

## 1. Pre-Existing Architecture Inspected

Before implementing any 0.3 cost-optimization additions, we audited the complete product layer inside `src/graphlox/studio_product/`:

| Module | Role | Pre-Existing Capabilities | Identified Gaps for 0.3 |
|---|---|---|---|
| `telemetry.py` | Local SQLite telemetry store (`schema_version = 1`) | Recorded `task_runs`, `repo_snapshots`, `token_estimates` (heuristic `chars/4`), latency, and retrieval file/symbol counts | No table for adaptive optimization telemetry (`mode`, `dedup`, `cache_reuse`, `stable_prefix_tokens`); no table for actual LLM provider usage (`prompt_tokens`, `completion_tokens`, `cache_read_tokens`, `cache_write_tokens`, `cost_usd`, `measurement_source`) |
| `service.py` | `GraphLoxProductService` | Repository indexing, `get_task_context()`, graph queries, symbol search, impact analysis, telemetry summaries | No `get_adaptive_task_context()` entry point; no provider usage ingestion or cost-optimization summary aggregation |
| `local_api.py` | Local HTTP API for Studio & CLI | `/api/overview`, `/api/graph`, `/api/symbols`, `/api/tasks`, `/api/tasks/retrieve`, `/api/metrics`, `/api/settings` | No `GET /api/cost-optimization` or `POST /api/cost-optimization/usage`; `POST /api/tasks/retrieve` did not accept an optimization `mode` |
| `studio_ui/index.html` | Zero-build GraphLox Studio SPA | 8 views (Overview, Graph, Symbols, Task Context, Task History, Metrics, Impact, Settings) | No dedicated `AI Cost Optimization` view or explicit measurement-source badges distinguishing telemetry vs estimates vs actual provider usage |
| `src/graphlox/product/engine.py` | `RepoIntelligenceEngine` | Polyglot AST extraction, graph construction, hybrid retrieval, context assembly | `context()` returned snippet coordinate dicts (`file_path`, `start_line`, `end_line`, `context_start_line`, `context_end_line`) without span deduplication, adaptive mode budgets, content-hash reuse, or cache-friendly prefix ordering |

---

## 2. Preservation & Isolation Audit

- **Single SQLite database preserved:** We did **not** create a duplicate telemetry database. Instead, `TelemetryStore` was cleanly migrated in-place from `TELEMETRY_SCHEMA_VERSION = 1` to `TELEMETRY_SCHEMA_VERSION = 2` using `CREATE TABLE IF NOT EXISTS`, preserving full backward compatibility with existing v1 databases.
- **Frozen research untouched:** Zero changes were made to `src/graphlox/adco_v121/`, `src/graphlox/adco/`, or `/Users/asifrec/Desktop/graphlox-research/`.
- **Public package version preserved:** `pyproject.toml` remains at `0.2.0` as required until an explicit release decision.
- **Waplox repository check:** Inspected local filesystem (`/Users/asifrec/Desktop/*waplox*`, `/Users/asifrec/*waplox*`); Waplox is **not present** on this machine and was therefore neither modified nor fabricated.
