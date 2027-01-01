# 06 — Anthropic Prompt Caching Design

**Date:** 2026-12-31  
**Implementation:** `build_anthropic_cached_payload()` & `get_stable_repo_prefix()` in [adaptive_context.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/adaptive_context.py)

---

## 1. Official Anthropic Pricing & Mechanics Verified (`2026-12-31`, `claude.com`)

| Model | Base Input | Base Output | Cache Write (5m TTL) | Cache Read (Hit) | Min Cacheable Tokens |
|---|---:|---:|---:|---:|---:|
| `claude-sonnet-5-6` | `\$2.00/MTok` | `\$10.00/MTok` | `\$2.50/MTok` (`1.25×`) | **`\$0.10/MTok`** (`0.05×`, 95% off) | `1,024` |
| `claude-haiku-5-5` *(≤100K)* | `\$0.10/MTok` | `\$0.50/MTok` | `\$0.125/MTok` | `\$0.01/MTok` | `1,024` |
| `claude-opus-5-6` | `\$4.00/MTok` | `\$20.00/MTok` | `\$5.00/MTok` | `\$0.20/MTok` | `1,024` |

## 2. Implemented Prompt-Cache Request Builder

`build_anthropic_cached_payload()` cleanly separates static cacheable blocks from per-turn dynamic content and places `cache_control: {"type": "ephemeral"}` at three breakpoints:
1. Stable system prompt block (`system[0]`).
2. Last MCP tool definition (`tools[-1]`) — caching the entire tool schema block across turns.
3. Stable repository context block (`messages[0].content[0]`) separated from the dynamic task prompt (`messages[0].content[1]`).

## 3. Offline Verification & Honest Live Status

- **Verified offline across all 8 Django tasks:** `100.0%` (`8/8`) exceeded Anthropic's `1,024`-token minimum cacheable threshold (mean `2,449.0` combined cacheable tokens across 3 breakpoints) with deterministic `stable_prefix_sha256`.
- **Honest status (`provider_verified: False`):** No paid Anthropic calls were run in 0.3.1, so actual provider-reported `cache_creation_input_tokens` and `cache_read_input_tokens` remain **unverified live** until an explicitly authorized paid validation run executes.
