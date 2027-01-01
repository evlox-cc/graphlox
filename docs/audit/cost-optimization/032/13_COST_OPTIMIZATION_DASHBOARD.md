# 13 — Cost Optimization Dashboard Audit

**Date:** 2026-12-31  
**Target:** [index.html](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/studio_ui/index.html) (`renderCostOptimization`) & `GET /api/cost-optimization`

---

## 1. Audited Metrics & Provenance Labels

- **Estimated context tokens:** Explicitly badged `Estimated tokens` with note *"Not equivalent to billed input tokens"*.
- **Actual provider usage (`input`, `output`, `cache_creation`, `cache_read`, `actual_api_cost_usd`, `cost/task`):** Badged `Actual provider usage` when records exist in `provider_usage_records`, and `Unavailable` (`None`) when empty — never fabricated as `0`.
- **GraphLox telemetry:** Observed sessions, MCP calls, optimization runs, tokens before/after, duplicate symbols/relationships removed, cache reuse hits, stable prefix tokens, and retrieval latency (`ms`).
- **Baseline vs GraphLox cost comparison:** Only enabled when matched baseline and GraphLox provider usage records exist.
