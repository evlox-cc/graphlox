# Final Source Cleanup & Dependency Optimization Report

**Date:** 2026-12-31  
**Product Repo:** `/Users/asifrec/Desktop/graphlox` (`0.2.0`)  
**Research Archive Repo:** `/Users/asifrec/Desktop/graphlox-research` (untouched; all verified copies intact)

---

## 1. Phase 1 — Verified Untracked Research Removed from Product Checkout (`157` files)

Every file below was **SHA-256 verified against its archive copy in `/Users/asifrec/Desktop/graphlox-research` (`bad=0`)** before removal from `/Users/asifrec/Desktop/graphlox`:

- `audit/` (`77` untracked files)
- `GraphLox_Phase4_Execution_Package/` (`14` untracked files)
- `src/graphlox/product/v28_candidate/` (`2` untracked files)
- `src/graphlox/product/v28_coding_reliability/` (`5` untracked files)
- `src/graphlox/product/v29_debug/` (`5` untracked files)
- `src/graphlox/product/v30_coding_intelligence/` (`8` untracked files)
- `src/graphlox/product/v31_context_investigation/` (`4` untracked files)
- `src/graphlox/product/v32_bottleneck_corrections/` (`7` untracked files)
- `src/graphlox/product/v33_engineering_campaign/` (`8` untracked files)
- `src/graphlox/adco_v13/` (`8` untracked files)
- `tests/unit/adco_v13/` (`1` untracked file)
- `tests/unit/product/test_v28_candidate.py` through `test_v33_engineering_campaign.py` (`8` untracked test files)

### Intentionally Retained in Product Checkout (Tracked / Safety Stop)
- `research/` (`52` tracked + data read by tracked `live_eval` tests)
- `experiments/` (`89` tracked + data read by tracked `pilot` tests)
- `src/graphlox/live_eval/`, `src/graphlox/pilot/`, `src/graphlox/benchmarks/` (tracked; wired to optional lazy CLI commands `eval`/`pilot`/`benchmark`)
- The 5 tracked + 3 untracked test files referencing `research/`/`experiments/` (all 8 are **also** copied and SHA-256 verified in `graphlox-research/historical-tests/`).

## 2. Phase 2 — ADCO Dependency Audit & Lazy-Loading Result
- Applied PEP 562 lazy loading (`__getattr__`) for the 6 direct `adco_v121` exports in `src/graphlox/__init__.py` while preserving `__all__` and public API compatibility.
- **Honest finding:** `import graphlox` **still loads `numpy` and `scipy`** because `src/graphlox/api.py` (imported eagerly by `src/graphlox/__init__.py`) imports `graphlox.adco_v121`. Because modifying `api.py` would risk affecting core ADCO workspace behavior, we stopped there and kept `numpy>=2.0,<3.0` and `scipy>=1.16,<2.0` accurately declared in `pyproject.toml`.

## 3. Phase 3 — Verification Results
| Check | Result |
|---|---|
| Full unit test suite (`tests/unit/`) | **`221/221 passed` (`exit 0`, `18s`, `0` failures, `0` warnings!)** |
| Pre-existing `PytestCollectionWarning`s | **Reduced from `3` → `0`** |
| `V33_FROZEN_MANIFEST.json` inside `graphlox-research` | **`9/9 OK`** |
| Standalone slim wheel (`361 KB`, `0` research entries) | Verified in prior step (`CLI` + `MCP 10 tools` + `Local API` + `Studio HTML` PASS) |
| Git history rewritten / pushed / published | **None** |

## 4. Explicit Unresolved Blockers
1. **Node.js >= 18 not installed on this Mac:** `studio/` Vite build and `packages/npm-graphlox/bin/graphlox.js` runtime test remain blocked.
2. **Tracked research directories (`research/`, `experiments/`, `live_eval/`, `pilot/`, `benchmarks/`):** Retained in `graphlox` pending explicit approval for tracked Git removal.
3. **Eager `numpy`/`scipy` import via `graphlox.api -> graphlox.adco_v121`:** Documented and safely preserved.
