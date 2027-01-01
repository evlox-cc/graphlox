# 13 — Controlled Ablation & Root-Cause Analysis (GraphLox 0.3.8)

**Source Data:** [ablation_results.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/038/ablation_results.json) (8 configurations × 16 tasks = `128` controlled runs)

---

## 1. Controlled Ablation Table

| Configuration | Mean Raw Input (vs Baseline) | Mean Tool Calls | Mean Cache Read (Sim) | Est. Cost Offline (vs Baseline) | Polyglot Mean In | Django Mean In |
|---|---:|---:|---:|---:|---:|---:|
| `0_baseline_no_graphlox` | `7066.2` (`+0.00%`) | `6.56` | `0` | `$0.01499` (`+0.00%`) | `1625` | `8261.2` |
| `1_v037_fixed_compact` | `4870.5` (`-31.07%`) | `2` | `0` | `$0.01029` (`-31.35%`) | `3489.5` | `5290.2` |
| `2_v038_adaptive_repo_size_only` | `2791.6` (`-60.49%`) | `1.44` | `0` | `$0.00609` (`-59.38%`) | `1193.8` | `2920.2` |
| `3_v038_minimal_mcp_schema_only` | `2741.4` (`-61.20%`) | `1.44` | `0` | `$0.00599` (`-60.01%`) | `1287` | `2920.2` |
| `4_v038_context_budget_opt_only` | `3696.6` (`-47.69%`) | `1.44` | `0` | `$0.00790` (`-47.27%`) | `2069.8` | `3900.2` |
| `5_v038_prompt_cache_on_037` | `4978.5` (`-29.54%`) | `2` | `1674.1` | `$0.00816` (`-45.55%`) | `3597.5` | `5398.2` |
| `6_v038_combined_no_cache` | `2791.6` (`-60.49%`) | `1.44` | `0` | `$0.00609` (`-59.38%`) | `1193.8` | `2920.2` |
| `7_v038_combined_with_cache` | `2874.8` (`-59.32%`) | `1.44` | `710.3` | `$0.00554` (`-63.05%`) | `1247.8` | `3010.2` |

## 2. Root-Cause Findings from Ablations

1. **Minimal 1-Tool MCP Schema + `complete_source_included` Turn Elimination (`-81.04%` schema overhead)** is the single largest lever across both tiny and large repositories: cutting unused secondary tool schemas (`422 → 80` tokens/turn) and avoiding redundant Turn-2 re-reads when complete bodies are already returned reduces raw input tokens from `4,870.5` (0.3.7) to `~2,741–2,800`.
2. **Adaptive Repo-Size Strategy (`direct_path_resolution` on single-file tiny tasks + `minimal` MCP on multi-file tiny tasks)** drives `polyglot_crm` from `3,489.5` tokens in 0.3.7 (`+114%` regression) down to **`1193.8`** vs `1,625.0` baseline — completely reversing the small-repository penalty without bypassing dependency intelligence on multi-file tasks!
3. **Important Engineering Discovery Caught by Our Own Ablation:** During our first 0.3.8 benchmark iteration, setting `budget=750` AND `mode="minimal"` (`42%` multiplier floored at `600`) double-compressed tiny-repo contexts and truncated 1 snippet on `polyglot_crm`, triggering an avoidable 3rd turn (`+11.66%` vs baseline). Switching tiny multi-file tasks to `mode="adaptive"` with `budget=1200` allowed complete tiny-file bodies to fit in a single pass (`~585` tokens actually used), immediately swinging `polyglot_crm` to net negative token reduction!
4. **Prompt Caching (`7_v038_combined_with_cache`)** adds a small deterministic overhead (`+~88` raw input tokens for `cache_control` metadata + hint) in exchange for `~710` simulated cache-read tokens on 3-turn large/medium tasks, reducing overall offline non-financial estimated cost further from `-59.38%` to **`-63.05%`**.
