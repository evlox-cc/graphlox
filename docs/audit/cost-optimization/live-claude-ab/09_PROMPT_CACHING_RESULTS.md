# 09 — Prompt Caching Results

**Date:** 2026-12-31  
**Source:** [spend_ledger.jsonl](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/live-claude-ab/spend_ledger.jsonl)

---

## 1. Provider-Reported Cache Usage Across All 36 HTTP-200 Requests

| Metric | Primary A/B (`A_baseline`) | Primary A/B (`B_graphlox`) | Pilot + `T4` Partial | **Total** |
|---|---:|---:|---:|---:|
| `cache_creation_input_tokens` | `0` | `0` | `0` | **`0`** |
| `cache_read_input_tokens` | `0` | `0` | `0` | **`0`** |
| Uncached `input_tokens` | `304,255` | `405,885` | `2,112` | **`712,252`** |
| Cache-related cost (USD) | `\$0.000000` | `\$0.000000` | `\$0.000000` | **`\$0.000000`** |

---

## 2. Why the Dedicated Phase 6 Caching Sub-Experiment Was Not Executed

- In the primary A/B comparison, `cache_control` was intentionally kept identical (`disabled`) across both arms so prompt caching did not confound the baseline vs. GraphLox comparison.
- By the end of `T4` Turn 1, cumulative actual spend reached **`\$1.676404`** against the **`\$1.70` operating cap** (`\$0.023596` remaining under the operating cap).
- Per mandatory safety rules (*"Stop immediately if the cumulative cost reaches the \$1.70 operating cap"* and *"Do not compromise the primary A/B experiment to investigate caching"*), the optional Phase 6 prompt-caching run was **not executed**.

## 3. Practical Implication Confirmed by Live Turn Data

Looking at the turn-by-turn input growth in `T1` and `T2` (e.g., `T2_B`: `2,063 → 7,157 → 8,486 → 11,397 → 33,911 → 47,146 → 50,232 → 56,778` input tokens across 8 turns), **multi-turn conversation history + tool schemas account for >80% of billed input tokens**. In a live multi-turn agent, enabling Anthropic ephemeral prompt caching (`cache_control: {"type": "ephemeral"}`, `\$0.10/MTok` cache read vs `\$2.00/MTok` base input — a **95% input discount on cached prefixes**) is structurally critical for offsetting MCP tool schema and context-block re-transmission costs.
