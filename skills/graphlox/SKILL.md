---
name: graphlox
description: Local-first, model-agnostic repository intelligence and exact source-context retrieval via GraphLox CLI and MCP tools.
---

# GraphLox Repository Intelligence Skill

GraphLox is a local-first, model-agnostic repository intelligence engine that indexes polyglot codebases into a normalized SQLite knowledge graph and delivers exact, disk-verified, token-budgeted source context to any AI coding agent.

## 1. Discovering Available Tools
When connected via MCP (`graphlox repo mcp --root .`), call `tools/list` to discover the 12 typed tools:
- **Overview & Lifecycle**: `graphlox_status`, `graphlox_sync`
- **Discovery & Context**: `graphlox_query`, `graphlox_context`
- **Node & Relationship Inspection**: `graphlox_get_node`, `graphlox_get_neighbors`, `graphlox_callers`, `graphlox_callees`, `graphlox_importers`, `graphlox_tests`
- **Multi-Hop Analysis**: `graphlox_path`, `graphlox_affected`

## 2. When to Request Repository Context
- Before grepping blindly across a large or multi-language repository.
- Before modifying shared interfaces, core functions, or cross-module APIs (`graphlox_affected`, `graphlox_callers`, `graphlox_importers`).
- When implementing a feature, fixing a bug, or tracing an error across multiple modules (`graphlox_context`, `graphlox_path`).

## 3. Standard Agent Workflow
1. **Check Status / Freshness**:
   - MCP: `graphlox_status` (or CLI: `graphlox repo status --root .`).
   - If `indexed` is `false` or `corrupted` is `true`, run `graphlox_sync(force_full=true)` (or `graphlox repo index --root .`).
2. **Request Model-Agnostic Task Context**:
   - MCP: `graphlox_context(task="<natural language request>", token_budget=4000)`
   - CLI: `graphlox repo context "<request>" --root . --budget 4000`
3. **Verify Source Locations & Provenance**:
   - Every snippet includes `FILE`, `LINES`, `PROVENANCE: disk_verified`, and `SHA256`.
   - Always check `freshness.all_fresh`; if `stale_omitted_count > 0`, call `graphlox_sync` before editing.
4. **Interpret Relationships & Handle Ambiguity**:
   - Every edge carries an explicit `evidence_type`:
     - `RESOLVED` / `EXTRACTED`: structurally confirmed in source.
     - `INFERRED`: heuristic link (e.g., naming convention).
     - `AMBIGUOUS` / `UNRESOLVED`: multiple candidate targets or external symbol — **never treat as confirmed**; inspect `uncertainties.ambiguous_relationships` and verify on disk.
5. **Respect Token Budgets**:
   - `tokens_used` is strictly guaranteed `<= token_budget`. Inspect `omitted` to see if additional relevant symbols were deferred due to `budget_exceeded` and request targeted follow-up via `graphlox_get_node` or `graphlox_get_neighbors`.
6. **Synchronize After Edits**:
   - Call `graphlox_sync` (or `graphlox repo sync --root .`) after modifying files so the SQLite graph stays 100% consistent with disk.
