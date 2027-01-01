# 07 — Actual API Cost Accounting

**Date:** 2026-12-31  
**Modified Files:** [adaptive_context.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/adaptive_context.py), [telemetry.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/telemetry.py), [service.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/service.py)  
**Machine-Readable Evidence:** [cost_accounting_validation.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/031/cost_accounting_validation.json)

---

## 1. Defects Fixed in 0.3.1

1. **Corrected `claude-sonnet-5-6` cache-read rate:** Updated `PRICING_SNAPSHOTS["claude-sonnet-5-6"]["cache_read_per_1m"]` from `0.20` → **`0.10`** (verified on `claude.com`, `2026-12-31`) and added `claude-haiku-5-5` & `claude-opus-5-6`.
2. **Idempotent `request_id` deduplication:** `TelemetryStore.record_provider_usage()` now derives a deterministic `usage_id` (`req_<sha256[:16]>`) when `request_id` is supplied and skips duplicate inserts, preventing accidental double-counting of API spend.
3. **Strict `None` / `Unavailable` discipline:** Unpriced models return `total_cost_usd = None` (`priced = False`), and empty provider tables report `None` (`Unavailable` in Studio) — never fabricating `0.0`.
4. **Precision upgraded to 8 decimal places** (`round(val, 8)`) so sub-cent API calls (e.g., `\$0.000160`) are never rounded away.

## 2. Verified Validation Results

- `claude-sonnet-5-6` (`100K` in, `5K` out, `20K` cache write, `80K` cache read) = `\$0.20 + \$0.05 + \$0.05 + \$0.008` = **`\$0.30800000`** (`PASS`).
- Unknown model returns `total_cost_usd = None` (`PASS`).
- Posting duplicate `request_id="req_dedup_test_1"` twice returned the same `usage_id` and recorded `1,000` input tokens (not `2,000`) (`PASS`).
