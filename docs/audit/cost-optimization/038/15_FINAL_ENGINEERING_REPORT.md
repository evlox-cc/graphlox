# 15 — GraphLox 0.3.8 Final Engineering Report

**Project:** GraphLox (Product Layer — Public Version `0.2.0` Unchanged)  
**Target Iteration:** GraphLox 0.3.7 → 0.3.8  
**Date:** 2027-01-01  
**Final Verdict:** **`PARTIALLY MET — REMAINING GAPS`** *(All offline engineering, repo-size adaptation, MCP schema, 5-mutation cache, security, Studio, and 256/256 test targets are MET; live paid provider financial verification remains strictly locked pending explicit user approval.)*

---

## 1. Executive Summary

GraphLox 0.3.8 directly resolves the small-repository retrieval-overhead regression exposed in 0.3.7 while simultaneously deepening token and tool-call reductions on small, high-density, and large repositories. Across a matched 4-repository, 16-task offline evaluation (`64` agent runs + `128` controlled ablation runs, using real GraphLox engines, real `TiktokenTokenizer`, real isolated code edits, and real automated tests):

- **Raw input tokens (Arm B vs Baseline):** **`-60.55%`** (`7066.2` → `2787.6` tokens; **`-42.67%`** better than matched 0.3.7).
- **Tiny Polyglot regression eliminated:** `polyglot_crm` moved from **`+114.25%`** (0.3.7) to **`-26.72%`** (0.3.8) while preserving `100%` multi-file dependency recall and `100%` real `pytest` task passes.
- **Tool calls & files opened:** **`-78.05%`** tool calls (`6.56` → `1.44`) and **`-89.04%`** files opened (`4.56` → `0.5`).
- **MCP schema overhead:** New `tool_profile="minimal"` (`80` tokens) cuts schema overhead **`-81.04%`** vs `compact` (`422` tokens) and **`-88.97%`** vs `full` (`725` tokens).
- **Cache, Security & Tests:** `5/5` cache invalidation mutations passed (including SQLite WAL mode), `6/6` security checks passed, `256/256` automated tests passed (`0` failures, `0` paid API calls).

## 2. Independent Verification of 0.3.7

- Verified `250/250` pre-0.3.8 tests (`246` unit + `4` integration) and confirmed all headline 0.3.7 benchmark deltas from `v037_e2e_agent_benchmark.json` (`-38.79%` raw input, `-73.33%` tool calls, `+25.74%` Polyglot regression).
- Identified and documented minor manual transcription drift in `037/04_CONTEXT_AND_TOKEN_ANALYSIS.md` (`sys/schema/out` sub-columns) and fixed the root cause in 0.3.8 by generating all 15 reports directly from machine-readable JSON artifacts.

## 3. Repository-Size Adaptation Results

- Built multi-factor `AdaptiveRetrievalOverheadEstimator` in [adaptive_strategy.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/adaptive_strategy.py) evaluating file count, total/avg code bytes, symbol count, edge density, language count, query complexity, and real tiktoken MCP schema costs.
- Every single repository tier achieved net raw input token reduction:
  - `polyglot_crm` (`tiny`, `14` files): `+114.25%` → **`-26.72%`**
  - `psf/requests` (`small`, `75` files): `-36.24%` → **`-51.48%`**
  - `pallets/flask` (`small` high-density, `80` files, `5,365` edges): `-45.96%` → **`-69.18%`**
  - `django/django` (`large`, `2,989` files): `-36.06%` → **`-64.65%`**

## 4. MCP Schema and Response Optimization Results

- Added `tool_profile="minimal"` (`1` tool: `get_task_context`, `80` tokens) and `tool_profile="adaptive"` to [mcp_server.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/mcp_server.py), preserving `"full"` (`10` tools) as default.
- Compact wire text formatting cuts serialization overhead **`-70.17%`** vs pretty-printed JSON (`3668` → `1094` tokens) while keeping `structuredContent` intact.

## 5. Context Intelligence Results

- Added `complete_source_included` sufficiency flag in [adaptive_context.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/adaptive_context.py) and MCP wire header (`complete=true`), eliminating redundant Turn-2 file re-reads when complete target bodies are already delivered.
- All 4 context modes (`minimal`, `balanced`, `deep`, `adaptive`) achieved `100.0%` recall across all 4 benchmark repositories.

## 6. End-to-End Coding-Agent Evaluation Results

- Across 16 tasks × 4 repositories (offline mocked LLM with real tools and real `TiktokenTokenizer`):
  - Arm A: `7066.2` raw input tokens, `6.56` tool calls, `4.56` files opened.
  - Arm B (0.3.8, cache OFF): `2787.6` raw input tokens (`-60.55%`), `1.44` tool calls (`-78.05%`), `0.5` files opened (`-89.04%`).
  - Arm C (0.3.8, cache ON): `2874.8` raw input tokens, `710.3` simulated cache-read tokens.

## 7. Coding-Agent Quality Results

