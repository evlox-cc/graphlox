# 09 — Actual API Cost Accounting Verification

**Date:** 2026-12-31  
**Machine-Readable Evidence:** [cost_accounting_validation.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/032/cost_accounting_validation.json)

---

## 1. Verified Cost-Accounting Invariants

| Check | Result | Evidence |
|---|---|---|
| `claude-sonnet-5-6` (`100K` in, `5K` out, `20K` cache W, `80K` cache R) | **`\$0.30800000`** | `\$0.20 + \$0.05 + \$0.05 + \$0.008` (`PASS`) |
| `claude-haiku-5-5` (`100K` in, `5K` out, `20K` cache W, `80K` cache R) | **`\$0.01580000`** | `\$0.01 + \$0.0025 + \$0.0025 + \$0.0008` (`PASS`) |
| Unknown/unpriced model | **`None` (`priced=False`)** | Never fabricates `0.0` (`PASS`) |
| Duplicate `request_id` ingestion (`dedup_032` posted twice) | **Same `usage_id`, `1,000` tokens** | Prevents double-counting API spend (`PASS`) |
| Empty provider usage table | **`None` (`Unavailable`)** | Strictly separated from `Estimated tokens` (`PASS`) |
