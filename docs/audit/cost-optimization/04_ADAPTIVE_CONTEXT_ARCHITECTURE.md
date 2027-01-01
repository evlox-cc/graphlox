# 04 — Adaptive Context Architecture (GraphLox 0.3)

**Date:** 2026-12-31  
**Implementation Module:** [adaptive_context.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/adaptive_context.py)

---

## 1. Architectural Overview

`AdaptiveContextOptimizer` is implemented as an isolated product-layer component in `src/graphlox/studio_product/adaptive_context.py` that wraps `RepoIntelligenceEngine` without modifying any frozen research algorithm (`ADCO v1.1`, `ADCO v1.2.1`, or `v3.3`).

```text
Task Query + Mode (minimal | balanced | deep | adaptive)
        │
        ▼
┌─────────────────────────────────────────┐
│ 1. Adaptive Budget Estimator            │  Classifies task complexity
│    estimate_adaptive_budget()           │  (localized / feature / cross-module)
└──────────────────┬──────────────────────┘
                   ▼
┌─────────────────────────────────────────┐
│ 2. Content-Hash Reuse Cache             │  Keyed by (repo_root, task, mode,
│    _CacheEntry + file mtime/SHA-256     │  budget, graph_rev, file hashes)
│    Strict invalidation on mutation      │
└──────────────────┬──────────────────────┘
                   ▼
┌─────────────────────────────────────────┐
│ 3. Base Retrieval + Span Reader         │  Calls RepoIntelligenceEngine.context()
│    _read_symbol_span(tight vs wide)     │  Reads exact disk spans + redacts secrets
└──────────────────┬──────────────────────┘
                   ▼
┌─────────────────────────────────────────┐
│ 4. Span & Relationship Deduplication    │  Merges/prunes overlapping [start..end]
│    deduplicate_snippets()               │  per file & duplicate dependency edges
│    deduplicate_relationships()          │
└──────────────────┬──────────────────────┘
                   ▼
┌─────────────────────────────────────────┐
│ 5. Cache-Friendly Context Formatter     │  Partitioned into:
│    format_cache_friendly_context()      │   [STABLE PREFIX] (repo map + sorted
│                                         │    canonical code blocks + deps)
│                                         │   [DYNAMIC SUFFIX] (task prompt +
│                                         │    task-specific metadata)
│                                         │  Computes stable_prefix_sha256 & tokens
└──────────────────┬──────────────────────┘
                   ▼
┌─────────────────────────────────────────┐
│ 6. Telemetry v2 Recording               │  Persists optimization_metrics row
│    TelemetryStore (schema v2)           │  with explicit measurement_source
└─────────────────────────────────────────┘
```

---

## 2. Supported Optimization Modes

| Mode | Target Use Case | Budget Strategy | Span Padding | Deduplication |
|---|---|---|---|---|
| `minimal` | Ultra-tight single-symbol lookup | `0.55×` base budget (clamped) | Tight (`start_line..end_line`) | Enabled |
| `balanced` | Standard feature/bugfix tasks | `1.0×` base budget | Surrounding context lines | Enabled |
| `deep` | Multi-file refactors & architecture tracing | `1.5×` base budget | Full surrounding context | Enabled |
| `adaptive` *(default)* | Automatic classification per task | Dynamically selects budget & span width from task complexity signals | Adaptive | Enabled |

---

## 3. Safety & Correctness Invariants

1. **Path confinement:** `_read_symbol_span()` resolves every file path relative to `repo_root` and rejects paths escaping the repository root.
2. **Secret redaction:** Every extracted snippet passes through `redact_secrets()` before inclusion in context or telemetry.
3. **Strict cache invalidation:** Every cached bundle stores a snapshot of the SHA-256 content hashes of all referenced files plus the graph revision; any single-byte file modification immediately invalidates the cache entry (verified in offline ablation and unit tests).
4. **Honest metric labeling:** Every returned metric carries explicit provenance (`GraphLox telemetry`, `Estimated tokens`, `Actual provider usage`, or `Unavailable`).