- Strictly separated across all 16 tasks (Arm B):
  - **Retrieval success:** `100.0%` (`16/16`)
  - **Implementation success:** `100.0%` (`16/16`, `0` unnecessary files modified)
  - **Test / verification success:** `100.0%` (`16/16`, including real `pytest` on isolated Polyglot edits, runtime `dispatch_hook` check on Requests, and isolated SWE-bench `pallets/flask-5014` patch verification)
  - **Complete task success:** `100.0%` (`16/16`)

## 8. Provider Prompt Cache Readiness

- Anthropic `cache_control: {"type": "ephemeral"}` breakpoints (`system`, last `tool`, stable prefix / Turn-1 MCP context) and `1,024`-token threshold guard verified via `build_anthropic_cached_payload()` and unit tests.
- Honest multi-repo insight: `12/16` tasks exceed `1,024` tokens, and `7/16` reach Turn 3 cache reads in Arm C because 2-turn tasks with `complete_source_included=True` finish before a 3rd turn is needed. Live provider `cache_read_input_tokens` remains unverified (`0` paid calls).

## 9. Cost Optimization Analysis (Estimated vs Verified Financial Savings)

- **Raw input token reduction (Arm B vs A):** `-60.55%`
- **Total token reduction (Arm B vs A):** `-60.32%`
- **Offline non-financial estimated cost reduction (Arm B / Arm C vs A):** `-59.44%` / `-63.05%`
- **Actual provider API spend & verified financial savings:** **Unavailable** (strictly `0` paid API calls permitted in 0.3.8).

## 10. Runtime, Memory and Cache Validation

- Warm cache latency: **`9.1–10.4 ms` P50** and **`9.8–11.2 ms` P95** across all 4 repositories (including 2,989-file Django!).
- Upgraded WAL-aware blake2b graph fingerprint + explicit `index_repository()` cache eviction passed **`5 / 5`** cache invalidation mutations (modify, delete, rename, dependency edge change, full graph rebuild).

## 11. Security and Reliability Audit

- **`6 / 6`** security checks passed: path traversal blocked, symlink escape blocked, secret redaction verified across 5 token/credential formats, non-localhost HTTP API binding blocked, `LIVE_EXECUTION_LOCKED = True`, and pure STDIO JSON-RPC output.
- 6-thread concurrency test passed `12/12` parallel adaptive retrieval & strategy requests cleanly.

## 12. Studio and Telemetry Improvements

- Fixed missing `provider_cache_creation_tokens` / `provider_cache_read_tokens` in [telemetry.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/telemetry.py).
- Added `GET /api/cost-optimization/strategy` in [local_api.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/local_api.py).
- Upgraded Studio `AI Cost Optimization` view in [index.html](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/studio_ui/index.html) with Repository Profile, Adaptive Strategy, MCP Schema Overhead, Local-vs-Provider Cache separation, and honest `Unavailable` states for missing live financial data.

## 13. Ablation and Root-Cause Analysis

- 8-configuration controlled ablation (`128` runs) proved minimal 1-tool MCP + `complete_source_included` turn elimination + adaptive repo-size strategy together drive the complete gain.
- Ablation caught and fixed a real double-compression bug on tiny repos (`budget=750` + `mode="minimal"`), turning `polyglot_crm` from `+11.66%` into solid net negative token reduction.

## 14. Regression and Backward Compatibility Verification

- **`256 / 256` tests PASSED** (`252` unit + `4` integration, `+6` new 0.3.8 tests, `0` failures, `0` skipped, `0` weakened tests).
- Public package version `0.2.0` unchanged; default `tool_profile="full"` preserved; frozen research and historical `031–037` reports untouched.

## 15. Remaining Gaps and Honest Limitations

1. **No Live Paid LLM Verification Yet:** By strict 0.3.8 policy (`0` paid API calls, `LIVE_EXECUTION_LOCKED = True`), real Claude API billing, real provider `cache_read_input_tokens`, and real LLM coding accuracy remain **unverified** until a future user-approved live 3-arm run is authorized.
2. **Cold First-Query Latency on Large Repos:** On 2,989-file Django, first-query O(1) index build gives Cold P95 = `3835.95 ms` (`~491 ms` P50, `~10.4 ms` warm P50). Persisting the lightweight retrieval index to SQLite could cut cold first-query latency below `500 ms`.
3. **Medium-Tier (`200–600` file) Multi-Language Live Repo Coverage:** `pallets/flask` had high graph density (`5,365` edges) but profiled at `80` files (`small` tier). Adding a `300–500` file polyglot repository in the next validation cycle will tighten medium-tier calibration.

## 16. Final Recommendation for Future User-Approved Live Validation

GraphLox 0.3.8 is **technically ready** for a small, budget-capped, user-approved live 3-arm Claude validation experiment (`A_baseline` vs `B_graphlox_038` adaptive vs `C_graphlox_038_cached`) using the existing locked harness (`run_live_claude_032_validation.py`), upgraded to wire `AdaptiveRetrievalOverheadEstimator` + `tool_profile="minimal"` / `"adaptive"` once the user explicitly approves live spend.

**Final Status:** **`PARTIALLY MET — REMAINING GAPS`**
