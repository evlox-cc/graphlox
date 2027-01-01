# 01 — Independent Verification of GraphLox 0.3.9 Baseline (0.3.10 Phase A)

**Date:** 2027-01-01  
**Repository:** `/Users/asifrec/Desktop/graphlox` (Public Version `0.2.0` Unchanged)

---

## 1. Baseline Verification Summary

- Verified 0.3.9 JSON evidence ([production_readiness_summary.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/039/production_readiness_summary.json)): `261/261` tests, `12/12` failure/recovery scenarios, `4` repo tiers × `8` workloads (`100.0%` recall), `LIVE_EXECUTION_LOCKED = True`, `0` paid API calls.
- Re-checked all 0.3.9 claims directly against actual source code rather than trusting summary reports.

## 2. Five Real Defects Discovered During Independent Phase A Audit (All Fixed in 0.3.10)

| # | Defect Discovered | Severity | Root Cause | Fix Applied in 0.3.10 |
|---|---|---|---|---|
| 1 | `python -m graphlox --help` / `--version` failed (`No module named graphlox.__main__`) | **High** | `src/graphlox/__main__.py` did not exist despite `python -m graphlox` being a standard Python CLI invocation. | Created [__main__.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/__main__.py) delegating to `graphlox.cli:main`; verified across 4 isolated venv installs + unit test. |
| 2 | `packages/npm-graphlox/bin/graphlox.js` did not verify Python `>= 3.12` | **Medium** | `findAnyPython()` accepted macOS system `/usr/bin/python3` (`3.9`) as compatible without checking `sys.version_info >= (3, 12)`. | Added `pythonVersionInfo()` `>= 3.12` guard, `GRAPHLOX_PYTHON` override, incompatible-version diagnostic, and `-m graphlox` delegation in [graphlox.js](file:///Users/asifrec/Desktop/graphlox/packages/npm-graphlox/bin/graphlox.js). |
| 3 | Studio zero-build SPA lost active view on direct route access / nested refresh | **Medium** | `local_api.py` returned `index.html` for `/graph`, `/cost-optimization`, etc., but `studio_ui/index.html` always initialized `state.view = "overview"`. | Added `viewFromLocation()`, `history.pushState()`, and `popstate` sync in [index.html](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/studio_ui/index.html); verified across all 11 routes. |
| 4 | Malformed `.graphlox/config.json` raised raw `json.JSONDecodeError` | **Medium** | `load_product_config()` did not catch malformed JSON or provide actionable recovery guidance. | Wrapped parse errors in actionable `ValueError` referencing `graphlox init --force` in [config.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/config.py). |
| 5 | React `studio/src/api.ts` lacked `costOptimization()` & `strategy()` endpoints + docs drifted | **Low/Med** | `studio/src/api.ts` lagged behind 0.3.8 Local API endpoints, and `README.md` still had an outdated research-only "no stdio MCP CLI daemon" limitation note. | Synced [api.ts](file:///Users/asifrec/Desktop/graphlox/studio/src/api.ts) and updated all 12 product documentation areas. |
