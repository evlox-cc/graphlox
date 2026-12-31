# GraphLox — Complete Product & Repository Audit (`GRAPHLOX_COMPLETE_PRODUCT_AUDIT.md`)

**Date:** 2026-12-31  
**Target Brand:** **GraphLox by EVLOX** (`https://evlox.cc`)  
**Repository:** `graphlox` (`main` @ `efcfc1575b89162159012dd3b7c69396669260ee`)

---

## 1. Executive Summary

GraphLox's **product layer is genuinely solid, deterministic, local-first, and zero-API** (263/263 tests passing, verified real MCP SDK interoperability, unified version `0.2.0`). However, the **repository around it is heavily weighted toward historical research** (`11,389` untracked files, `~102 MB` of `research/` + `experiments/` + `audit/`), still carries **academic/personal branding**, ships **~79 non-product research/eval files inside the Python wheel**, has **incomplete licensing/NOTICE attribution**, and has **`.gitignore` and `uv.lock` gaps** that must be cleaned up before going public under **EVLOX**.

---

## 2. Area-by-Area Assessment

| # | Area | Rating | Summary | Report |
|---|---|---|---|---|
| 1 | Repository structure | **NEEDS CLEANUP** | `11,715` files (`11,389` untracked); `research/` + `experiments/` dominate (`101.5 MB`) | [REPOSITORY_INVENTORY.md](REPOSITORY_INVENTORY.md) |
| 2 | Unnecessary / generated files | **NEEDS CLEANUP** | `190` `.sqlite-shm`, `190` `.sqlite-wal`, `101` `.lock` untracked due to `.gitignore` gap | [REPOSITORY_INVENTORY.md](REPOSITORY_INVENTORY.md) |
| 3 | Unused code | **NEEDS CLEANUP** | 7 unimported `product/v28–v33/` folders, 3 MCP servers, 2 agent skills, unused `lucide-react` | [DEPENDENCY_AUDIT.md](DEPENDENCY_AUDIT.md) |
| 4 | Dependencies | **NEEDS CLEANUP** | `numpy`/`scipy` pulled eagerly by `adco_v121`; `scipy` duplicated; `uv.lock` needs refresh | [DEPENDENCY_AUDIT.md](DEPENDENCY_AUDIT.md) |
| 5 | AI / ML dependencies | **READY** | **0 LLM SDKs in runtime**; core is 100% deterministic & local-first | [AI_AND_MODEL_DEPENDENCY_AUDIT.md](AI_AND_MODEL_DEPENDENCY_AUDIT.md) |
| 6 | Open-source licensing | **NEEDS LEGAL REVIEW** | Apache-2.0 `LICENSE` has placeholder copyright; missing `NOTICE`; outdated `THIRD_PARTY_NOTICES`; ownership transfer to EVLOX unconfirmed | [OPEN_SOURCE_AND_LICENSE_AUDIT.md](OPEN_SOURCE_AND_LICENSE_AUDIT.md) |
| 7 | Product naming & branding | **NEEDS CLEANUP** | `README.md`, `CONTRIBUTING.md`, `cli.py` still carry research framing; no EVLOX links | [BRAND_AND_NAMING_AUDIT.md](BRAND_AND_NAMING_AUDIT.md) |
| 8 | EVLOX brand separation | **NEEDS CLEANUP** | Remote points to personal `midlajmidu/graphlox`; no `[project.urls]` / `SECURITY.md` | [EVLOX_PRODUCT_SEPARATION.md](EVLOX_PRODUCT_SEPARATION.md) |
| 9 | Research / product boundary | **NEEDS REFACTOR** | ~79 non-product Python files ship inside wheel; `adco_v121` eagerly loaded | [RESEARCH_PRODUCT_BOUNDARY_AUDIT.md](RESEARCH_PRODUCT_BOUNDARY_AUDIT.md) |
| 10 | Security & privacy | **NEEDS CLEANUP** | Runtime hardened; `.env.local` untracked & safe; `124` files contain `/Users/asifrec`; rotate any chat-shared API keys | [PUBLIC_REPOSITORY_SECURITY_AUDIT.md](PUBLIC_REPOSITORY_SECURITY_AUDIT.md) |
| 11 | Documentation | **NEEDS CLEANUP** | `0` broken links; duplicate CLI/dev/arch docs; `CONTRIBUTING.md` outdated (`Python 3.11+`) | [DOCUMENTATION_AUDIT.md](DOCUMENTATION_AUDIT.md) |
| 12 | Product architecture & quality | **READY** | Unified `GraphLoxProductService`, `0.2.0` aligned, 263/263 tests pass | [PRODUCT_CODE_QUALITY_AUDIT.md](PRODUCT_CODE_QUALITY_AUDIT.md) |
| 13 | Packaging | **BLOCKER** *(for public launch)* | `uv.lock` out of sync with `pyproject.toml`; wheel includes research modules; Node.js build unverified | [RESEARCH_PRODUCT_BOUNDARY_AUDIT.md](RESEARCH_PRODUCT_BOUNDARY_AUDIT.md) |
| 14 | Public repository readiness | **BLOCKER** | Missing `NOTICE`, `SECURITY.md`, filled `LICENSE` copyright, EVLOX org repo, Node build verification | [CLEANUP_PLAN.md](CLEANUP_PLAN.md) |
| 15 | Frozen research integrity | **PROTECTED** | `V33` `9/9`, `v2.8–v3.1` `30/30` verified intact; **zero research files modified** | [CLEANUP_PLAN.md](CLEANUP_PLAN.md) |

