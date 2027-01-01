# 01 — Complete Baseline Audit (GraphLox 0.3.2 → 0.3.3)

**Date:** 2026-12-31  
**Repository:** `/Users/asifrec/Desktop/graphlox` (`main`, source version `0.2.0` preserved; `0` paid API calls; live runner locked)  
**Preserved Prior Audits:** `docs/audit/cost-optimization/{031,032,033,0331}` all preserved intact.

---

## 1. Audited Product Surface

Inspected all core product modules: `adaptive_context.py`, `service.py`, `mcp_server.py`, `telemetry.py`, `local_api.py`, `security_util.py`, `studio_ui/index.html`, and all `230` pre-existing unit tests.

## 2. Verified 0.3.2 Baseline Weaknesses Found

1. **Precision ceiling (`35.94%–53.12%` on Django):** `_retrieve_graph_grounded()` unconditionally padded `prod_ranked[:6]` + `test_ranked[:2]` (`8` files even on 3-file tasks), inflating irrelevant tokens and dragging F1 down.
2. **Test-suite ranking & Importer-IDF noise:** `file_in_edges` gave a flat `+4.5` boost to every test importing any anchor (including ubiquitous `global_settings.py`), letting noisy test helpers beat primary `tests/<suite>/tests.py` suites (`6/7` Dev+Val misses were test files).
3. **Cold latency bottleneck (`926.4 ms` post-index on Django):** `service.py` called `self.get_repository_summary()` on every cold query, re-scanning all `30,000+` nodes and `100,000+` edges (`~150 ms+` wasted per cold call).
4. **High-severity relative symlink escape gap:** `validate_repo_relative_path()` in `security_util.py` and `_validate_rel_path()` in `mcp_server.py` only resolved absolute paths, allowing relative symlinks pointing outside `repo_root` to bypass boundary validation.
5. **Incomplete LLM API key redaction:** `security_util.py` lacked explicit scrubbers for `sk-ant-...`, `sk-or-v1-...`, and `Bearer <jwt>` tokens.
6. **Studio financial vs non-financial labeling:** `AI Cost Optimization` needed clearer separation between `Estimated (non-financial)` token counts, `Provider cache W/R`, and `Verified financial` savings.
