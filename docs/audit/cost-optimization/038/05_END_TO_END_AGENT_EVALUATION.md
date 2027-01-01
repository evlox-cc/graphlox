# 05 — End-to-End Coding-Agent Evaluation (GraphLox 0.3.8)

**Execution Mode:** `simulated_mocked_llm_with_real_tools_real_tokenizer_and_real_tests`  
**Paid API Calls:** `0` (`LIVE_EXECUTION_LOCKED = True`)  
**Scope:** 4 repositories (`polyglot_crm`, `psf/requests`, `pallets/flask`, `django/django`) × 16 coding tasks × 3 arms (+ matched 0.3.7 reference = `64` runs).  
**Source Data:** [new_benchmark.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/038/new_benchmark.json), [tool_call_accounting.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/038/tool_call_accounting.json)

---

## 1. Overall 3-Arm + 0.3.7 Matched Comparison (16 Tasks Across 4 Repositories)

| Metric | Arm A: Baseline (No GraphLox) | 0.3.7 Fixed Compact Reference | Arm B: GraphLox 0.3.8 (Cache OFF) | Arm C: GraphLox 0.3.8 (Cache ON) | Delta (B vs A) | Delta (B vs 0.3.7) |
|---|---:|---:|---:|---:|---:|---:|
| Mean turns | `4` | `3` | **`2.44`** | `2.44` | `-39.00%` | `-18.67%` |
| Mean tool calls | `6.56` | `2` | **`1.44`** | `1.44` | **`-78.05%`** | `-28.00%` |
| Mean files opened | `4.56` | `1` | **`0.5`** | `0.5` | **`-89.04%`** | `-50.00%` |
| Irrelevant files opened | `1` | `0` | **`0`** | `0` | `-100.00%` | `0.00%` |
| Repeated file reads | `1` | `0` | **`0`** | `0` | `-100.00%` | `0.00%` |
| Mean raw input tokens | `7066.2` | `4862.5` | **`2787.6`** | `2874.8` | **`-60.55%`** | **`-42.67%`** |
| Mean total tokens (in + out) | `7151.7` | `4917.2` | **`2838`** | `2925.2` | **`-60.32%`** | `-42.28%` |
| Simulated cache read tokens | `0.0` | `0.0` | `0.0` | `710.3` | — | — |
| Offline est. cost (non-financial) | `$0.01499` | `$0.01027` | `$0.00608` | `$0.00554` | `-59.44%` (C: `-63.05%`) | — |
| **Verified live API cost** | **Unavailable** | **Unavailable** | **Unavailable** | **Unavailable** | **Unavailable** | **Unavailable** |

> **Methodology Transparency:** Because LLM responses are deterministic offline simulations (`simulated_mocked_llm`), this benchmark proves tool-call efficiency, real GraphLox retrieval, real tiktoken token consumption, and real isolated edit/test outcomes — it does **not** claim real live LLM reasoning accuracy or verified financial savings.
