# 07 — Provider Prompt Cache Readiness & Breakpoint Verification (GraphLox 0.3.8)

**Source Data:** [cache_validation.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/038/cache_validation.json)  
**Verified Implementations:** `build_anthropic_cached_payload()` in [adaptive_context.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/adaptive_context.py) and `run_three_arm_task()` in [run_live_claude_032_validation.py](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/033/run_live_claude_032_validation.py)

---

## 1. Breakpoint Structure & Official 1,024-Token Threshold Check

- **Anthropic Minimum Cacheable Prefix (`claude-sonnet-5-6`):** `1,024` tokens.
- **Verified Breakpoint Placement:**
  1. Stable `system` block (`cache_control: {"type": "ephemeral"}`)
  2. Last `tools` definition (`cache_control: {"type": "ephemeral"}`)
  3. Stable repository prefix / Turn-1 MCP context block (`cache_control: {"type": "ephemeral"}`)
- **Payload Builder Check (`build_anthropic_cached_payload`):**
  - `combined_cacheable_tokens`: `1451` (`>= 1024`, `cache_eligible: True`)
  - `breakpoints_count`: `3`
  - `provider_verified`: **`False`** (remains `False` until a real live Anthropic response returns `cache_read_input_tokens > 0` or `cache_creation_input_tokens > 0`!)

## 2. Honest Multi-Repo Cache Eligibility Finding in Arm C

- Across the 16 tasks in Arm C (`C_graphlox_038_cached`):
  - **Cache-eligible tasks (`prefix >= 1,024` tokens):** `14 / 16`
  - **Simulated cache-hit tasks (multi-turn tasks that reached Turn 3 after Turn 2 write):** `7 / 16`
  - **Key Insight:** Because GraphLox 0.3.8 now solves many tiny/small tasks in **2 turns** (via `direct_path_resolution` or `complete_source_included=True`) with total prefixes `< 1,024` tokens, **provider prompt caching activates primarily on multi-turn medium/large tasks** (`3+` turns, prefix `>= 1,024`). On tiny 2-turn tasks, avoiding the extra turn saves far more tokens than prompt caching ever could!
- **Real Provider Cache Verification Status:** **Not yet live-verified** (`0` paid API calls executed; `LIVE_EXECUTION_LOCKED = True`).
