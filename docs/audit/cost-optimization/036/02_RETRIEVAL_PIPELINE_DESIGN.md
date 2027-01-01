# 02 — Deep Retrieval Pipeline Architecture (GraphLox 0.3.6)

**Date:** 2027-01-01  
**Implementation:** [retrieval_pipeline.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/retrieval_pipeline.py) wired into [adaptive_context.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/adaptive_context.py)

---

## 1. Ten-Stage Modular Pipeline

GraphLox 0.3.6 replaces the monolithic single-pass heuristic in `_retrieve_graph_grounded` with a modular, ablation-testable 10-stage retrieval pipeline:

| Stage | Component | Responsibility | Complexity |
|---|---|---|---|
| **1. Query Intent Detection** | `analyze_query_intent()` | Classifies task category, detects test/config intent, isolates explicit paths from prose, separates qualified dotted symbols from standalone symbols, detects `"sym in path"` clause bindings, identifies path-only directory tokens, and computes distinct test-target cardinality. | `O(len(query))` |
| **2. Pre-Indexed Symbol & Graph Resolution** | `build_retrieval_index()` | Built once per `graph_mtime_ns`. Indexes exact-case symbols (`exact_sym_to_files`), lowercase fallback (`sym_to_files`), class/module qualified names (`Class.method` & `module.Symbol`), deduplicated file-level edge sets (`file_out_set`, `file_in_set`), and 2-hop test-fixture bridges (`test_suite_indirect_targets`). | `O(V + E)` once; `O(1)` per query |
| **3. Lexical Candidate Retrieval** | Stage 3 in `retrieve_deep_graph_grounded()` | Scores explicit paths (`+42.0`), directory prefixes, IDF-weighted stems with directory-token isolation, bare basenames, and intent-aware test suites (with singular/plural topic matching). Attenuates test fixtures (`0.12×`), vendored/static (`0.25×`), and unrequested specialized backend variants (`0.22×`). | `O(F)` over file nodes |
| **4. Qualified-First & Clause-Scoped Symbol Resolution** | Stage 4 | Resolves `Owner.member` / `module.Symbol` first; suppresses global broadcast of bare `member` when qualified match succeeded. Applies clause-bound scoping (`"sym in path"`) and exact-case matching for CamelCase class identifiers. | `O(Q_sym)` |
| **5. Structural Graph & Package Expansion** | Stage 5 | Computes primary production anchors (`explicit_path`, `qsymbol`, `df==1`), 1-hop graph neighbors (including package `__init__.py` re-export hubs), and guarded `package_graph_coherence` (`+10.0` only for non-variant, lexical-evidenced, graph-linked same-package companions). | `O(A + deg(A))` |
| **6. Multi-Definition Symbol Disambiguation** | Stage 6 | For every unqualified symbol with `df >= 2`, scores structural affinity to primary anchors (direct edge, package `__init__` hub, same directory/subsystem, explicit dir prefix, variant penalty). Demotes disconnected siblings (`-0.78×`) and strips their `unique_symbol` bypass. | `O(Q_ambig)` |
| **7. Lightweight Content/Body Reranker** | Stage 7 | Cached per `(file_path, graph_mtime_ns)` in memory (<=512 KB cap, path-traversal guarded). Scores top-6 test candidates by actual symbol/constant mention ratio in source code to break close ties. | `O(6)` bounded reads |
| **8. Confidence-Aware Anchor Selection** | Stage 8 | Applies explicit-path sufficiency tightening when `>=2` explicit paths cover all requested production symbols; enforces distinct test-target cardinality (`max_tests = 1` unless `>=2` distinct test targets were named) and deduplicated importer-IDF + 2-hop test bridge boosts. | `O(C log C)` |
| **9. Dependency Extraction & Snippet Assembly** | Stage 9 | Extracts 1-hop inter-anchor and neighbor dependency edges (`<=25`) and selects the highest-scoring symbol span per anchor file. | `O(A)` |
| **10. Context Deduplication & Budget Packing** | `AdaptiveContextOptimizer.optimize()` | Deduplicates overlapping symbol spans and duplicate edges, redacts secrets, enforces adaptive token budgets, and caches results with strict graph-mtime + per-file SHA-256 invalidation. | `O(S)` |

---

## 2. Query-Type Adaptive Behavior

Different query intents automatically activate distinct retrieval behaviors without brittle per-task rules:
- **Explicit multi-file architecture / dependency queries** (`cross_module_deps`, `change_impact`, `feature_flow`): Clause-scoped symbol resolution + explicit-path sufficiency prevent sibling-app leakage while preserving graph-linked companions.
- **Test discovery & bug investigation** (`test_discovery`, `bug_investigation`): Activates deduplicated importer-IDF, 2-hop fixture bridges, package-aligned test tie-breaking, content reranking, and distinct test-target cardinality.
- **Config investigation** (`config_investigation`, UPPER_SNAKE constants): Activates `global_settings` / `conf/__init__.py` defaults and config-loader signals.
- **Small / polyglot repos** (`psf/requests`, `polyglot_crm`): Zero Django-only assumptions; Go, TypeScript, TSX, and flat Python layouts benefit identically from qualified-first symbols, clause scoping, and deduplicated graph edges.
