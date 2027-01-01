# 07 — Prompt Cache Verification Plan

**Date:** 2026-12-31  
**Target Arm:** `C_graphlox_032_cached` (compared directly against `B_graphlox_032` with `cache_control = OFF`)

---

## 1. Evidence Required to Prove Provider-Side Prompt Caching

A local stable prefix or `cache_control` JSON header is **NOT** proof of caching. Provider-side caching is proven ONLY when the Anthropic Messages API response `usage` object reports:
1. **Turn 1 (Cache Write):** `usage.cache_creation_input_tokens > 0` (must exceed `1,024`-token minimum cacheable prefix across `[system, tools[-1], Turn-1 MCP tool_result]`).
2. **Turn 2+ (Cache Read, within 5-min TTL):** `usage.cache_read_input_tokens > 0` on subsequent turns of the same task.
3. **Net Cost Reduction:** `Arm C actual_cost_usd < Arm B actual_cost_usd` after accounting for the `1.25×` cache-write premium (`\$2.50/MTok`) and `0.05×` cache-read rate (`\$0.10/MTok`).

## 2. Failure & Non-Hit Handling

- If `cache_creation_input_tokens == 0` or `cache_read_input_tokens == 0` in Arm C, record `0` honestly, report that provider-side caching did **not** trigger, and never substitute estimated cache discounts.
