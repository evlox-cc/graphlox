# 05 — Adaptive Context Budget Optimization

**Date:** 2026-12-31  
**Modified File:** [adaptive_context.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/adaptive_context.py)

---

## 1. Fixing the 0.3 `minimal` Mode Recall Collapse

In GraphLox 0.3, `minimal` mode slashed token budget blindly to `30%`, causing expected-file recall to collapse from `100.0%` to **`29.4%`** on the polyglot fixture.

## 2. Implemented 0.3.1 Budget Allocation & Recall Guardrail

1. **Multi-factor `estimate_adaptive_budget()`:** Incorporates `mode`, `task_category`, `repo_file_count` (`1.05×` scaling for repositories with `≥500` files), and `anchor_count`.
2. **Recall Guardrail in `format_cache_friendly_context()`:**
   - Always renders the compact **Relevant Files & Symbols** index (`file_path:start-end`, symbol, reason) and **Established Dependencies** BEFORE allocating tokens to full source bodies.
   - Dynamically caps per-snippet source body lines (`18` lines tight / `28` lines multi-file / `40` lines focused) and falls back to a `10`-line signature excerpt before dropping a body, so no giant class can starve companion files.

## 3. Verified Django Mode Comparison (8 Tasks)

| Mode | Mean MCP Est. Tokens | Mean Expected-File Recall | Recall Drop vs Adaptive |
|---|---:|---:|---:|
| `adaptive` (0.3.1) | `1,715.38` | **`81.25%`** | `0.00 pp` |
| `minimal` (0.3.1 recall-safe) | **`950.50`** *(−44.6% vs adaptive)* | **`81.25%`** | **`0.00 pp`** *(eliminated 0.3 collapse!)* |
