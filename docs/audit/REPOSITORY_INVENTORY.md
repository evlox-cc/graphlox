# Repository Inventory (`REPOSITORY_INVENTORY.md`)

**Date:** 2026-12-31  
**Repository:** `graphlox` (`main` @ `efcfc1575b89162159012dd3b7c69396669260ee`)  
**Remote:** `https://github.com/midlajmidu/graphlox.git`  
**Total git-relevant files:** **`11,715`** (`326` tracked, `11,389` untracked)

---

## 1. Top-Level Directory Inventory

| Path | Files | Tracked | Untracked | Size | Purpose | Classification |
|---|---:|---:|---:|---:|---|---|
| `src/` | 184 | 96 | 88 | 2.41 MB | Core library, frozen ADCO, evaluation runners, product engines, Studio backend | **KEEP / SPLIT** (see §2) |
| `studio/` | 11 | 0 | 11 | 0.04 MB | React/TypeScript/Vite/Cytoscape.js frontend source | **KEEP** (needs Node build) |
| `packages/` | 3 | 0 | 3 | <0.01 MB | Lightweight npm CLI launcher (`packages/npm-graphlox/`) | **KEEP** (private, unpublished) |
| `skills/` | 2 | 0 | 2 | 0.01 MB | `skills/graphlox/SKILL.md` + `skills/graphlox-repository-intelligence/SKILL.md` | **REFACTOR** (consolidate to 1 canonical skill) |
| `tests/` | 69 | 47 | 22 | 0.64 MB | Unit, product, live_eval, pilot, and fixture tests | **KEEP** |
| `docs/` | 42 | 24 | 18 | 0.17 MB | Core docs, ADRs, product docs, verification reports | **REFACTOR** (organize product vs contributor vs research) |
| `examples/` | 6 | 6 | 0 | 0.01 MB | Usage examples | **KEEP** |
| `scripts/` | 1 | 1 | 0 | <0.01 MB | Repository utility script | **KEEP / INVESTIGATE** |
| `.github/` | 2 | 2 | 0 | <0.01 MB | `workflows/ci.yml`, `ISSUE_TEMPLATE/README.md` | **REFACTOR** |
| `(root)` | 9 | 9 | 0 | 0.27 MB | `pyproject.toml`, `uv.lock`, `README.md`, `LICENSE`, `THIRD_PARTY_NOTICES`, `CONTRIBUTING.md`, `.gitignore`, `.editorconfig`, `.env.example` | **KEEP / UPDATE** |
| `research/` | 8,289 | 52 | 8,237 | 31.70 MB | Specs, phase reports, and **8,237 untracked raw logs/outputs** | **ARCHIVE** (separate from public product repo/package) |
| `experiments/` | 3,006 | 89 | 2,917 | 69.77 MB | Benchmark harnesses, datasets, pilot demos, and raw outputs (`190` `.sqlite-shm`, `190` `.sqlite-wal`, `101` `.lock`) | **ARCHIVE** (do not ship in wheel) |
| `audit/` | 77 | 0 | 77 | 0.27 MB | Historical point-in-time engineering audits | **ARCHIVE** |
| `GraphLox_Phase4_Execution_Package/` | 14 | 0 | 14 | 0.01 MB | One-off Phase 4 execution packet | **ARCHIVE** |

---

## 2. `src/graphlox/` Subpackage Inventory

| Subpackage | Files | Tracked | Size | Runtime Required (Product)? | Classification |
|---|---:|---:|---:|---|---|
| `studio_product/` | 9 | 0 | 195.6 KB | **YES** (CLI `status`/`mcp`/`open`/`doctor`, MCP, Local API, Studio SPA) | **KEEP** |
| `product/` *(core + parsers + task_understanding)* | 24 | 0 | 307.2 KB | **YES** (polyglot graph, SQLite store, security, traversal) | **KEEP** |
| `product/v27/` | 5 | 0 | 83.0 KB | **YES** (optional `hybrid_v27` engine) | **KEEP** |
| `product/v28_candidate/` | 2 | 0 | 33.8 KB | NO | **ARCHIVE** |
| `product/v28_coding_reliability/` | 5 | 0 | 84.8 KB | NO | **ARCHIVE** |
| `product/v29_debug/` | 5 | 0 | 67.8 KB | NO | **ARCHIVE** |
| `product/v30_coding_intelligence/` | 8 | 0 | 56.3 KB | NO | **ARCHIVE** |
| `product/v31_context_investigation/` | 4 | 0 | 55.7 KB | NO | **ARCHIVE** |
| `product/v32_bottleneck_corrections/` | 7 | 0 | 67.7 KB | NO (locked baseline) | **PROTECTED / ARCHIVE** |
| `product/v33_engineering_campaign/` | 8 | 0 | 195.4 KB | NO (frozen `V33_FROZEN_MANIFEST`) | **PROTECTED / ARCHIVE** |
| `optimization/` | 7 | 7 | 60.5 KB | YES (ADCO v1.1 + `TiktokenTokenizer`) | **PROTECTED / KEEP** |
| `adco_v121/` | 10 | 9 | 242.7 KB | YES (ADCO v1.2.1; `accel.py` pulls `numpy`/`scipy`) | **PROTECTED / KEEP** |
| `adco_v13/` | 8 | 0 | 71.3 KB | NO (research prototype) | **ARCHIVE** |
| `intelligence/`, `ingestion/`, `parsing/`, `graph/`, `assembly/`, `persistence/`, `models/`, `interfaces/`, `integrations/` | 53 | 53 | 402.7 KB | YES (core ADCO Python pipeline) | **KEEP** |
| `benchmarks/` | 5 | 5 | 61.0 KB | NO (offline benchmark suite) | **ARCHIVE / DEV-ONLY** |
| `live_eval/` | 12 | 10 | 249.8 KB | NO (Phase 4 SWE-bench live runner) | **ARCHIVE / RESEARCH** |
| `pilot/` | 13 | 13 | 183.4 KB | NO (Arm A/B pilot runner) | **ARCHIVE / RESEARCH** |
| `(module)` (`__init__`, `api`, `cli`, ...) | 4 | 4 | 62.4 KB | **YES** | **KEEP** |

---

## 3. File Type & Generated-Artifact Findings
- Top extensions: `.txt` (`3,483`), `.log` (`3,205`), `.json` (`2,112`), `.patch` (`1,713`), `.md` (`343`), `.py` (`311`), `.sqlite-shm` (`190`), `.sqlite-wal` (`190`), `.lock` (`101`).
- **3,587 potential generated/sensitive-named files** detected, predominantly inside `experiments/` and `research/`.
- **Tracked log files in Git:** 8 `test_stdout.log` / `test_stderr.log` files under `experiments/pilot/mocked_example/`.
- **`.gitignore` gaps (confirmed):** Missing `*.sqlite-shm`, `*.sqlite-wal`, `*.lock`, and `.graphlox/`.
- **Untracked local secret file on disk:** `.env.local` exists locally (properly gitignored; NOT tracked or committed).
