# 05 — Provider Cache Readiness & Three-Arm Experiment Verification (GraphLox 0.3.7)

**Date:** 2027-01-01  
**Verified Runner:** [run_live_claude_032_validation.py](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/033/run_live_claude_032_validation.py) (`LIVE_EXECUTION_LOCKED = True`, `0` paid API calls executed)

---

## 1. Three-Arm Parity Audit (A vs B vs C)

| Check | Arm A (`A_baseline`) | Arm B (`B_graphlox_032`) | Arm C (`C_graphlox_032_cached`) | Verified |
|---|---|---|---|---|
| **Tools exposed** | 3 baseline (`list_directory`, `search_files`, `read_file`) | 3 baseline + 5 GraphLox 0.3.6 compact MCP tools | Identical to Arm B | **PASS** |
| **System prompt** | `SYSTEM_PROMPT_BASE` | `SYSTEM_PROMPT_BASE + GRAPHLOX_ADDON` | Identical to Arm B (wrapped with `cache_control`) | **PASS** |
| **Anthropic `cache_control` breakpoints** | `0` | `0` | `3` (`system`, last `tool`, first GraphLox MCP `tool_result`) | **PASS** |
| **Temperature omitted** (`claude-sonnet-5-6` HTTP 400 guard) | Yes | Yes | Yes | **PASS** |
| **Live execution lock** | `LIVE_EXECUTION_LOCKED = True` | `LIVE_EXECUTION_LOCKED = True` | `LIVE_EXECUTION_LOCKED = True` | **PASS** |

## 2. Exact Minimum-Cacheable-Token (`1,024`) Readiness Finding

Measuring serialized Arm C payloads with `TiktokenTokenizer` across all 6 tasks revealed an important operational nuance:
- **Turn 1 prefix (`system` + `8 tools`):** **`967` tokens** (`57` tokens *below* Anthropic's `1,024`-token minimum cacheable threshold). On Turn 1 alone, Anthropic will not create a cache entry from `system + tools`.
- **Turn 2+ prefix (`system` + `8 tools` + first GraphLox MCP `tool_result`):** **`1,543` tokens minimum** (`2,628.5` mean on Django, `2,198.0` on Requests, `1,579.5` on Polyglot) — **100% of tasks exceed `1,024` tokens on Turn 2**, activating cache creation on Turn 2 and cache reads on Turn 3+!
- **Preflight check output:** `PREFLIGHT_OK (0 paid API calls executed)` — Django snapshot verified, 5 compact MCP tools (`416` tokens), 6 configured tasks (2 dev, 4 held-out), expected 3-arm cost estimate `\$2.3715` (worst-case `\$7.4460`).

## 3. Live Provider Evidence Boundary

All `cache_creation_input_tokens` and `cache_read_input_tokens` values in `v037_e2e_agent_benchmark.json` are explicitly labeled `mock` (`provider_verified: False`). Real financial savings and live provider cache hit rates can **only** be claimed after explicitly unlocking and executing the live 3-arm Claude validation experiment.
