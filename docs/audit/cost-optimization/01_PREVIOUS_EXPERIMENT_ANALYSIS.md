# 01 — Previous Experiment Analysis

**Date:** 2026-12-31  
**Programme:** GraphLox 0.3 — Adaptive Context & AI Cost Optimization  
**Primary Evidence Sources:**
- `/Users/asifrec/Desktop/graphlox-research/experiments/research_benchmark/v33_matched_bm25_claude/COST_AND_LATENCY_REPORT.md`
- `/Users/asifrec/Desktop/graphlox-research/experiments/research_benchmark/v33_matched_bm25_claude/RAW_API_USAGE.json`
- `/Users/asifrec/Desktop/graphlox-research/experiments/research_benchmark/v33_matched_bm25_claude/api_usage_ledger.jsonl`

---

## 1. Executive Summary

Forensic inspection of the completed `v33_matched_bm25_claude` evaluation (10 SWE-bench Verified tasks across Development and Validation, `claude-sonnet-5-6`, 72 total API requests, 0 errors, 0 fallbacks) reconciles the exact numbers behind GraphLox's historical token and cost performance:

1. **Clarifying the 5.24% / 5.30% input-token figure:** The historical ~5.24%–5.30% matched-pair input-token reduction (`88,661 → 84,015`) originated in the earlier **Django ADCO v1.2.1** benchmark, *not* the `v3.3` Claude Sonnet 5.6 matched evaluation.
2. **Exact `v3.3` Claude Sonnet 5.6 matched-evaluation usage:** Across the 10 matched tasks, `graphlox_v33` consumed **+6.44% more arm-only input tokens** than `bm25` (`147,385` vs `138,471`) while consuming **−2.44% fewer output tokens** (`55,152` vs `56,531`) and **−2 fewer total API calls** (`30` vs `32`).
3. **Total API spend was nearly identical, but cost per resolved task dropped −33.0%:**
   - Arm-only spend: `bm25` **\$0.842252** vs `graphlox_v33` **\$0.846290** (`+\$0.004038`, `+0.48%`).
   - Official task resolution: `bm25` **6/10 (60%)** vs `graphlox_v33` **9/10 (90%)**.
   - **Cost per resolved task (arm-only):** `bm25` **\$0.1404** vs `graphlox_v33` **\$0.0940** (**−33.0% reduction**).

---

## 2. Exact Verified Token & Cost Breakdown (`v33_matched_bm25_claude`)

Pricing applied in the recorded ledger: **\$2.00 / 1M input tokens**, **\$10.00 / 1M output tokens** (output includes `thinking_tokens`).

| Category | Requests | Errors | Input Tokens | Output Tokens | Thinking Tokens | Cache Read / Write | Cost (USD) | API Wait (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Shared Step 1 (`IssueAnalysis`, 10 tasks) | 10 | 0 | 7,340 | 5,872 | 661 | 0 / 0 | \$0.073400 | 50.2 |
| Dev — `bm25` (5 tasks) | 16 | 0 | 68,878 | 32,920 | 13,106 | 0 / 0 | \$0.466956 | 215.9 |
| Dev — `graphlox_v33` (5 tasks) | 14 | 0 | 75,389 | 30,425 | 12,133 | 0 / 0 | \$0.455028 | 196.6 |
| Val — `bm25` (5 tasks) | 16 | 0 | 69,593 | 23,611 | 11,387 | 0 / 0 | \$0.375296 | 166.8 |
| Val — `graphlox_v33` (5 tasks) | 16 | 0 | 71,996 | 24,727 | 12,346 | 0 / 0 | \$0.391262 | 173.2 |
| **TOTAL** | **72** | **0** | **293,196** | **117,555** | **49,633** | **0 / 0** | **\$1.761942** | **802.7** |

---

## 3. Spend Attribution by Token Type

| Cost Component | Tokens | Rate | Spend (USD) | Share of Total Spend |
|---|---:|---:|---:|---:|
| Input tokens (all 72 calls) | 293,196 | \$2.00 / 1M | \$0.586392 | **33.28%** |
| Output tokens (incl. 49,633 thinking) | 117,555 | \$10.00 / 1M | \$1.175550 | **66.72%** |
| Prompt cache read / write | 0 / 0 | — | \$0.000000 | **0.00%** |
| **Total** | **410,751** | — | **\$1.761942** | **100.00%** |

---

## 4. Key Takeaways

1. **Output & thinking tokens dominated API cost (`66.72%`),** because output tokens are priced **5× higher** than input tokens (`\$10/1M` vs `\$2/1M`) and `42.2%` of output tokens (`49,633 / 117,555`) were model thinking tokens.
2. **Input tokens accounted for only `33.28%` of total spend (`\$0.586392`),** so even a 5%–10% input-token reduction yields only a 1.7%–3.3% reduction in total bill unless paired with prompt caching and fewer retry/revision turns.
3. **Zero prompt caching was utilized (`0 / 0` across all 72 calls),** meaning every multi-step call (planning, patch generation, revision) paid 100% full input pricing on repeated repository and system context.
4. **Fixed token budget filling (`2,600` / `3,700` tokens) in `graphlox_v33`** caused `graphlox_v33` to fill its context window regardless of task simplicity, eliminating raw input-token savings vs `bm25`.
5. **Quality-adjusted cost efficiency was already strongly positive (`−33.0%` cost per resolved task)** because `graphlox_v33` achieved 9/10 resolutions vs 6/10 for `bm25` at practically identical total spend.
