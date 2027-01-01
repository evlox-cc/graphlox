# 08 — Anthropic Prompt Caching Validation Plan

**Date:** 2026-12-31  
**Implementation:** `build_anthropic_cached_payload()` in [adaptive_context.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/adaptive_context.py)

---

## 1. Honest Status

- **Offline verified:** `build_anthropic_cached_payload()` places 3 `cache_control: {"type": "ephemeral"}` breakpoints (system prompt, last tool definition, stable repository prefix) and exceeds Anthropic's `1,024`-token minimum threshold on `100%` of Django tasks.
- **Live provider status (`NOT YET VERIFIED`):** Zero paid Anthropic calls were run in 0.3.2. Real `cache_creation_input_tokens` and `cache_read_input_tokens` must be verified in the future approved paid test.

## 2. Exact Future Live Verification Procedure

1. Verify current official `claude.com` pricing before Turn 1 (`claude-sonnet-5-6`: `\$2.00/MTok` base input, `\$2.50/MTok` 5m cache write, `\$0.10/MTok` cache read, `\$10.00/MTok` output).
2. Send Turn 1 with `cache_control: {"type": "ephemeral"}` on `[system, tools[-1], stable_repo_prefix]` (≥1,024 tokens) and assert `usage.cache_creation_input_tokens > 0`.
3. Send Turn 2 within 5 minutes reusing the identical prefix and assert `usage.cache_read_input_tokens > 0` and net input cost drop vs uncached Turn 2.
4. Record exact provider-reported `cache_creation_input_tokens`, `cache_read_input_tokens`, `request_id`, and calculated USD in `spend_ledger.jsonl`.
