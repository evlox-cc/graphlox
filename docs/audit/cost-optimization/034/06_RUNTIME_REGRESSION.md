# 06 — Runtime & Context Quality Regression Check (0.3.4)

**Date:** 2026-12-31  
**Machine-Readable Evidence:** [v034_generalization_benchmark.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/034/v034_generalization_benchmark.json)

---

## 1. Latency, Token & Cache Verification

| Metric | 0.3.3 | **0.3.4** | Status |
|---|---:|---:|---|
| Combined Held-Out Mean Tiktoken Tokens | `999.6` *(20 tasks)* | **`920.4`** *(orig 20)* / **`884.4`** *(all 32)* | **IMPROVED (`−7.9%` further reduction)** |
| Django Held-Out Mean Tiktoken Tokens | `1,483.9` | **`1,399.1`** *(orig 8)* / **`1,396.7`** *(ho 12)* | **IMPROVED (`−5.7%` further reduction)** |
| Combined Held-Out Cold P50 Latency | `31.56 ms` | **`27.39 ms`** *(orig 20)* / **`27.14 ms`** *(all 32)* | **IMPROVED** |
| Combined Held-Out Warm P50 Latency | `14.80 ms` | **`13.31 ms`** *(orig 20)* / **`12.85 ms`** *(all 32)* | **IMPROVED** |
| Django Held-Out Warm P50 Latency | `30.30 ms` | **`27.90 ms`** *(orig 8)* / **`19.20 ms`** *(ho 12)* | **IMPROVED** |
| Warm Cache Hit Rate (All 48 Tasks) | `100.0%` | **`100.0%`** (`48 / 48`) | **PRESERVED** |
| Peak Traced Memory | `221.17 MB` | `223.4 MB` *(within 1%)* | **PRESERVED** |
