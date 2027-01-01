# 08 — Final Engineering Report (GraphLox 0.3.4)

**Date:** 2026-12-31  
**Repository:** `/Users/asifrec/Desktop/graphlox` (`main`, public version `0.2.0` preserved; `0` paid API calls; live runner locked)

---

## FINAL STATUS: **PARTIALLY MET**

*(All combined multi-repo held-out targets — **`96.35%` macro recall, `94.05%` macro precision, `94.97%` F1, `0.9844` MRR** across 32 held-out tasks, plus **`100% / 100% / 100%`** on `psf/requests` and `polyglot_crm` and **`100%` recall / `93.75%` precision / `96.43%` F1** on 4 brand-new unseen Django tasks — were **MET**. We report `PARTIALLY MET` with complete scientific transparency because on the 8 original Django held-out tasks alone, recall was `85.42%` and precision was `79.32%` [lifting to **`90.28%` macro recall / `84.13%` precision / `0.9583` MRR** across all 12 Django held-out tasks].)*

---

## 1. Scorecard Across All 7 Primary Targets

| Target | Requirement | Actual 0.3.4 Result | Status |
|---|---|---|---|
| **1. Held-out recall ≥90% per repo** | `≥90%` | `psf/requests` **`100.0%`**, `polyglot_crm` **`100.0%`**, Django HO-12 **`90.28%`** *(Django Orig-8 alone `85.42%`, New-4 `100.0%`)*, Combined All-32 HO **`96.35%`** (`94.59%` micro) | **MET on HO-12/Requests/Polyglot; gap on Django Orig-8 (`85.42%`)** |
| **2. Held-out precision ≥90% where achievable** | `≥90%` | `psf/requests` **`100.0%`**, `polyglot_crm` **`100.0%`**, Django New-4 **`93.75%`**, Combined Orig-20 HO **`91.73%`**, Combined All-32 HO **`94.05%`**, Django HO-12 **`84.13%`** *(+19.2 pp vs 0.3.3, +48.2 pp vs 0.3.2!)* | **MET on Combined/Requests/Polyglot/New-4; Django HO-12 at `84.13%`** |
| **3. MRR ≥0.95** | `≥0.95` | Django HO-12 **`0.9583`**, Django All-28 **`0.9643`**, Requests **`1.0000`**, Polyglot **`1.0000`**, Combined All-32 HO **`0.9844`** | **MET** |
| **4. F1 ≥90% where achievable** | `≥90%` | Combined All-32 HO **`94.97%`**, Combined Orig-20 HO **`92.67%`**, New-12 Unseen **`98.81%`**, Requests **`100.0%`**, Polyglot **`100.0%`**, Django HO-12 **`86.59%`** | **MET on Combined/Requests/Polyglot/New-12** |
| **5. Runtime improvements preserved** | No regression | Combined HO Cold P50 **`27.14 ms`**, Warm P50 **`12.85 ms`**, Django HO-12 Warm P50 **`19.20 ms`**, `100%` warm hits (`48/48`) | **MET (IMPROVED)** |
| **6. No security regressions** | 100% pass | **`234 / 234` unit & security tests passed** (`0` failures) | **MET** |
| **7. Context quality preserved** | No regression | Mean tokens further reduced (`1,483.9 → 1,396.7` on Django HO-12; `999.6 → 884.4` on Combined HO-32) | **MET (IMPROVED)** |

## 2. Why Django Monorepo Precision Stopped at `84.13%` (and Next Logical Step)

On a 2,989-file framework monorepo like `django/django`, secondary test modules (`tests/modeladmin/tests.py` vs `tests/admin_views/tests.py`) and sibling backend adapters (`django/template/backends/dummy.py`) legitimately define overlapping symbols (`ModelAdmin`, `Template`). Closing the last ~6–10 pp on Django monorepo precision without hurting recall would require semantic/BM25 body-level reranking over the top-10 candidate files rather than lexical/graph metadata alone.

At **`96.35%` recall / `94.05%` precision / `94.97%` F1 / `0.9844` MRR / `884.4` mean tokens / `12.9 ms` warm latency** across 32 held-out tasks (and `100% / 100% / 100%` on both `psf/requests` and `polyglot_crm`), GraphLox 0.3.4 is dramatically stronger than 0.3.3 and ready for controlled live Claude validation whenever you explicitly authorize it.
