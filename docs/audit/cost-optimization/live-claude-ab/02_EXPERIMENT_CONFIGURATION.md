# 02 — Experiment Configuration

**Date:** 2026-12-31  
**Manifest:** [experiment_manifest.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/live-claude-ab/experiment_manifest.json)

---

## 1. Model & Official Verified Pricing

Verified against official Anthropic pricing (`claude.com`) on `2026-12-31` prior to the first paid call:

| Parameter | Value |
|---|---|
| **Provider / Endpoint** | Anthropic Messages API (`https://api.anthropic.com/v1/messages`, `anthropic-version: 2023-06-01`) |
| **Model ID** | `claude-sonnet-5-6` *(returned verbatim on every HTTP 200 response)* |
| **Base Input Price** | `\$2.00 / 1M tokens` |
| **Base Output Price** | `\$10.00 / 1M tokens` |
| **Cache Write (5m TTL)** | `\$2.50 / 1M tokens` |
| **Cache Read (Hit)** | `\$0.10 / 1M tokens` |
| **Temperature** | Omitted *(pilot HTTP 400 revealed `temperature` is deprecated on `claude-sonnet-5-6`)* |
| **Max Turns / Run** | `8` |
| **Max Output Tokens / Turn** | `1,200` |
| **Prompt Caching (`cache_control`)** | Disabled identically across both arms in primary A/B |

---

## 2. Fairness & Experimental Arms

| Setting | Condition A (Baseline) | Condition B (GraphLox 0.3 Enabled) |
|---|---|---|
| **Standard Repo Tools** | `list_directory`, `search_files`, `read_file` | Identical (`list_directory`, `search_files`, `read_file`) |
| **GraphLox MCP Tools** | **Not available** | 5 real JSON-RPC 2.0 MCP tools (`graphlox_get_task_context(mode="adaptive")`, `graphlox_search_code_graph`, `graphlox_get_dependencies`, `graphlox_get_symbol_details`, `graphlox_get_related_files`) |
| **Pre-injected Context** | None | None *(Claude decides autonomously when to call MCP)* |
| **Conversation State** | Clean conversation per run | Clean conversation per run |
| **Execution Order** | Counterbalanced: `T1: A→B`, `T2: B→A`, `T3: A→B`, `T4: B→A` | Counterbalanced |
| **Concurrency / Retries** | Strictly sequential (`1` request at a time), `0` automatic retries | Strictly sequential, `0` automatic retries |

*Note on MCP wiring:* Added optional `mode` parameter (`adaptive | minimal | balanced | deep`) to `get_task_context` in [mcp_server.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/mcp_server.py) so normal MCP users and Condition B both invoke the actual GraphLox 0.3 `AdaptiveContextOptimizer`.
