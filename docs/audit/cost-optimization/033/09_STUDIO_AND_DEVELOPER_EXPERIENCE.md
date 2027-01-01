# 09 — Studio & Developer Experience (0.3.3)

**Date:** 2026-12-31  
**Modified File:** [index.html](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/studio_ui/index.html)

---

## 1. Six-Category Transparency Separation in GraphLox Studio

Updated `renderCostOptimization()` so developers can never mistake local estimates for real provider bills:
1. **Estimated token usage:** Badged `Estimated (non-financial)` with subtitle *"Local estimate only · Not billed API tokens"*.
2. **Actual provider usage:** Badged `Actual provider usage` (or `Unavailable` when absent) showing exact `provider_input_tokens / provider_output_tokens`.
3. **Provider-side cache reads & writes:** Shown explicitly as `Provider cache W/R` (never conflated with local reuse).
4. **Local cache reuse:** Shown in the separate `Context Optimization` card (`GraphLox telemetry` badge) as `Cache reuse hits`.
5. **Estimated savings (tokens):** Shown as `Tokens before → after` inside local `Context Optimization` (`GraphLox telemetry`).
6. **Verified financial savings:** Badged `Verified financial` (or `Unavailable` when absent) showing `Verified API Spend`, `Cost/task`, and `Verified savings` ONLY when matched actual provider records exist.
