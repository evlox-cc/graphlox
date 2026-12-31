---
name: graphlox-repository-intelligence
description: Use GraphLox MCP tools to retrieve dependency-aware, token-budgeted code context before inspecting or modifying a repository.
---

# GraphLox Repository Intelligence Skill

Use this skill whenever an AI coding agent needs to understand repository architecture, locate symbols, trace dependencies, assess change impact, or gather grounded source context before making edits.

## When to use GraphLox
- Exploring an unfamiliar or multi-file repository.
- Debugging issues spanning callers, callees, imports, or subclasses.
- Refactoring shared APIs where reverse dependencies matter.
- Preparing bounded, provenance-backed source context under a tight token budget.

## Recommended Workflow

1. **Check index state first:**
   Call `get_repository_summary`.
   - If `indexed` is `false` or `corrupted` is `true`, call `index_repository` (use `force_full: true` only when corrupted or after major schema changes).
2. **Retrieve focused task context:**
   Call `get_task_context` with a concise natural-language description of the issue and an appropriate `token_budget` (default `4096`).
   - Read the returned `selected_files`, `dependencies`, `provenance`, and `warnings` — do not ignore warnings.
3. **Trace dependencies and blast radius:**
   - Call `get_dependencies` on any symbol or file you plan to modify to inspect direct dependencies, reverse dependencies, callers, callees, and transitive impact.
   - Call `get_related_files` to discover companion modules.
4. **Search or drill into exact symbols:**
   - Call `search_code_graph` with symbol names or filters (`file_path`, `entity_type`).
   - Call `get_symbol_details` for exact line ranges and secret-redacted source snippets.
5. **Inspect architecture or history when helpful:**
   - Call `get_graph_data` with `level: "module"` first for large repositories, then drill into a specific `module`.
   - Call `get_task_history` or `get_context_metrics` to review prior retrievals (note: ground-truth quality metrics report `"Not measured"` when no labels exist).
6. **Verify directly on disk and run tests:**
   Always confirm edited lines against live repository files and execute relevant tests after edits.

## When GraphLox may miss things
- Dynamic imports, runtime metaprogramming, reflection, or string-keyed plugin registries.
- Files excluded by `.gitignore`, secret patterns (`.env`, `*.pem`, `*.key`), or size caps.
- Languages using lightweight structural adapters instead of full AST resolution.
- Unindexed or stale files (re-run `index_repository` after pulling or editing many files).

## Provenance & Uncertainty Rules
- Treat GraphLox retrieval scores as ranking hints, not proof of correctness.
- Never claim a bug is fixed or tests pass based on GraphLox output alone.
- Surface `warnings` (stale snippets, ambiguous edges, empty results, truncation) transparently to the user.

## Multi-Agent Adaptation Notes
- **Claude Code / Cursor / Windsurf / Antigravity / Codex / Cline / Continue:** Register `graphlox mcp --root <repo_path>` as a STDIO MCP server.
- **No-MCP environments:** Invoke the CLI directly: `graphlox index --product --root .`, `graphlox status --root .`, `graphlox doctor --root .`, or `graphlox open --root .` for the local Studio UI.
