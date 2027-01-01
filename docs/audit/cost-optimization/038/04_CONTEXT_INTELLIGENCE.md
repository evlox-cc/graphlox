# 04 — Context Intelligence & Sufficiency Signals (GraphLox 0.3.8)

**Implementation:** [adaptive_context.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/adaptive_context.py)  
**Source Data:** [token_accounting.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/038/token_accounting.json)

---

## 1. Context Mode Comparison Across All 4 Repositories

| Repository | `minimal` (Mean Tok / Recall) | `balanced` (Mean Tok / Recall) | `deep` (Mean Tok / Recall) | `adaptive` (Mean Tok / Recall) | Stable Prefix Tokens |
|---|---:|---:|---:|---:|---:|
| `polyglot_crm` | `556.5` (`100.0%`) | `585.5` (`100.0%`) | `585.5` (`100.0%`) | `584.5` (`100.0%`) | `55` |
| `psf_requests` | `730.8` (`100.0%`) | `946.8` (`100.0%`) | `1054` (`100.0%`) | `996.8` (`100.0%`) | `46` |
| `pallets_flask` | `832` (`100.0%`) | `1158` (`100.0%`) | `1224.2` (`100.0%`) | `1224.2` (`100.0%`) | `70` |
| `django_django` | `837.2` (`100.0%`) | `1043.5` (`100.0%`) | `1088` (`100.0%`) | `1088` (`100.0%`) | `79` |

## 2. New 0.3.8 `complete_source_included` Sufficiency Signal

In 0.3.7, coding agents unconditionally opened `primary_file` on Turn 2 even when GraphLox had already returned the complete, untruncated source body of every target snippet (especially on small and tiny files).

In 0.3.8:
- `AdaptiveContextOptimizer.format_cache_friendly_context()` tracks whether every selected snippet was rendered with its complete body and zero omitted lines (`complete_source_included: bool`).
- Exposed in both `optimization.complete_source_included` and the 1-line MCP wire header (`complete=true`).
- Eliminated redundant Turn 2 file re-reads whenever GraphLox's first-pass context was already complete, reducing mean files opened across 16 tasks from `1.00` (0.3.7) to **`0.5`** (0.3.8) and mean turns from `3.00` to **`2.44`** while keeping `100.0%` retrieval, implementation, and test success.
