# 05 — Context Optimization Research

**Date:** 2026-12-31  
**Programme:** GraphLox 0.3 — Adaptive Context & AI Cost Optimization

---

## 1. Optimization Levers Investigated

We evaluated six distinct, composable context-optimization mechanisms in isolation and in combination, measuring both **token reduction** and **expected-file recall preservation**:

| Mechanism | Design Hypothesis | Verified Offline Outcome (10 Polyglot Tasks) | Verdict |
|---|---|---|---|
| **1. Aggressive Minimal Symbol Truncation (`B_minimal_symbol`)** | Cutting budget sharply and emitting only tight symbol bodies will save ~50% tokens. | `−48.66%` tokens (`2,254.3 → 1,157.3`), **but file recall collapsed from `100.0%` to `29.4%`**. | **REJECT as default.** Naive truncation destroys recall and would increase LLM retries and total API cost. |
| **2. Adaptive Budget Sizing (`C_adaptive_budget`)** | Scale context budget dynamically by task complexity (`localized` / `feature` / `cross-module`). | `−10.15%` tokens (`2,254.3 → 2,025.5`), file recall `94.1%`. | **KEEP with recall guardrails.** Useful for simple queries when combined with deduplication. |
| **3. Balanced Dependency Selection (`D_balanced_deps`)** | Prune redundant/low-signal dependency edges while retaining primary callers/callees. | `−9.56%` tokens (`2,254.3 → 2,038.7`), **`100.0%` file recall preserved**. | **KEEP.** Safe, lossless context tightening. |
| **4. Overlapping Span & Symbol Deduplication (`E_dedup_only`)** | Merge or suppress overlapping `[start_line..end_line]` spans per file (e.g., class + inner method overlap) and duplicate dependency edges. | **`−29.74%` tokens (`2,254.3 → 1,583.8`), `100.0%` file recall preserved**, removing **49 duplicate spans** across 10 tasks. | **PRIMARY LEVER (KEEP).** Highest lossless token reduction by a wide margin. |
| **5. Content-Hash-Validated Reuse (`F_reuse_second_pass`)** | Cache assembled context keyed by task, mode, budget, graph revision, and per-file SHA-256 hashes; invalidate immediately on any file mutation. | **`10/10` reuse hits** on unchanged repo, latency reduced from `10.93 ms → 7.67 ms` (`−29.8%`), **`100%` invalidation accuracy on file edit**. | **KEEP.** Eliminates redundant assembly and guarantees deterministic prefix stability. |
| **6. Deterministic Cache-Friendly Prefix Ordering (`G_cache_prefix_only`)** | Partition output into canonical sorted `[STABLE PREFIX]` + `[DYNAMIC SUFFIX]` for LLM prompt caching. | `−4.84%` tokens, `100.0%` file recall, **`896.7`–`1,008.5` deterministic stable prefix tokens** with SHA-256 fingerprint. | **KEEP.** Essential structural enabler for provider prompt caching. |

---

## 2. Core Research Finding

**Deduplication (`−29.74%` tokens at `100.0%` recall) dominates naive truncation (`−48.66%` tokens at `29.4%` recall).**

This confirms the central principle of GraphLox 0.3: **never optimize token counts independently of recall/correctness.** Eliminating structural redundancy (overlapping spans, duplicate dependency edges, and repeated boilerplate) removes nearly one-third of context tokens with zero loss in expected-file coverage, whereas naive budget slashing catastrophically drops relevant files.
