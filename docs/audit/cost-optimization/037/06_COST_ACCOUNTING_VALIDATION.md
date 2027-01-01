# 06 — Cost Accounting & Budget Guard Validation (GraphLox 0.3.7)

**Date:** 2027-01-01  
**Verified Implementations:** `calculate_exact_cost_usd` & `ThreadSafeBudgetLedger` in [run_live_claude_032_validation.py](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/033/run_live_claude_032_validation.py), plus `calculate_provider_cost` in [adaptive_context.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/adaptive_context.py)

---

## 1. Exact Billing Formula Verification

Verified in `test_provider_cost_accounting_exactness_for_cache_write_and_read` ([test_v037_agent_cost_readiness.py](file:///Users/asifrec/Desktop/graphlox/tests/unit/product/test_v037_agent_cost_readiness.py)):

- Pricing snapshot (`claude-sonnet-5-6`, verified `2026-12-31`):
  - Uncached input: `\$2.00 / 1M`
  - Cache creation (`cache_creation_input_tokens`, 5-min ephemeral): `\$2.50 / 1M` (`1.25×`)
  - Cache read (`cache_read_input_tokens`): `\$0.10 / 1M` (`0.05×`, 95% discount)
  - Output: `\$10.00 / 1M`
- Cross-check between `run_live_claude_032_validation.calculate_exact_cost_usd` and `adaptive_context.calculate_provider_cost` on `{input: 1000, output: 500, cache_write: 2000, cache_read: 4000}`:
  - Both returned **`\$0.01240000`** (`exact match` to `1e-8`).
- **Malformed usage guard:** Negative, boolean, or missing `input_tokens`/`output_tokens` raise `MalformedUsageError` (never silently billed as `\$0`).
- **Budget ledger safety:** Pre-call worst-case reservation, 15% protected reserve, JSONL crash recovery, idempotent `request_id` deduplication, charged HTTP error settlement, and zero automatic retries all passed unit tests.

## 2. Subtle Accounting Audit Note (No Financial Inflation)

In `run_live_claude_032_validation.py` line 631, `totals["total_tokens"]` sums `input_tokens + output_tokens`, whereas Anthropic's `usage["input_tokens"]` excludes `cache_creation_input_tokens` and `cache_read_input_tokens`. Crucially, **`actual_cost_usd` is 100% exact** because `calculate_exact_cost_usd` bills all four token classes separately — when analyzing live transcripts later, total processed input tokens should always be reported as `input_tokens + cache_creation_input_tokens + cache_read_input_tokens`.
