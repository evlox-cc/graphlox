# Complete Cleanup Plan (`CLEANUP_PLAN.md`)

**Date:** 2026-12-31  
> *No destructive or tracked-file cleanup was executed during this audit.* Actions below are prioritized and marked **SAFE** vs **NEEDS APPROVAL**.

---

## Priority 0 — Critical (Before Any Public Visibility)
| Action | Target | Reason | Risk | Approval? |
|---|---|---|---|---|
| Rotate any API keys ever pasted in chat transcripts | External provider dashboards (OpenRouter / Anthropic) | Out-of-band credential exposure risk | None | **OWNER ACTION** |
| Verify copyright ownership & update `LICENSE` appendix | `LICENSE` | Template placeholder `[yyyy] [name of copyright owner]` | Legal | **NEEDS LEGAL REVIEW** |
| Add `NOTICE` & update `THIRD_PARTY_NOTICES` | `NOTICE`, `THIRD_PARTY_NOTICES` | Apache-2.0 §4(d); currently omits `numpy`, `[product]`, npm deps | Low | **NEEDS APPROVAL** |
| Manually inspect `pallets__flask-5014/*.json` secret-pattern matches | `experiments/research_benchmark/overnight_full_campaign/retrieval/raw/pallets__flask-5014/` | Confirm strings are Flask test/source code, not real keys | Low | **NEEDS APPROVAL** |
| Refresh `uv.lock` | `uv.lock` | Sync with updated `pyproject.toml` (`0.2.0`, `numpy`, `scipy`, `[product]`) so CI `--frozen` passes | Low | **NEEDS APPROVAL** |

## Priority 1 — Public Release Blockers
| Action | Target | Reason | Risk | Approval? |
|---|---|---|---|---|
| Add `*.sqlite-shm`, `*.sqlite-wal`, `*.lock`, `.graphlox/`, `studio/node_modules/`, `studio/dist/`, `studio_dist/` | `.gitignore` | Stops 481+ generated SQLite/lock files polluting `git status` | Very low | **SAFE (reversible)** |
| Scrub `/Users/asifrec` personal paths from product docs | `docs/product/*.md` (5 files) | Remove personal username/path before public release | Very low | **SAFE** |
| Exclude historical eval/research packages from runtime wheel | `pyproject.toml` (`[tool.setuptools.packages.find]`) | Stops shipping ~79 non-product files (`v28–v33`, `adco_v13`, `live_eval`, `pilot`, `benchmarks`) | Medium (verify CLI `eval`/`pilot` if kept) | **NEEDS APPROVAL** |
| Rebrand `README.md`, `CONTRIBUTING.md`, `cli.py` description, add `[project.urls]` | `README.md`, `CONTRIBUTING.md`, `src/graphlox/cli.py`, `pyproject.toml` | Present as **GraphLox by EVLOX** (`https://evlox.cc`), fix stale Python `3.11+` text | Low | **NEEDS APPROVAL** |
| Remove unused `lucide-react` dependency (or wire icons) | `studio/package.json` | 0 imports in `studio/src/` | Very low | **SAFE** |
| Transfer GitHub repo from `midlajmidu/graphlox` to EVLOX org | Git remote / GitHub | Independent product brand separation | Medium | **OWNER ACTION** |

## Priority 2 — Codebase Cleanup
| Action | Target | Reason | Risk | Approval? |
|---|---|---|---|---|
| Remove duplicate `scipy` entry in `[experiments]` | `pyproject.toml` | Already in core deps | Very low | **SAFE** |
| Archive/deprecate legacy `product/mcp_server.py` & older `skills/graphlox/SKILL.md` | `src/graphlox/product/mcp_server.py`, `skills/graphlox/` | Superseded by `studio_product/mcp_server.py` & `skills/graphlox-repository-intelligence/` | Low | **NEEDS APPROVAL** |
| Split `research/`, `experiments/`, `audit/`, `GraphLox_Phase4_Execution_Package/` to separate archive repo or release branch | Top-level dirs (11,386 files / 101.7 MB) | Keeps public developer repo small & clean while preserving full research history | High (reproducibility!) | **NEEDS APPROVAL** |
| Lazy-import `adco_v121` in `graphlox/__init__.py` | `src/graphlox/__init__.py` | Avoids pulling `numpy`/`scipy` for product-only users | Medium | **NEEDS APPROVAL** |

## Priority 3 — Organization & Open-Source Hygiene
- Add minimal OSS files: `SECURITY.md`, `CODE_OF_CONDUCT.md`, `CHANGELOG.md`, `.gitattributes`, `.github/PULL_REQUEST_TEMPLATE.md`, `.github/ISSUE_TEMPLATE/{bug_report,feature_request}.yml`.
- Consolidate duplicate docs (`docs/cli.md` vs `docs/product/CLI.md`, `docs/development.md` vs `docs/product/DEVELOPMENT.md`, 3 architecture docs).
- Move research-only docs (`pilot_*.md`) into `docs/research/`.

## Priority 4 — Future Improvements
- Add Node.js job to `.github/workflows/ci.yml` (`npm ci && npm run build` in `studio/`) + wheel build/smoke job.
- Publish `graphlox` to PyPI and `packages/npm-graphlox` to npm via trusted OIDC release workflow.
- Run transitive npm license check (`npx license-checker --summary`) once Node.js is installed.
