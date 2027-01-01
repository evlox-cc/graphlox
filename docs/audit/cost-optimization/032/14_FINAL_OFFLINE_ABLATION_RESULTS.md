# 14 — Final Offline Ablation Results

**Date:** 2026-12-31  
**Machine-Readable Evidence:** [expanded_benchmark_results.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/032/expanded_benchmark_results.json), [ranking_ablation_results.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/032/ranking_ablation_results.json), [mcp_payload_comparison.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/032/mcp_payload_comparison.json)

---

## 1. Four-Arm Progression on `django/django` (`2,989` Indexed Files)

| Arm | Dataset | Mean Tokens | Recall | Precision | Mean MRR | Mean Deps | Cold (ms) | Warm (ms) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| **A: Ordinary Exploration Baseline** | Dev 8 | `6,471.5` *(est)* | `100.0%` *(oracle)* | — | — | `0` | — | — |
| **B: Existing GraphLox 0.3** | Dev 8 | `3,314.6` *(est)* | `13.12%` | `11.37%` | — | `2.00` | `1,614.0` | — |
| **C: GraphLox 0.3.1** | Dev 8 | `1,715.4` *(est)* | `81.25%` | `53.57%` | `1.0000` | `103.38` | `1,741.6` | `1,246.9` |
| **D: GraphLox 0.3.2 (Dev / Val / Held-Out)** | **Dev 8 / Val 8 / HO 8** | **`1,704.6` / `1,709.4` / `1,722.5`** *(real tiktoken)* | **`91.88%` / `85.42%` / `88.54%`** | **`53.1%` / `37.5%` / `35.9%`** | **`1.00` / `0.94` / `0.94`** | **`252.9` / `155.3` / `216.0`** | **`926.4`** *(post-1st)* | **`38.9`** |

- **MCP Wire Payload Reduction (0.3 → 0.3.2):** `13,260.1 → 7,014.9` chars (**`−47.10%`**).
- **MCP Schema Reduction (0.3 Full → 0.3.2 Compact):** `5,218 → 1,889` chars (**`−63.80%`**, `416` real tiktoken tokens/turn).
- **Warm Cache Speedup (0.3.1 → 0.3.2):** `1,246.9 ms → 38.9 ms` (**`32.0×` faster**).
