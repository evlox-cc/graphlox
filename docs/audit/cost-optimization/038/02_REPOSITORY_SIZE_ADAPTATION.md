# 02 — Repository-Size Adaptation & Overhead Estimator (GraphLox 0.3.8)

**Implementation:** [adaptive_strategy.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/adaptive_strategy.py)  
**Integration:** `GraphLoxProductService.get_repo_profile()`, `recommend_retrieval_strategy()`, `GET /api/cost-optimization/strategy`

---

## 1. Principled Multi-Factor Estimator (No Naive File-Count-Only Bypass)

`AdaptiveRetrievalOverheadEstimator` evaluates **both repository structure and query complexity** alongside real `TiktokenTokenizer`-measured MCP schema costs:

- **Repository dimensions (`RepoProfile`):** `file_count`, `total_code_bytes`, `avg_file_bytes`, `estimated_total_code_tokens`, `symbol_count`, `edge_count`, `graph_density` (`edges / file`), and `language_count`.
  - Verified by unit test: a 20-file repo with `10 KB` total code is classified `tiny`, whereas a 20-file repo with `3 MB` total code and `3,000` symbols is classified `medium` (NOT bypassed!).
- **Query dimensions (`QueryProfile`):** `task_category` (8 categories), `explicit_paths_count`, `explicit_symbols_count`, `multi_file_intent`, `wants_tests`, `localized_simple`, and `complexity`.
- **Supported Retrieval Strategies:**
  1. `direct_path_resolution` (`mcp_profile="none"`, `0` schema tokens) — single explicit file in tiny/small repo with localized intent.
  2. `direct_lightweight` (`mcp_profile="none"`, `0` schema tokens) — tiny low-density repo with simple localized query.
  3. `graphlox_minimal_mcp` (`mcp_profile="minimal"`, `80` schema tokens) — tiny/small repos with **multi-file/dependency/cross-language intent** (preserves dependency graph recall without paying 5-tool schema bloat!).
  4. `graphlox_compact_mcp` (`mcp_profile="compact"`, `422` schema tokens) — medium/large repos needing multi-tool graph navigation.
  5. `hybrid_retrieval` — GraphLox MCP (`minimal` for single-pass tasks, `compact` for `change_impact`/`cross_module_deps`) combined with targeted file confirmation.

## 2. Measured Multi-Repository Results (0.3.7 vs 0.3.8)

| Repository | Tier | Selected 0.3.8 Strategies | Selected MCP Profiles | Arm A Baseline (Raw In) | 0.3.7 Fixed Compact | 0.3.8 Adaptive Arm B |
|---|---|---|---|---:|---:|---:|
| `django/django` | `large` | `hybrid_retrieval` | `minimal` | `8261.2` | `5282.2` (`-36.06%`) | `2920.2` (`-64.65%`) |
| `pallets/flask` | `small` | `graphlox_minimal_mcp` | `minimal` | `10608.5` | `5732.5` (`-45.96%`) | `3269.2` (`-69.18%`) |
| `polyglot_crm` | `tiny` | `direct_path_resolution, graphlox_minimal_mcp` | `minimal, none` | `1625` | `3481.5` (`+114.25%`) | `1190.8` (`-26.72%`) |
| `psf/requests` | `small` | `graphlox_minimal_mcp, hybrid_retrieval` | `compact, minimal` | `7770` | `4953.8` (`-36.24%`) | `3770` (`-51.48%`) |

### Key Finding
- **Small-Repository Regression Eliminated:** On `polyglot_crm` (`14` files, `2,866 B`, Python/Go/TS/TSX), fixed 0.3.7 compact MCP caused a **`+114.25%`** raw input token increase. GraphLox 0.3.8 reduced it to **`-26.72%`** (`1190.8` vs `1625` tokens) while cutting tool calls by **`-84.62%`** and maintaining `100%` multi-file dependency discovery and real `pytest` task completion.
- **Large-Repository Gains Amplified:** On `django/django` (`2,989` files, `19.9 MB`), raw input token reduction improved from **`-36.06%`** (0.3.7) to **`-64.65%`** (0.3.8).
