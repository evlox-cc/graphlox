# 09 — Offline Benchmark & Ablation Report (Django Snapshot)

**Date:** 2026-12-31  
**Snapshot:** `django/django` @ `bb4be85f88aa6535bcebf2cf2f7ea5661d8b45b5` (tree `120c14078a6c80017d8704945426edfb28198430`, `2,989` indexed source files)  
**Paid API Calls:** `0` (`\$0.00`)  
**Machine-Readable Evidence:** [benchmark_results.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/031/benchmark_results.json), [ablation_results.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/031/ablation_results.json)

---

## 1. Four-Arm Comparison Across 8 Task Categories

| Arm | Mean Est. Tokens | Expected-File Recall | Precision | Mean MRR | Mean Deps | Mean Latency |
|---|---:|---:|---:|---:|---:|---:|
| **A: Ordinary Exploration Baseline** *(150 lines/expected file + grep)* | `6,471.50` | `100.0%` *(oracle files)* | — | — | `0` | — |
| **B: Existing GraphLox 0.3** *(unmodified)* | `3,314.62` *(13,260 chars)* | **`13.12%`** | `11.37%` | — | `2.00` | `1,613.98 ms` |
| **C: Optimized GraphLox 0.3.1** *(adaptive)* | **`1,715.38`** *(6,864 chars, **`−48.25%`**)* | **`81.25%`** *(+68.13 pp)* | **`53.57%`** | **`1.00`** | **`103.38`** | `1,741.64 ms` |
| **D: Optimized 0.3.1 + Caching** *(warm reuse + prompt-cache builder)* | **`1,715.38`** *(8/8 reuse, 8/8 ≥1,024 cacheable)* | **`81.25%`** | **`53.57%`** | **`1.00`** | **`103.38`** | **`1,246.94 ms`** |

---

## 2. Seven Isolated Ablations

| Ablation | Measured Effect |
|---|---|
| 1. **Compact MCP response only** | Wire payload reduced `13,260.1 → 6,863.6` chars (**`−48.25%`** estimated tokens) by removing `indent=2` and duplicated `selected_symbols`/`context` JSON. |
| 2. **Lean MCP schemas only** | Full 10-tool schema: `5,218 → 3,313` chars (**`−36.51%`**); Compact 5-tool profile: `5,218 → 1,889` chars (**`−63.80%`**, `1,304 → 472` est tokens/turn). |
| 3. **Retrieval optimization only** | Mean recall jumped `13.12% → 81.25%` (`+68.13 pp`), precision `11.37% → 53.57%`, dependencies `2.0 → 103.38`, MRR `1.00`. |
| 4. **Deduplication only** | Removed overlapping spans and duplicate cross-file dependency edges cleanly with `0` recall loss. |
| 5. **Adaptive budget only (`minimal` vs `adaptive`)** | `minimal` delivered `950.5` est tokens (`−44.6%` vs `adaptive`) while preserving **`81.25%` recall** (zero collapse, vs `29.4%` in 0.3). |
| 6. **Local caching only** | `8/8` (`100%`) warm reuse hits; latency dropped `1,741.6 ms → 1,246.9 ms` (`−28.4%`). |
| 7. **Combined 0.3.1** | `−48.25%` MCP wire tokens, `−63.80%` compact schema overhead, `+68.13 pp` recall, `51.7×` dependency coverage. |
