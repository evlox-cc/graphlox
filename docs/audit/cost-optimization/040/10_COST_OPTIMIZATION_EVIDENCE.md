# 10 — Cost Optimization Evidence & 6-Way Accounting Separation (0.3.10 Phase J)

**Source Data:** [cost_evidence.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/040/cost_evidence.json)  
**Paid API Calls:** `0` (`LIVE_EXECUTION_LOCKED = True`)

---

| Category | Metric | Value | Source / Status |
|---|---|---|---|
| **A. Offline Estimated Token Usage** | Raw input / total token / tool-call reduction (0.3.8 Arm B vs A) | **`-60.55%`** / **`-60.32%`** / **`-78.05%`** | `tiktoken` offline simulation |
| **B. Offline Estimated Financial Cost** | `claude-sonnet-5-6` non-financial projection | Arm A `$0.01499` → Arm B `$0.00608` (`-59.44%`) → Arm C `$0.00554` (`-63.05%`) | Offline formula (**non-financial**) |
| **C. Local Cache Reuse** | Warm retrieval hit latency & invalidation | `7.6-10.0 ms` P50; `5/5` mutations passed | Local GraphLox telemetry |
| **D. Actual Provider Prompt-Cache Reads** | `cache_read_input_tokens` | **Unavailable** | `0` paid calls |
| **E. Actual Provider Input/Output Usage** | `input_tokens` / `output_tokens` | **Unavailable** | `0` paid calls |
| **F. Actual Provider Financial Cost** | Verified USD billed & saved | **Unavailable** | `0` paid calls |

### Evidence Required to Establish Actual Financial Savings
User-approved live 3-arm execution (lifting LIVE_EXECUTION_LOCKED) capturing provider-reported usage.input_tokens, usage.output_tokens, usage.cache_creation_input_tokens, usage.cache_read_input_tokens, and billed USD cost across matched tasks.
