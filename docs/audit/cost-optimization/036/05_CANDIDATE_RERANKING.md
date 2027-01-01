# 05 — Candidate Disambiguation & Confidence-Aware Reranking (GraphLox 0.3.6)

**Date:** 2027-01-01  
**Implementation:** Stages 5–8 of [retrieval_pipeline.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/retrieval_pipeline.py)

---

## 1. Structural Graph-Affinity Disambiguation (Stage 6)

When an unqualified symbol `S` has multiple production definitions (`df >= 2`, e.g., `FileField`, `Serializer`, `ModelAdmin`, `Template`), each candidate file `fp` is scored by structural affinity to the primary anchor set `P` (`explicit_path`, `qsymbol`, `df == 1`):

- `+4` if `fp in P`
- `+3` if `fp` is a 1-hop graph neighbor of `P` or any `P` package `__init__.py` hub
- `+2` if `fp` shares the exact package directory of `P` (or `+1` for same 2–3 segment subsystem)
- `+2` if `fp` sits inside an explicit directory prefix named in the query
- `-2` if `fp` carries an unrequested specialized extension/backend token

Whenever `max(affinity) >= 2`, any disconnected sibling definition with `affinity <= 0` (and not explicitly named) has its symbol score reduced by `78%` and its `unique_symbol` cutoff bypass stripped (`unique_symbol:` → `demoted_symbol:`).

## 2. Cached Content/Body Reranker (Stage 7)

For test discovery when `>=2` candidate test modules survive Stage 3–5, GraphLox inspects the top-6 candidate test files (reading from an in-memory cache invalidated whenever `graph_mtime_ns` changes, capped at `512 KB` per file and strictly guarded against path traversal) and awards up to `+10.0 * (matched_terms / total_terms)` based on actual query symbol/constant mentions in the test source body.

## 3. Explicit-Path Sufficiency Tightening (Stage 8)

When a query explicitly names `>=2` production file paths AND every standalone production symbol mentioned in the query is already defined across those explicit files, the production acceptance cutoff tightens from `max(14.5, min(top, 65) * 0.30)` to `max(24.0, min(top, 65) * 0.45)`, preventing low-signal lexical neighbors from diluting precision on focused multi-file tasks (boosting `unseen_035_4` precision from `75.00%` → `91.67%` while keeping `100.00%` recall).
