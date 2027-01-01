# 03 — Tool-Call Efficiency & MCP Redundancy Analysis (GraphLox 0.3.7)

**Date:** 2027-01-01  
**Machine-Readable Evidence:** [v037_e2e_agent_benchmark.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/037/v037_e2e_agent_benchmark.json)

---

## 1. Per-Task Tool Efficiency Metrics (Arm A Baseline vs Arm B/C GraphLox 0.3.6)

| Metric | Arm A (Baseline) | Arm B/C (GraphLox 0.3.6) | Delta |
|---|---:|---:|---:|
| **Mean tool calls / task** | `7.50` | **`2.00`** | **`−73.3%`** |
| **Mean MCP retrieval calls / task** | `0.00` | **`1.00`** | Single-shot retrieval |
| **Mean baseline file/search calls / task** | `7.50` | **`1.00`** *(targeted verification read)* | **`−86.7%`** |
| **Mean files opened / task** | `4.50` | **`1.00`** | **`−77.8%`** |
| **Relevant files discovered** | `100.0%` (`15/15`) | **`100.0%` (`15/15`)** | Preserved |
| **Irrelevant files opened / task** | `1.00` | **`0.00`** | **`−100.0%`** |
| **Repeated file reads / task** | `1.00` | **`0.00`** | **`−100.0%`** |
| **Mean MCP context payload size** | `0.0` tok | **`929.2` tok** (`1,350.5` Django, `1,002.5` Requests, `434.5` Polyglot) | Compact & bounded |

## 2. Redundant MCP Call & Payload Audit

Inspecting `_format_compact_mcp_text()` in [mcp_server.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/mcp_server.py#L94-L120) confirmed:
1. **No JSON bloat on wire text:** `get_task_context` returns compact `[graphlox engine=... tokens=... files=... deps=... cat=... conf=... sufficient=...]` + markdown source excerpts instead of pretty-printed JSON.
2. **Sufficiency flag prevents redundant follow-up calls:** Because GraphLox 0.3.6 achieves `100%` relevant file discovery in **1 single `get_task_context` call** and explicitly surfaces `sufficient=true/false` and `missing_evidence`, agents do not need redundant `search_code_graph` / `get_related_files` calls unless a targeted edit verification read is required.
3. **Compact tool profile (`5` tools, `416` tiktoken tokens)** avoids exposing the 5 administrative/UI tools (`index_repository`, `get_repository_summary`, `get_graph_data`, `get_context_metrics`, `get_task_history`) to coding agents.
