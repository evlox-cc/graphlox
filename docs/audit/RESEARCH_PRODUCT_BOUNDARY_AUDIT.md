# Research & Production Boundary Audit (`RESEARCH_PRODUCT_BOUNDARY_AUDIT.md`)

**Date:** 2026-12-31

## 1. Current Packaging Bloat (Confirmed via `uv build` Wheel)
The built wheel (`graphlox-0.1.0-py3-none-any.whl`, `671 KB` prior to version bump) includes **`src/graphlox/**`**, which currently ships **far more than the production product runtime**:

| Subpackage in Wheel | Files | Approx Size | Needed by Product Runtime? |
|---|---:|---:|---|
| `src/graphlox/product/v28_*` – `v33_engineering_campaign/` | 41 | **~560 KB** | **NO** (0 imports from `cli.py` or `studio_product/`) |
| `src/graphlox/adco_v13/` | 8 | 71.3 KB | **NO** (research prototype) |
| `src/graphlox/live_eval/` | 12 | 249.8 KB | **NO** (Phase 4 SWE-bench live eval runner) |
| `src/graphlox/pilot/` | 13 | 183.4 KB | **NO** (Arm A/B LLM pilot runner) |
| `src/graphlox/benchmarks/` | 5 | 61.0 KB | **NO** (offline benchmark suite) |
| **`src/graphlox/studio_product/` + `product/{core,parsers,task_understanding,v27}` + core ADCO** | ~95 | ~1.0 MB | **YES** |

**Total non-product research/eval code shipped inside wheel:** ~**79 files / ~1.1 MB source**!

## 2. Repository-Level Separation
| Zone | Current Directories | Size | Files |
|---|---|---:|---:|
| **A. Production Runtime** | `src/graphlox/studio_product/`, `src/graphlox/product/{core,parsers,task_understanding,v27}/`, core `src/graphlox/{ingestion,parsing,graph,intelligence,optimization,adco_v121,assembly,persistence,models,interfaces,integrations}/`, `studio/`, `packages/npm-graphlox/`, `skills/graphlox-repository-intelligence/` | ~2.0 MB | ~130 |
| **B. Research Reproducibility** | `research/`, `experiments/`, `src/graphlox/{live_eval,pilot,benchmarks,adco_v13}/`, `src/graphlox/product/v28–v33/` | ~102.5 MB | ~11,374 |
| **C. Development & Testing** | `tests/`, `scripts/`, `.github/`, `examples/` | ~0.66 MB | ~78 |
| **D. Historical Audits / One-Offs** | `audit/`, `GraphLox_Phase4_Execution_Package/`, `docs/product/*_VERIFICATION.md` | ~0.3 MB | ~98 |

## 3. Recommended Clean Architecture (Requires Approval Before Moving)
Keep **frozen research** intact in a separate repository (e.g., `evlox/graphlox-research`) OR clearly excluded from the wheel via `[tool.setuptools.packages.find]` `exclude = ["graphlox.live_eval*", "graphlox.pilot*", "graphlox.benchmarks*", "graphlox.adco_v13*", "graphlox.product.v28*", "graphlox.product.v29*", "graphlox.product.v30*", "graphlox.product.v31*", "graphlox.product.v32*", "graphlox.product.v33*"]`!

> **Important:** Because `adco_v121/accel.py` imports `numpy` and `scipy` unconditionally at module load and `graphlox/__init__.py` eagerly imports `adco_v121`, product-only installs currently pull `numpy` + `scipy`. Making `adco_v121` lazy-imported in `graphlox/__init__.py` (or keeping `numpy`/`scipy` in an `[adco]` extra) requires approval since it touches top-level exports — do NOT change frozen `adco_v121` itself.
