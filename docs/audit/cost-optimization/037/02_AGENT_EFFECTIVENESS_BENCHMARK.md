# 02 — End-to-End Coding-Agent Effectiveness Benchmark (Offline Mocked LLM)

**Date:** 2027-01-01  
**Mode:** Deterministic offline mocked LLM driving **real** repository tools (`list_directory`, `search_files`, `read_file`), **real** GraphLox 0.3.6 compact MCP tools, **real** isolated code edits, and **real** `tiktoken` measurements (`0` paid API calls).  
**Machine-Readable Evidence:** [v037_e2e_agent_benchmark.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/037/v037_e2e_agent_benchmark.json)

> **Scientific Discipline Notice:** Because this offline harness uses deterministic mocked LLM policies (not live Claude completions), these results verify **workflow integration, tool-call efficiency, context discovery, and exact token mechanics** — they do **not** claim live LLM reasoning accuracy improvements until the locked live Claude validation is explicitly authorized and executed.

---

## 1. Three-Arm Comparison Across 6 Coding Tasks (Django, Requests, Polyglot = 18 Runs)

| Arm | Tasks Completed | GraphLox Attributed | Mean Turns | Mean Tool Calls | Mean Files Opened | Irrelevant Files Opened | Repeated Reads | Relevant File Discovery | Mean Raw Input Tokens |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Arm A (`A_baseline`, no GraphLox)** | `6/6` | `0/6` | `4.0` | `7.5` | `4.5` | `1.0` | `1.0` | `100.0%` | `9,539.2` |
| **Arm B (`B_graphlox_032`, 0.3.6 MCP, cache OFF)** | `6/6` | `6/6` | **`3.0`** (`−25%`) | **`2.0`** (`−73.3%`) | **`1.0`** (`−77.8%`) | **`0.0`** | **`0.0`** | **`100.0%`** | **`5,839.0`** (`−38.8%`) |
| **Arm C (`C_graphlox_032_cached`, 0.3.6 MCP, cache ON)** | `6/6` | `6/6` | **`3.0`** (`−25%`) | **`2.0`** (`−73.3%`) | **`1.0`** (`−77.8%`) | **`0.0`** | **`0.0`** | **`100.0%`** | `5,971.0` *(mock cache read: `2,135.3`)* |

## 2. Per-Repository Breakdown (Honest Size-Dependent Behavior)

| Repository | Arm A Raw Input Tok | Arm B Raw Input Tok | Raw Input Token Delta (B vs A) | Tool Calls (A → B) | Files Opened (A → B) |
|---|---:|---:|---:|---:|---:|
| **`django/django` (`2,989` files)** | `14,943.5` | **`7,240.0`** | **`−51.6%`** | `8.0 → 2.0` (`−75.0%`) | `5.0 → 1.0` (`−80.0%`) |
| **`psf/requests` (`75` files)** | `10,311.0` | **`6,048.5`** | **`−41.3%`** | `7.0 → 2.0` (`−71.4%`) | `4.0 → 1.0` (`−75.0%`) |
| **`polyglot_crm` (`14` tiny 5-line files)** | `3,363.0` | `4,228.5` | `+25.7%` *(schema overhead > tiny files)* | `7.5 → 2.0` (`−73.3%`) | `4.5 → 1.0` (`−77.8%`) |

**Key Engineering Finding:** On real medium-to-large repositories (`psf/requests` and `django/django`), GraphLox 0.3.6 cuts raw input tokens by **`41.3%–51.6%`** and tool calls by **`71%–75%`**. On ultra-tiny synthetic repos (`~5`-line files), the fixed `416`-token compact MCP tool schema repeated across turns outweighs reading whole files directly.
