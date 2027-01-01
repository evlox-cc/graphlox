# 03 — Cost Reduction Root Cause Analysis

**Date:** 2026-12-31  
**Question:** Why did GraphLox's prior retrieval and recall improvements not translate into lower total LLM API expenditure?

---

## 1. Verified Root Causes (Ranked by Dollar Impact)

### RC-1: Output & Thinking Tokens Dominate Total Bill (`66.72%` of spend)
- Under `claude-sonnet-5-6` pricing (`\$2.00/1M` input vs `\$10.00/1M` output), **1 output token costs as much as 5 input tokens**.
- Across all 72 calls in `v33_matched_bm25_claude`, input tokens cost **\$0.586392 (`33.28%`)** while output tokens cost **\$1.175550 (`66.72%`)**, of which `49,633` tokens (`42.2%` of output) were thinking tokens.
- **Implication:** Reducing raw input tokens alone has a mathematical ceiling of `33.28%` of total spend unless it also reduces retry/revision turns or unnecessary model verbosity.

### RC-2: Zero Prompt Caching Across Multi-Step Calls (`0 / 0` cache tokens)
- Every task invoked multiple sequential LLM calls (Step 1 `IssueAnalysis`, Step 2 `Plan`, Step 3 `Patch`, and optional `Revision` calls).
- Because the retrieved context was not partitioned into a deterministic **Stable Prefix** and **Dynamic Suffix**, and no cache breakpoints were used, **0 cache read tokens** and **0 cache write tokens** occurred across all 72 calls.
- Multi-step calls re-paid 100% full input pricing on overlapping repository structure and code snippets.

### RC-3: Fixed Budget-Filling Behavior Regardless of Task Complexity
- In `v3.3`, GraphLox filled fixed `2,600`–`3,700` token budgets even for single-file, localized symbol queries.
- Consequently, `graphlox_v33` actually sent **+6.44% more input tokens** than `bm25` (`147,385` vs `138,471`), completely offsetting the potential savings of more precise graph retrieval.

### RC-4: Overlapping / Duplicate Symbol Spans in Context Assembly
- In the offline 10-task polyglot ablation (Section 09), baseline GraphLox context assembly emitted **49 overlapping or duplicate symbol spans** across 10 tasks (e.g., an enclosing class span plus individual method spans within the same line range, or repeated definitions).
- Removing those duplicate/overlapping spans alone reduced context size by **−29.74%** (`2,254.3 → 1,583.8` tokens/task) with **0% recall loss (`100.0%` file recall preserved)**.

### RC-5: Unnecessary Repeated Retrieval Work on Unchanged Files
- Repeated queries against unchanged files recomputed and re-assembled identical context without content-hash validation, adding latency and risking subtle ordering drift that breaks prompt-cache prefixes.

---

## 2. Why Cost per Resolved Task Already Improved (`−33.0%`)

Even before 0.3 optimizations, `graphlox_v33` delivered a **−33.0% reduction in cost per resolved task** (`\$0.1404 → \$0.0940`) because:
- Official task resolution rose from **6/10 (60%)** to **9/10 (90%)**.
- Fewer failed patches meant **2 fewer revision calls** (`30` vs `32`) and **−2.44% fewer output tokens** (`55,152` vs `56,531`).

GraphLox 0.3 targets the remaining gap: **reducing per-call input tokens (`−29.74%` verified offline via deduplication + adaptive budgeting) AND enabling deterministic prompt-cache prefixes**, without sacrificing the recall that drives high task resolution.
