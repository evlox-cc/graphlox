# 05 — Cross-Repository Regression Verification (0.3.5)

**Date:** 2026-12-31  
**Machine-Readable Evidence:** [v035_cross_repo_benchmark.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/035/v035_cross_repo_benchmark.json)

---

## 1. Non-Django Repository Regression Table

| Repository | Tasks | Micro Recall | Macro Recall | Micro Precision | Macro Precision | Macro F1 | Mean MRR | Status |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| **`psf/requests`** (Small Python, `75` files) | 10 | **`100.0%`** (`19/19`) | **`100.0%`** | **`100.0%`** (`19/19`) | **`100.0%`** | **`100.0%`** | **`1.0000`** | **ZERO REGRESSION (PERFECT)** |
| **`polyglot_crm`** (Py + Go + TS + TSX) | 10 | **`100.0%`** (`19/19`) | **`100.0%`** | **`100.0%`** (`19/19`) | **`100.0%`** | **`100.0%`** | **`1.0000`** | **ZERO REGRESSION (PERFECT)** |
| **Combined All 36 Held-Out** (`16` Django + `10` Req + `10` Poly) | **36** | **`95.18%`** (`79/83`) | **`96.76%`** | `85.87%` (`79/92`) | **`91.24%`** | **`93.44%`** | **`0.9861`** | **ALL >91% MACRO** |
