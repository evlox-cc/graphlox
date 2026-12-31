# GraphLox Product — Verification Baseline (`VERIFICATION_BASELINE.md`)

**Date:** 2026-12-31  
**Repository:** `/Users/asifrec/Desktop/graphlox`  
**Branch / HEAD:** `main` @ `efcfc1575b89162159012dd3b7c69396669260ee`

---

## 1. Repository & Git Working-Tree State

- **Modified tracked files (pre-existing research/eval work before product verification):**
  - `src/graphlox/adco_v121/{engine,intelligence,objective,rendering}.py`
  - `src/graphlox/live_eval/{__init__,docker_runner,orchestrator,providers,schema,store}.py`
  - `tests/unit/live_eval/test_docker_store_orchestrator_cli.py`
- **Modified tracked files (from product implementation):**
  - `README.md`, `pyproject.toml`, `src/graphlox/cli.py`
- **Untracked product directories/files:**
  - `src/graphlox/studio_product/`
  - `studio/`
  - `skills/graphlox-repository-intelligence/`
  - `packages/npm-graphlox/`
  - `docs/product/`
  - `tests/unit/product/test_studio_product.py`
- **Other pre-existing untracked directories (untouched):**
  - `GraphLox_Phase4_Execution_Package/`, `audit/`, `experiments/adco_v13/`, `experiments/research_benchmark/`, `research/...`, `src/graphlox/adco_v121/accel.py`, `src/graphlox/adco_v13/`, `src/graphlox/live_eval/{patch_validator,spending}.py`, `src/graphlox/product/`, `tests/unit/adco_v121/test_accel_equivalence.py`, `tests/unit/adco_v13/`, `tests/unit/live_eval/...`, `tests/unit/product/test_v*`.

## 2. Baseline Test Results (Pre-Stabilization)

- `tests/unit/product/test_studio_product.py`: **6/6 passed** (`1.43s`)
- `tests/unit/` (full unit suite): **261/261 passed** (`exit 0`, `21s`, 3 pre-existing `PytestCollectionWarning`s in `adco_v13/config.py` and `v32_bottleneck_corrections/patch_safety_policy.py`)

## 3. Protected Research Manifest Verification

| Manifest | Result |
|---|---|
| `experiments/research_benchmark/v33_comprehensive_audit/V33_FROZEN_MANIFEST.json` | **9/9 OK (`fail=0`)** |
| `V32_LOCKED_SNAPSHOT` (from `run_matched_v33_eval.py`) | **10/10 OK (`fail=0`)** |
| `frozen_candidate_checksums.json` (`v2.8`) | **3/3 OK (`fail=0`)** |
| `frozen_cr_checksums.json` (`v28-CR`) | **6/6 OK (`fail=0`)** |
| `frozen_v29_checksums.json` (`v2.9`) | **6/6 OK (`fail=0`)** |
| `frozen_v30_checksums.json` (`v3.0`) | **9/9 OK (`fail=0`)** |
| `frozen_v31_checksums.json` (`v3.1`) | **6/6 OK (`fail=0`)** |
| `experiments/research_benchmark/v32_final_release/FROZEN_V32_MANIFEST.json` | **4/7 OK (3 pre-existing mismatches — detailed below)** |

### Investigation of the 3 `FROZEN_V32_MANIFEST.json` Differences

