# GitHub Product Release Preparation Report (`GITHUB_PRODUCT_RELEASE_PREPARATION_REPORT.md`)

**Date:** 2026-12-31  
**Repository:** `/Users/asifrec/Desktop/graphlox`  
**Product / Version:** GraphLox by EVLOX (`0.2.0`)  
**Status:** **PREPARED — AWAITING CONFIRMATION BEFORE COMMITTING OR PUSHING**

---

## 1. Environment & Toolchain
- `git`: `2.39.5` (`osxkeychain` configured)
- `gh` (GitHub CLI): **Not installed**
- `node` / `npm` / `npx`: **Not installed** (React/Vite `studio/` build & npm launcher runtime remain blocked)
- Python: `.venv` Python `3.12.16` (system `python3` is `3.9.6`)

## 2. Build & Verification Results (From Latest Run)
- **Full unit suite:** `222/222 passed` (`0` failures, `0` warnings)
- **Product / Studio tests:** `9/9 passed`
- **Slim Python wheel:** `graphlox-0.2.0-py3-none-any.whl` (`365 KB`, `0` research entries, `studio_ui/index.html` bundled)
- **Live wheel `graphlox open` E2E:** Passed (`8` GET + `1` POST endpoints, `SIGTERM rc=0`)
- **React/Vite `studio/` build:** **BLOCKED** (Node.js not installed)

## 3. Git State & Proposed Destination
- **Current branch:** `main` (`efcfc15`)
- **Current remote:** `origin` → `https://github.com/midlajmidu/graphlox.git`
- **Proposed target:** `https://github.com/EVLOX/graphlox.git` (**PRIVATE** initially)
- **Proposed commit:** `chore: prepare GraphLox 0.2.0 product release`
- **Pending changes (`38` status entries):**
  - Tracked modified: `README.md`, `pyproject.toml`, `src/graphlox/{__init__,cli}.py`, plus pre-existing `adco_v121/` & `live_eval/` modifications.
  - Untracked product dirs: `src/graphlox/{product,studio_product}/`, `studio/`, `packages/`, `skills/`, `docs/{product,audit}/`, `tests/unit/product/`.
  - Untracked research dirs still present on disk: `research/phase4_*`, `experiments/{adco_v13,research_benchmark}/` (already archived in `graphlox-research`).

## 4. Security & Licensing Blockers Before Public Release
- **Secrets:** `.env.local` is untracked and gitignored (never committed). Never push `.env.local`.
- **Licensing (`KEEP PRIVATE`):** `LICENSE` appendix still has template placeholder `Copyright [yyyy] [name of copyright owner]`, `NOTICE` is missing, and `THIRD_PARTY_NOTICES` is outdated.
- **Push status:** **NOT PUSHED** (awaiting `EVLOX/graphlox` repo confirmation and commit/push approval).
