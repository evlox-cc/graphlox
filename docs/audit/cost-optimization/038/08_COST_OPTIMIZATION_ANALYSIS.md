# 08 — Cost Optimization Analysis & Honest Financial Accounting (GraphLox 0.3.8)

**Source Data:** [cost_estimates.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/038/cost_estimates.json)  
**Pricing Snapshot:** `claude-sonnet-5-6` (`2026-12-31`, `$2.00/1M` input, `$2.50/1M` cache write, `$0.10/1M` cache read, `$10.00/1M` output)

---

## 1. Strict Metric Separation (Never Conflating Offline Estimates with Real Savings)

| Metric Class | Metric | GraphLox 0.3.8 Value | Measurement Source |
|---|---|---:|---|
| **Token Metric** | Raw input token reduction (Arm B vs A) | **`-60.55%`** | `tiktoken_exact` (offline simulation) |
| **Token Metric** | Total token reduction (in + out, Arm B vs A) | **`-60.32%`** | `tiktoken_exact` (offline simulation) |
| **Efficiency Metric** | Tool-call reduction (Arm B vs A) | **`-78.05%`** | Real MCP + baseline tool loop |
| **Offline Estimate (Non-Financial)** | Estimated cost delta — Arm B vs A (cache OFF) | **`-59.44%`** (`$0.01499` → `$0.00608`) | Offline formula on simulated turns |
| **Offline Estimate (Non-Financial)** | Estimated cost delta — Arm C vs A (cache ON) | **`-63.05%`** (`$0.01499` → `$0.00554`) | Offline formula on simulated turns |
| **Verified Financial** | Actual provider API spend | **Unavailable** | `0` paid API calls executed |
| **Verified Financial** | Verified financial savings (`USD` / `%`) | **Unavailable** | Awaits user-approved live run |

## 2. Per-Repository Offline Non-Financial Cost Estimates (`USD` / task)

| Repository | Arm A Baseline | 0.3.7 Fixed Compact | Arm B 0.3.8 (No Cache) | Arm C 0.3.8 (Cached) |
|---|---:|---:|---:|---:|
| `django/django` | `$0.01749` | `$0.01116` | `$0.00639` | `$0.00577` |
| `pallets/flask` | `$0.02213` | `$0.01203` | `$0.00707` | `$0.00644` |
| `polyglot_crm` | `$0.00406` | `$0.00751` | `$0.00284` | `$0.00326` |
| `psf/requests` | `$0.01627` | `$0.01039` | `$0.00801` | `$0.00669` |

> **Strict Policy Statement:** Offline cost estimates above are non-financial engineering projections only. Actual API billing depends on live model token generation, tool-call behavior, and real provider cache hit rates.