---

## 3. Quantitative Summary
- **Total files inspected (git-relevant):** **`11,715`** (`326` tracked, `11,389` untracked)
- **Files recommended to KEEP (public product repo):** ~`220` (`src/` product + core ADCO, `studio/`, `packages/`, canonical `skills/`, `tests/`, core `docs/`, root configs)
- **Files recommended to ARCHIVE (separate research repo/branch, NOT deleted):** ~`11,460` (`research/`, `experiments/`, `audit/`, `GraphLox_Phase4_Execution_Package/`, `src/graphlox/product/v28–v33/`, `adco_v13/`, `live_eval/`, `pilot/`)
- **Files recommended to REMOVE (safe generated junk / unused):** `1` unused npm package (`lucide-react` unless wired), duplicate `scipy` entry, plus `.gitignore` rules hiding `481` untracked `.sqlite-shm`/`.sqlite-wal`/`.lock` files
- **Files recommended to REFACTOR:** `pyproject.toml` (wheel excludes + `[project.urls]` + dedupe `scipy`), `src/graphlox/__init__.py` (optional lazy `adco_v121`), `README.md`, `CONTRIBUTING.md`, `docs/` consolidation, `skills/` consolidation
- **Dependencies reviewed:** `11` direct/optional Python packages + `7` transitive Python runtime packages + `12` JS packages (`1` unused: `lucide-react`)
- **AI-related dependencies in runtime:** **`0`** (11 files reference LLM providers, all outside core product runtime)
- **License issues identified:** Placeholder `LICENSE` copyright, missing `NOTICE`, outdated `THIRD_PARTY_NOTICES`, `certifi` (`MPL-2.0`) transitive review, `tree-sitter`/`pathspec` unspecified wheel metadata, npm transitive licenses unverified (no Node.js)
- **Public-release blockers:** (1) EVLOX copyright/ownership & `LICENSE`/`NOTICE` completion, (2) Rotate any chat-shared API keys, (3) Refresh `uv.lock` & narrow wheel package includes, (4) Rebrand `README.md`/`CONTRIBUTING.md` & transfer to EVLOX GitHub org, (5) Verify `studio/` Vite build & `npm-graphlox` launcher on a Node >= 18 host.

## 4. Exact Safe Cleanup Actions (Ready to Execute Immediately on Approval)
1. Add `*.sqlite-shm`, `*.sqlite-wal`, `*.lock`, `.graphlox/`, `studio/node_modules/`, `studio/dist/`, `src/graphlox/studio_product/studio_dist/` to `.gitignore`.
2. Remove unused `lucide-react` from `studio/package.json` (or wire icons).
3. Remove duplicate `scipy` entry from `[project.optional-dependencies].experiments` in `pyproject.toml`.
4. Scrub `/Users/asifrec` local paths from `docs/product/*.md`.

## 5. Actions Awaiting Explicit Owner / Legal Approval
- Updating `LICENSE` copyright owner to **EVLOX**, creating `NOTICE`, refreshing `THIRD_PARTY_NOTICES`.
- Running `uv lock` and excluding research subpackages from the Python wheel.
- Archiving `research/`, `experiments/`, `audit/`, `GraphLox_Phase4_Execution_Package/`, and `src/graphlox/product/v28–v33/` to a separate research repository.
- Transferring GitHub remote to EVLOX org and rewriting `README.md` / `CONTRIBUTING.md` / `cli.py` branding.
- Manually inspecting `experiments/research_benchmark/overnight_full_campaign/retrieval/raw/pallets__flask-5014/*.json` secret-pattern matches.
- Rotating any previously shared API keys in OpenRouter/Anthropic dashboards.
