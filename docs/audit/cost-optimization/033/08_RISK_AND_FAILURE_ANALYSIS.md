# 08 — Risk & Failure Analysis

**Date:** 2026-12-31

---

## 1. Risk Register & Mitigations

| Risk | Likelihood | Impact | Mitigation Built into Protocol |
|---|---|---|---|
| **Remaining Anthropic balance < approved cap** (prior run spent `\$1.676404` of `~\$2.90`, leaving `~\$1.22` unless topped up) | High | Run halts with HTTP 400/402 mid-experiment | User MUST verify balance in Anthropic Console before approving cap; `\$1.00` cap runs 2 matched 3-arm tasks (`\$0.79` expected). |
| **Claude ignores MCP tools (`0` MCP calls)** as happened on `T3` in `live-claude-ab` | Medium | Invalidates GraphLox attribution for that task | Explicit instruction to start with `graphlox_get_task_context`; strict attribution rule excludes `0`-MCP runs from GraphLox savings. |
| **Output truncation (`stop_reason = max_tokens`)** | Low *(mitigated)* | Unscorable empty final answer | Final synthesis turn cap raised from `1,200 → 3,000` tokens; full conversation transcript saved on every turn. |
| **API HTTP error / timeout** | Low | Partial spend or incomplete run | `0` automatic retries; log error & any billed cost in `spend_ledger.jsonl`; check remaining budget before deciding whether to continue. |
| **Small sample size (`2–6` tasks)** | Certain | Cannot claim statistical significance | Explicitly report task-level results and state statistical generalization is limited. |
