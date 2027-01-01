# 01 — Independent Verification of GraphLox 0.3.8 Product & Evidence

**Date:** 2027-01-01  
**Audit Scope:** Independent verification of all 0.3.8 code modules, `per_task_results.json`, `new_benchmark.json`, `ablation_results.json`, CLI wiring, error handling, and backward compatibility.

---

## 1. Raw JSON Recomputation vs 0.3.8 Reported Metrics

| Metric | 0.3.8 Reported (`new_benchmark.json`) | Independently Recomputed (`per_task_results.json`) | Verdict |
|---|---:|---:|---|
| Arm A mean raw input tokens (`n=16`) | `7066.2` | `7066.2` | **EXACT MATCH** |
| Arm B mean raw input tokens (`n=16`) | `2787.6` | `2787.6` | **EXACT MATCH** |
| Arm C mean raw input tokens (`n=16`) | `2874.8` | `2874.8` | **EXACT MATCH** |
| Arm B vs A raw input reduction | `-60.55%` | `-60.55%` | **EXACT MATCH** |
| Arm B mean tool calls | `1.44` | `1.44` | **EXACT MATCH** |

## 2. Subtle Audit Findings & Real Production Gaps Caught in 0.3.9

1. **Subtle 4.0-Token Cache-Header Artifact (`ablation 6` vs `new_benchmark B`):**
   - `ablation_results.json` (`6_v038_combined_no_cache`) reported `2791.6` mean raw input tokens vs `2787.6` in `new_benchmark.json` (`+4.0` tokens, `0.14%`).
   - **Verified Root Cause:** The ablation stage ran immediately after the primary benchmark on the same warm `GraphLoxProductService` instance, hitting local cache reuse and appending `cache_reused=true` (`+4` tokens) to the `[graphlox ...]` MCP response header. Not a math bug — documented for full transparency.
2. **Real Integration Gap #1 (Fixed in 0.3.9):** [cli_ext.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/cli_ext.py) did NOT expose `--tool-profile` on `graphlox mcp`, meaning real coding agents launching `graphlox mcp` could not select `minimal`, `compact`, or `adaptive` profiles from the CLI! **Fixed in 0.3.9** with `--tool-profile` + `GRAPHLOX_MCP_TOOL_PROFILE` env var (preserving `default="full"`).
3. **Real Cache/Telemetry Gap #2 (Fixed in 0.3.9):** [service.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/service.py) `index_repository()` omitted `sync_res.renamed_files` from both its return payload and its adaptive cache invalidation check. **Fixed in 0.3.9** and verified in chaos test #5 + unit tests.
4. **Real Portability Gap #3 (Fixed in 0.3.9):** [storage.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/product/storage.py) unconditionally imported POSIX-only `fcntl`, which would raise `ModuleNotFoundError` on Windows despite `packages/npm-graphlox/bin/graphlox.js` advertising Windows support. **Fixed in 0.3.9** with a guarded `fcntl` / `msvcrt` fallback.
5. **Hidden Benchmark Assumptions Flagged Honestly:**
   - The 0.3.8 16-task benchmark used a deterministic `simulated_mocked_llm` (so turn count, `complete_source_included` early stop, and tool selection are deterministic policy simulations, not stochastic live LLM outputs).
   - `pallets/flask` profiled at `80` files (`small` tier), leaving true `medium` (`121–600` files) uncovered in 0.3.8. In 0.3.9 Phase 3, we added `pytest-dev/pytest` (`253` files, `2.63 MB`, `5,427` symbols, `23,119` edges) to verify true `medium`-tier generalization.