| File Path | Expected SHA-256 (`17:05 IST`) | Actual SHA-256 | File mtime | Historical Explanation | Product Work Altered It? |
|---|---|---|---|---|---|
| `src/graphlox/product/v32_bottleneck_corrections/__init__.py` | `3f33e1d4c3a548f9c54a8cc26250227d2faa2bd718eb5e1c776c2fec700f8c54` | `705a3737aa22b31c2e578a184319ed29203a2e5d6d09bdbe078000a28aee07b7` | `2026-12-29 17:08:56` | Pre-existing drift during the `v3.2` Context Packing Investigation (`17:08 IST`) prior to `v3.3`, recorded as `RC-V33-00` in `V33_ROOT_CAUSE_REGISTER.md` and `V33_BASELINE_INVENTORY.md`. | **NO** (2 days older than `studio_product/`) |
| `src/graphlox/product/v32_bottleneck_corrections/retrieval_fixes.py` | `55420c6e2093088c1b9ae00ef322843860c61752a77ba0215b409c50d7e9a0fe` | `b61a05f1e3f8b49e51b94b7769db94c38c6539f25cd1d2372816e4ba6ea06eea` | `2026-12-29 17:08:32` | Same pre-existing `v3.2` Context Packing Investigation drift (`RC-V33-00`). Matches locked hash in `V33_BASELINE_INVENTORY.md` & `run_matched_v33_eval.py`. | **NO** |
| `src/graphlox/product/v32_bottleneck_corrections/v32_orchestrator.py` | `04ccdb172905a83a78c71d3d61c60e349d53ea9b6af171095be1251fac054e11` | `9db3a4607a86c6999e2467f6d886538c16f1084afecd86559d0c130ffed5518b` | `2026-12-29 17:13:36` | Same pre-existing `v3.2` Post-Expansion Context Quality Audit drift (`RC-V33-00`). Matches locked hash in `V33_BASELINE_INVENTORY.md` & `run_matched_v33_eval.py`. | **NO** |

> **Correction noted:** The earlier `IMPLEMENTATION_REPORT.md` described these 3 files broadly as "`v3.3` campaign deltas"; independent verification proves they occurred on `2026-12-29 17:08–17:13 IST` during the **`v3.2` context-packing / post-expansion audits**, *prior* to `v3.3`, and are already cataloged as `RC-V33-00`.

## 4. Environment & Toolchain Limitations

- **Python:** `3.12.16` (`.venv/bin/python`, editable `graphlox 0.1.0`). Note: `pip` is not installed inside `.venv`; package management is via `uv 0.14.0`.
- **Installed packages:** `tree-sitter 0.27.0`, `tree-sitter-python 0.25.0`, `networkx 3.7`, `numpy 2.5.5`, `scipy 1.18.1`, `tiktoken 0.14.0`, `requests 2.34.2`, `pytest 9.2.0`, `pytest-cov 7.1.0`, `ruff 0.17.7`, `mypy 2.4.1`.
- **Missing optional Python packages:** `mcp`, `fastapi`, `uvicorn`, `starlette`, `httpx`, `pydantic`.
- **Missing Node.js toolchain:** `node`, `npm`, `npx`, and `brew` are NOT installed anywhere on this Mac (`/opt/homebrew/bin`, `/usr/local/bin`, `~/.nvm`, `~/.fnm`, `~/.volta` checked).
- **Docker:** `/Users/asifrec/.docker/bin/docker` exists (not needed for product verification).

## 5. Verification Plan

1. **Phase 2 (MCP):** Audit STDIO JSON-RPC protocol edge cases (negotiation, framing, batch/malformed JSON, all 10 tools across valid/invalid/empty/missing-repo/secret cases, clean shutdown, stdout/stderr purity).
2. **Phase 3 (Node/React Studio):** Check whether Node.js can be inspected/built; audit `studio/` TypeScript/Vite/API code strictly and report real blockers honestly.
3. **Phase 4 (E2E):** Build a realistic multi-module temporary Python repo AND a larger repo; run complete CLI → MCP → API → telemetry workflow and benchmark latencies/memory.
4. **Phase 5 (Data Integrity):** Trace exact context parity from engine → service → MCP → telemetry → Studio Context Inspector; verify token counts with `tiktoken`; check status honesty on empty/failed/truncated runs.
5. **Phase 6 (Security & Privacy):** Active attack tests for path traversal, symlink escape, `.env`/secret scrubbing across MCP/API/logs/telemetry, localhost/CORS/Host header checks, all 3 privacy modes, retention pruning.
6. **Phase 7 (CLI & Packaging):** Test every CLI command (`--help`, bad args, exit codes, spaces in paths); build wheel + sdist locally via `uv build`; install into a clean temp venv and smoke-test; inspect `packages/npm-graphlox/bin/graphlox.js`.
7. **Phase 8 (Frontend Quality):** Audit `studio_ui/index.html` and `studio/src/` for real UX/bug defects and fix safe issues.
8. **Phase 9 (Regression):** Run full unit tests, new stabilization tests, E2E checks, and frozen manifest checks.
9. **Phase 10 (Release Readiness):** Produce `docs/product/RELEASE_READINESS_REPORT.md`.
