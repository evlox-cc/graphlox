# 07 — Token and Cost Accounting Specification

**Date:** 2026-12-31  
**Implementation:**
- `PRICING_SNAPSHOTS` & `calculate_provider_cost()` in [adaptive_context.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/adaptive_context.py)
- `TelemetryStore` schema v2 in [telemetry.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/telemetry.py)

---

## 1. Strict Metric Provenance Rules

To prevent misleading or fabricated savings claims, every token and cost metric in GraphLox 0.3 carries an explicit `measurement_source` label:

| Source Label | Meaning | Allowed Fields |
|---|---|---|
| `GraphLox telemetry` | Directly measured by GraphLox during local indexing/retrieval | `latency_ms`, `files_included`, `symbols_included`, `duplicate_symbols_removed`, `cache_reuse_hit`, `stable_prefix_sha256` |
| `Estimated tokens` | Local deterministic token approximation (`max(1, len(text) // 4)`) | `baseline_estimated_tokens`, `optimized_estimated_tokens`, `estimated_tokens_saved`, `stable_prefix_tokens` |
| `Actual provider usage` | Exact token & cost fields returned by an LLM provider API response and ingested via `POST /api/cost-optimization/usage` | `prompt_tokens`, `completion_tokens`, `thinking_tokens`, `cache_read_tokens`, `cache_write_tokens`, `actual_cost_usd` |
| `Unavailable` | No provider usage records exist in telemetry | Cost/provider fields return `null` / `"Unavailable"` — **never `0.0` or fabricated savings** |

---

## 2. Dated Pricing Snapshots (`PRICING_SNAPSHOTS`)

Provider pricing changes over time. GraphLox stores **explicitly dated pricing snapshots** (`effective_date: "2026-12-31"`) in `adaptive_context.py` rather than unlabeled magic constants, covering:
- `anthropic/claude-sonnet-5-6` (`\$2.00/1M` input, `\$10.00/1M` output, `\$0.20/1M` cache read, `\$2.50/1M` cache write — matching the verified `v33_matched_bm25_claude` ledger)
- `anthropic/claude-sonnet-4-5` (`\$3.00/1M` input, `\$15.00/1M` output, `\$0.30/1M` cache read, `\$3.75/1M` cache write)
- `openai/gpt-4o` (`\$2.50/1M` input, `\$10.00/1M` output, `\$1.25/1M` cache read)
- `local/ollama` (`\$0.00` API cost — local compute)

`calculate_provider_cost()` computes cost using exact token counts (`prompt_tokens`, `completion_tokens`, `cache_read_tokens`, `cache_write_tokens`) and returns `None` if the model has no known pricing snapshot (never silently guessing a price).

---

## 3. Database Schema v2 (`TelemetryStore`)

Extended the existing SQLite telemetry database (`TELEMETRY_SCHEMA_VERSION = 2`) with two non-destructive tables:
1. `optimization_metrics`: records per-retrieval `mode`, `task_complexity`, `baseline_estimated_tokens`, `optimized_estimated_tokens`, `estimated_tokens_saved`, `stable_prefix_tokens`, `stable_prefix_sha256`, `duplicate_symbols_removed`, `duplicate_edges_removed`, `cache_reuse_hit`, `latency_ms`, and `measurement_source`.
2. `provider_usage_records`: records per-call `provider`, `model`, `prompt_tokens`, `completion_tokens`, `thinking_tokens`, `cache_read_tokens`, `cache_write_tokens`, `actual_cost_usd`, `pricing_snapshot_date`, and `measurement_source`.
