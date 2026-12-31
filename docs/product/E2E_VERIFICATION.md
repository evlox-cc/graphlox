# Real Repository End-to-End & Performance Verification (`E2E_VERIFICATION.md`)

**Date:** 2026-12-31

## 1. Realistic Multi-Module Repository (`bookstore_app`)
Temporary repository created outside GraphLox containing:
- Multi-package layout (`src/bookstore/models/{base,book}.py`, `src/bookstore/services/{pricing,orders}.py`, `__init__.py` re-exports)
- Class inheritance (`Entity -> Book -> EBook`), cross-file imports & calls (`OrderService.create_order -> calculate_cart_total -> Book.discounted_price`)
- Unit test file (`tests/test_orders.py`) & `README.md`

### Measured Results
| Step | Measured Result |
|---|---|
| `init` + full `index` | `8` files, `12` symbols, `63` relationships — **`14.27 ms`** |
| Incremental `index` (no changes) | **`3.30 ms`** |
| `search_code_graph("calculate_cart_total")` | `1` hit — **`0.58 ms`** |
| `get_dependencies(calculate_cart_total)` | `1` direct, `4` reverse |
| `get_task_context` (`budget=1800`) | `status=success`, `1762/1800` tokens, `5` files — **`8.71 ms`** |
| Exact Context Parity (`service` -> SQLite `telemetry.context_snapshots`) | **`True`** (`5,334` chars, `truncated=False`) |
| Token Accounting vs `TiktokenTokenizer` | reported `1762` vs actual `1762` (**`delta=0`**) |
| Live HTTP API (`/api/health`, `/repository`, `/stats`, `/graph`, `/symbols`, `/tasks`, `/tasks/{id}/context`, `/metrics`) | **8/8 returned `200 OK`** |

## 2. Larger Synthetic Repository Benchmark (`126` files)
Generated 6 packages × 20 chained modules + `__init__.py` (`480` symbols, `1,428` relationships):

| Metric | Measured Result |
|---|---|
| Full index time | **`79.6 ms`** |
| `get_graph_data(level="module")` | **`1.5 ms`** (`7` aggregated nodes) |
| `get_graph_data(level="symbol", limit=120)` | **`1.6 ms`** (`truncated=True` — bounded!) |
| `search_code_graph("Service_3_12")` | **`7.6 ms`** (`20` hits) |
| `get_task_context` (`budget=2000`) | **`18.9 ms`** (`1,860` tokens) |
| Process peak RSS | **`104.3 MB`** |
| Telemetry SQLite size | **`110,592` bytes** (~`108 KB`) |

## 3. Data Integrity Fix Applied
- `service.py` previously routed `engine="hybrid_v27"` through `RepoIntelligenceEngine`; fixed to actually instantiate `HybridRepoIntelligenceEngine(self._root)` (verified by unit test).
- `service.py` now runs `redact_secrets()` on `rendered` context before returning so API, MCP, and telemetry snapshots are strictly consistent.
