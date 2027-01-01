# 06 — Condition B (GraphLox 0.3 MCP Enabled) Results

**Date:** 2026-12-31  
**Raw Files:** `run_T1_feature_flow_B_graphlox.json`, `run_T2_cross_module_deps_B_graphlox.json`, `run_T3_bug_investigation_B_graphlox.json`, `run_T4_change_impact_B_graphlox.json`

---

## 1. Per-Task Actual Provider Usage (`B_graphlox`, Real MCP Enabled)

| Task ID | Status | Final Stop Reason | Requests | Input Tokens | Output Tokens | Total Tokens | Actual Cost (USD) | API Latency (s) | Tool Calls (MCP) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| `T1_feature_flow` | completed | `max_tokens` *(1200, partial text 2,879 chars)* | 7 | 154,998 | 4,180 | 159,178 | `\$0.351796` | 29.35 s | 24 (**1 MCP**, 10 search, 13 read) |
| `T2_cross_module_deps` | completed | `max_tokens` *(1200)* | 8 | 217,170 | 6,179 | 223,349 | `\$0.496130` | 40.96 s | 38 (**1 MCP**, 11 search, 26 read) |
| `T3_bug_investigation` | completed | `max_tokens` *(1200)* | 3 | 33,717 | 2,315 | 36,032 | `\$0.090584` | 15.22 s | 10 (**0 MCP**, 3 search, 7 read) |
| `T4_change_impact` *(partial)* | `stopped_budget_or_error` | `BUDGET_GUARD_STOP` *(before Turn 2)* | 1 | 2,077 | 306 | 2,383 | `\$0.007214` | 2.38 s | 3 (**1 MCP**, 1 search, 1 read) |
| **Matched Total (`T1`–`T3`)** | **3 runs** | — | **18** | **405,885** | **12,674** | **418,559** | **`\$0.938510`** | **85.53 s** | **72 (2 MCP)** |

---

## 2. Actual MCP Invocation Traces & Root Causes of Overhead

Claude autonomously invoked the real `GraphLoxProductMCPServer` (`tools/call` → `get_task_context(mode="adaptive")`) on Turn 1 of `T1`, `T2`, and `T4`, and chose **not** to invoke MCP on `T3` (`0` MCP calls):

| Task | MCP Tool Called | Latency (ms) | `isError` | Payload Returned | Follow-up Standard Tools |
|---|---|---:|---|---|---|
| `T1_feature_flow` | `get_task_context(mode="adaptive", token_budget=4000)` | 5,593.19 ms | `False` | `12,031` chars *(truncated at 12,000-char safety cap)* | `10` `search_files` + `13` `read_file` *(MORE than baseline!)* |
| `T2_cross_module_deps` | `get_task_context(mode="adaptive", token_budget=3500)` | 1,504.69 ms | `False` | `12,031` chars *(truncated at 12,000-char safety cap)* | `11` `search_files` + `26` `read_file` *(MORE than baseline!)* |
| `T3_bug_investigation` | *None invoked by Claude* | — | — | — | `3` `search_files` + `7` `read_file` |
| `T4_change_impact` | `get_task_context(mode="adaptive", token_budget=3000)` | 1,542.23 ms | `False` | `12,031` chars *(truncated at 12,000-char safety cap)* | Halted before Turn 2 by `\$1.70` budget cap |

### Three Verified Root Causes Explaining Why Condition B Cost More:
1. **MCP Tool Schema Overhead (`+1,029` input tokens/turn):** Turn 1 input tokens jumped from `1,034–1,114` (Baseline A) to `2,063–2,143` (GraphLox B) purely from registering 5 MCP tool JSON schemas + system prompt addon, re-billed on every turn (`7,200`–`8,232` extra input tokens per 7–8 turn task without prompt caching).
2. **Bloated Indented-JSON MCP Tool Output (`12,031` chars per call):** `GraphLoxProductMCPServer.call_tool()` returns `json.dumps(scrubbed, indent=2, sort_keys=True)` containing both full rendered context (`context_text` / `stable_prefix`) **and** verbose nested metadata/snippet arrays, exceeding `12,000` characters (`~3,500+` tokens) per call and compounding across every subsequent conversation turn.
3. **Fallback to Standard Exploration:** On both `T1` and `T2`, Claude still performed slightly **more** `read_file` calls (`13` vs `10`, `26` vs `25`) and `1` extra model turn after receiving the MCP payload, turning GraphLox into additive overhead rather than a replacement for file exploration.
