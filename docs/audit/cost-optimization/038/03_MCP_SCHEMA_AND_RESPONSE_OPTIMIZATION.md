# 03 — MCP Schema & Response Optimization (GraphLox 0.3.8)

**Implementation:** [mcp_server.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/mcp_server.py)  
**Source Data:** [token_accounting.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/038/token_accounting.json) (exact `tiktoken` `cl100k_base`)

---

## 1. Complete 8-Category MCP Overhead Breakdown

| # | Overhead Category | Measured Tokens (`tiktoken`) | Notes |
|---|---|---:|---|
| 1a | Baseline 3 repo tools (`list_directory`, `search_files`, `read_file`) | `159` / turn | Shared baseline floor |
| 1b | MCP `full` profile (10 tools — default for backward compatibility) | `725` / turn | Full Studio + admin + graph surface |
| 1c | MCP `compact` profile (5 core retrieval/dependency tools) | `422` / turn | `-41.79%` vs `full` |
| 1d | **MCP `minimal` profile (1 primary tool: `get_task_context`)** | **`80` / turn** | **`-81.04%` vs `compact`, `-88.97%` vs `full`** |
| 2 | System prompt additions (`baseline` / `minimal` / `compact` / `cache_hint`) | `33 / +19 / +61 / +9` / turn | Minimal addon saves `42` tokens/turn vs compact |
| 3 | Tool-call request arguments (typical `get_task_context`) | `48` | Single call per task |
| 4 | Tool-response metadata header (`[graphlox ... complete=true]`) | `36` | Concise 1-line header |
| 5 | Code snippet formatting (markdown headings + fences) | `74` | Compact `### path Lstart-end` |
| 6 | Dependency graph section (Django sample task) | `328` | Deduplicated edges only |
| 7 | Wire serialization (`pretty JSON` → `compact JSON` → `compact wire text`) | `3668` → `2905` → **`1094`** | **`-70.17%` vs pretty JSON** |
| 8 | Repeated context across multi-turn conversation (Arm A → Arm B) | `6168.2` → **`1940.7`** | Fewer turns + `complete_source_included` cuts replay dramatically |

## 2. Backward Compatibility & Adaptive Profile

- `GraphLoxProductMCPServer(service)` still defaults to `tool_profile="full"` (`10` tools) so no existing client or test breaks.
- `tool_profile="adaptive"` automatically resolves to `"minimal"` (`1` tool, `80` tokens) for `tiny`/`small` repos and `"compact"` (`5` tools, `422` tokens) for `medium`/`large` repos.
- Wire formatting for `search_code_graph` and `get_related_files` now emits ultra-compact line-oriented LLM text while preserving the full JSON payload in `structuredContent`.
