# 02 — Experiment Harness Audit

**Date:** 2026-12-31  
**Audited Harnesses:**
- Existing scratch runner: `/Users/asifrec/.gemini/antigravity/brain/de7bc49b-7855-47d9-81cb-bae5dd927150/scratch/run_live_claude_ab.py`
- New preflight runner: [run_live_claude_032_validation.py](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/033/run_live_claude_032_validation.py)

---

## 1. Audit Checklist Against Live Validation Requirements

| Requirement | Existing `run_live_claude_ab.py` | Required Fix Before Live Execution |
|---|---|---|
| 3 experimental arms (`A` baseline, `B` 0.3.2, `C` 0.3.2 cached) | **FAIL** (only 2 arms in primary loop; caching was a separate single-task stub) | Wire all 3 arms cleanly in `run_live_claude_032_validation.py` with Latin-square arm order. |
| GraphLox 0.3.2 compact MCP (`tool_profile="compact"`) | **FAIL** (instantiated default `tool_profile="full"` with 10-tool schema) | Instantiate `GraphLoxProductMCPServer(svc, tool_profile="compact")` (`416` tiktoken tokens). |
| Adequate output token capacity (no truncation) | **FAIL** (`MAX_OUTPUT_TOKENS = 1200` truncated `5/6` runs before final text!) | Use `1,200` on tool turns and **`3,000`** on the final synthesis turn; persist full message transcripts. |
| Exact provider usage (`input`, `output`, `cache_creation`, `cache_read`, `request_id`, `returned_model`) | **PASS** | Retain & also ingest idempotently into `TelemetryStore` via `request_id`. |
| Persistent spend ledger + fail-closed budget guard | **PASS** | Retain sequential execution, `0` automatic retries, and explicit `--i-approve-paid-api-spend` gate. |
| Independent quality evaluation | **PARTIAL** (only saved `final_answer` string) | Persist full turn transcripts + cited-file verification against `django_snapshot_ab`. |

## 2. Harness Readiness Verdict

**NOT READY — FIXES REQUIRED** before the first paid API call: the 3-arm execution loop (with `tool_profile="compact"`, `max_tokens=3000` final turn, Arm C `cache_control` breakpoints, and full transcript persistence) must be unlocked and unit-tested with mocked HTTP responses in `run_live_claude_032_validation.py` before live execution.
