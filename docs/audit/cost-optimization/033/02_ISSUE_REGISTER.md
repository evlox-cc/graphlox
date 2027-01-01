# 02 — Complete Engineering Issue Register (0.3.2 → 0.3.3)

**Date:** 2026-12-31

| Issue ID | Component | Root Cause | Severity | 0.3.2 Baseline | 0.3.3 Target | Correction Implemented | Verification |
|---|---|---|---|---|---|---|---|
| **ISS-01** | `security_util.py`, `mcp_server.py` | Relative symlinks not resolved against `repo_root` | **HIGH** | Relative symlink to `/etc/hosts` passed path check | 100% symlink rejection | Resolve `(repo_root / norm).resolve()` & enforce `relative_to(root_res)` for all paths | `test_v033_symlink_escape_rejected_in_security_util_and_mcp` (**PASS**) |
| **ISS-02** | `security_util.py` | Missing regexes for `sk-ant-`, `sk-or-v1-`, `Bearer` JWTs | **HIGH** | LLM keys not explicitly scrubbed | 100% redaction | Added explicit patterns to `_EXTRA_PATTERNS` | `test_v033_llm_api_keys_and_bearer_tokens_redacted` (**PASS**) |
| **ISS-03** | `adaptive_context.py` | Unconditional `[:6]` prod + `[:2]` test selection | **HIGH** | Django precision `42.19%` (`35.94%` Held-Out) | Precision `≥65%–90%` without recall drop | Relative score-gap pruning (`prod_cutoff`, `test_cutoff`) + precision-guarded 1-hop expansion | Multi-repo benchmark: Django HO precision `35.94% → 64.90%` (`+28.96 pp`); Requests `80.56%`; Polyglot `88.89%` |
| **ISS-04** | `adaptive_context.py` | Flat `+4.5` importer boost + no singular/plural test-dir match | **HIGH** | `6/7` Dev+Val misses were test files; Val recall `85.42%` | `≥90%` recall | Importer-IDF weighting (`10.0 / (1+log2(deg))`) + primary `tests/<dir>/tests.py` boost + singular/plural stem match | Val recall `85.42% → 100.00%`; Dev `91.88% → 95.00%`; All-24 `88.61% → 94.51%` |
| **ISS-05** | `adaptive_context.py` | High `dir_prefix` weight (`+8.5`) flooded sibling files | **MEDIUM** | `VAL_04` missed `FileField` (`fields/files.py`) | No sibling crowding | Reduced `dir_prefix` from `+8.5` → `+5.0` | `VAL_04` recall `75% → 100%` |
| **ISS-06** | `service.py` | `get_repository_summary()` scanned all V+E nodes/edges per cold query | **MEDIUM** | Django cold latency `926.4 ms` | `<350 ms` cold P50 | Cached summary per `graph_mtime_ns` (`_summary_mtime_cache`) | Django cold P50 **`262.0 ms`** (`3.5×` faster); warm P50 **`30.3 ms`** |
| **ISS-07** | `studio_ui/index.html` | Ambiguous financial vs estimated token labels | **LOW** | Generic `Estimated tokens` / `Actual API Spend` labels | Explicit 6-way separation | Updated KPI badges to `Estimated (non-financial)`, `Provider cache W/R`, `Verified financial` | Visual & API verification (**PASS**) |
