# Repository Separation Report (`REPOSITORY_SEPARATION_REPORT.md`)

**Date:** 2026-12-31  
**Product Repository:** `/Users/asifrec/Desktop/graphlox` (`main` @ `efcfc1575b89162159012dd3b7c69396669260ee`)  
**Research Archive Repository:** `/Users/asifrec/Desktop/graphlox-research`

---

## 1. Separation Summary
All historical research, experiments, benchmarks, frozen specifications, audits, `adco_v13`, and `product/v28`–`v33` candidate packages were **safely copied and SHA-256 verified** (`11,681` files, **`6,299.87 MB`**, **`0` hash mismatches**) into `/Users/asifrec/Desktop/graphlox-research`, with original Git commits preserved under `refs/heads/origin-history` inside the research repo.

**Originals in `graphlox` were NOT deleted** because:
1. 8 existing test files read directly from `research/` and `experiments/`.
2. `src/graphlox/cli.py` still wires `eval`, `pilot`, and `benchmark` subcommands to `live_eval`, `pilot`, and `benchmarks`.
3. `V33_FROZEN_MANIFEST.json` / `V32_LOCKED_SNAPSHOT` check relative paths inside `graphlox`.
4. Per preservation rules, destructive removal waits for explicit approval after full verification.

## 2. Verification Matrix
| Check | Status | Evidence |
|---|---|---|
| Research archive created & SHA-256 verified | **PASS** | `11,681` files copied, `6,299.87 MB`, `0` mismatches |
| Git history preserved non-destructively | **PASS** | `graphlox` history untouched; 3 commits fetched to `graphlox-research` (`origin-history`) |
| Frozen manifests verified in `graphlox-research` | **PASS** | `V33` `9/9`, `v2.8` `3/3`, `v28-CR` `6/6`, `v2.9` `6/6`, `v3.0` `9/9`, `v3.1` `6/6` (`V32` `4/7` pre-existing `RC-V33-00`) |
| Zero product runtime dependency on `graphlox-research` | **PASS** | `0` references to `graphlox-research` in `src/` |
| Product CLI (`--version`, `init`, `index --product`, `doctor`) | **PASS** | `graphlox 0.2.0`, `healthy: true` |
| Product MCP STDIO server | **PASS** | 10 tools discovered, `get_task_context` `isError: false` |
| Product Local API & Studio HTML | **PASS** | `/api/health` `200` (`version: 0.2.0`), `/` `200` (`GraphLox Studio`) |
| Full unit regression suite (`tests/unit/`) | **PASS** | `263/263 passed` (`exit 0`, `24s`, 3 pre-existing `PytestCollectionWarning`s) |
| Originals pruned from `graphlox` | **BLOCKED** *(awaiting approval)* | Left intact to prevent breaking 8 tests & legacy CLI subcommands |

## 3. Files Retained in Product Repository (`graphlox/`)
- Production runtime: `src/graphlox/studio_product/`, `src/graphlox/product/{core,parsers,task_understanding,v27}/`, core `src/graphlox/{ingestion,parsing,graph,intelligence,optimization,adco_v121,assembly,persistence,models,interfaces,integrations}/`, `studio/`, `packages/npm-graphlox/`, `skills/graphlox-repository-intelligence/`, `tests/`, `docs/`, `README.md`, `pyproject.toml`.
- Temporarily retained shared modules (also preserved in `graphlox-research/benchmarks/`): `src/graphlox/live_eval/`, `src/graphlox/pilot/`, `src/graphlox/benchmarks/`, plus original `research/`/`experiments/`/`audit/`/`GraphLox_Phase4_Execution_Package/`/`product/v28–v33/`/`adco_v13/` pending explicit pruning approval.

## 4. Safe Next Step (When Approved)
To complete physical slimming of `/Users/asifrec/Desktop/graphlox`, approve removal of the already-verified untracked research directories (`audit/`, `GraphLox_Phase4_Execution_Package/`, `src/graphlox/product/v28–v33/`, `src/graphlox/adco_v13/`, and their matching `historical-tests`) and decoupling of `eval`/`pilot`/`benchmark` CLI subcommands.
