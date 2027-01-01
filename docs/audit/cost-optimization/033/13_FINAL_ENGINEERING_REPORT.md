# 13 — Final Engineering Report (GraphLox 0.3.3)

**Date:** 2026-12-31  
**Repository:** `/Users/asifrec/Desktop/graphlox` (`main`, public version `0.2.0` preserved; `0` paid API calls; live runner remains LOCKED)

---

## FINAL STATUS: **PARTIALLY MET — REMAINING GAPS**

*(Massive verified engineering progress across retrieval recall, precision, runtime latency, security, concurrency, and multi-language generalization — with two transparent remaining gaps on Django-only held-out recall [`88.54%` vs `90%`] and Django monorepo precision [`64.90%` vs `90%`].)*

---

## 1. Acceptance Criteria Scorecard (100% Evidence-Grounded)

| Acceptance Criterion | Target | **Actual 0.3.3 Result** | Status |
|---|---|---|---|
| **Combined Multi-Repo Held-Out Recall (20 tasks, 3 repos, 4 langs)** | `≥90%` | **`95.42%` macro / `94.12%` micro (`48/51`)** | **MET** |
| **Django-Only Held-Out Recall (8 tasks, 2,989 files)** | `≥90%` | **`88.54%` macro / `88.46%` micro (`23/26`)** | **GAP (`−1.46 pp`)** |
| **Django All-24 Recall (Dev/Val/HO)** | `≥90%` | **`94.51%` macro & micro (`86/91`)** (Val `100%`, Dev `95%`) | **MET** |
| **Retrieval Precision** | `≥90%` where achievable | Polyglot **`88.89%`**, Requests **`80.56%`**, Django HO **`64.90%`** *(+28.96 pp vs 0.3.2!)* | **PARTIAL GAP** |
| **Mean MRR** | `≥0.95` | **`0.9750`** (Combined 20 HO) / **`0.9583`** (Django All-24) | **MET** |
| **Duplicate Context & Budget Adherence** | `≥90%` / `100%` | **`100%`** budget adherence, **`−52.8%`** tokens vs 0.3 (`1,566` tok) | **MET** |
| **Runtime & Cache Correctness** | `100%` | **`100%`** warm hits (`20/20` HO, `24/24` Django); Cold P50 `3.5×` faster (`262 ms` Django, `28.9 ms` Requests, `13.9 ms` Polyglot) | **MET** |
| **Accounting & Security** | `100%` / `0` high bugs | **`100%`** idempotent accounting; both HIGH security bugs (`ISS-01` symlink escape, `ISS-02` LLM key redaction) **FIXED** | **MET** |
| **Full Regression Suite** | `100%` | **`233 / 233` passed (`0` failures)** | **MET** |

---

## 2. Transparent Analysis of Remaining Gaps & Next Step

1. **Django-Only Held-Out Recall (`88.54%`, `23/26` files):** All 3 missed files (`tests/template_tests/tests.py`, `tests/admin_views/tests.py`, `tests/user_commands/tests.py`) are test files whose directory names (`admin_views`, `user_commands`) do not lexically match the implementation module names (`contrib/admin/sites`, `core/management`) and were not directly imported via 1-hop AST edges. **Next improvement:** index 2-hop test-runner/import references so `tests/<app>/tests.py` connects to `django/<app>/*.py` structurally.
2. **Django Monorepo Precision (`64.90%` vs `80.56%` Requests / `88.89%` Polyglot):** On 2,989-file codebases, common framework files (`django/db/models/base.py`, `django/http/response.py`) still receive secondary symbol overlaps. **Next improvement:** add BM25 + graph-centrality reranking over the top-12 candidates before final selection.
3. **Live Paid API Validation:** Still unproven (`0` paid API calls, `LIVE_EXECUTION_LOCKED = True`). Once you verify your remaining Anthropic balance and approve a hard spending cap, our verified 3-arm harness ([run_live_claude_032_validation.py](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/033/run_live_claude_032_validation.py)) is ready for live cost validation.
