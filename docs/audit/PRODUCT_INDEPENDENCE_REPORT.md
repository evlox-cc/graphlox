# Product Independence Report (`PRODUCT_INDEPENDENCE_REPORT.md`)

**Date:** 2026-12-31  
**Product Repo:** `/Users/asifrec/Desktop/graphlox` (`0.2.0`)  
**Research Archive Repo:** `/Users/asifrec/Desktop/graphlox-research`  
**Status:** **WHEEL & RUNTIME INDEPENDENT (PASS) — Source-tree cleanup of original research files awaits explicit approval**

---

## 1. Audit of the 8 Tests Referencing `research/` & `experiments/`
All 8 tests were copied to `graphlox-research/historical-tests/` and **SHA-256 verified** (`copied_8_tests_verification.json`):

| Source Test (`graphlox/`) | Classification | Tracked? | Copied To (`graphlox-research/`) |
|---|---|---|---|
| `tests/unit/live_eval/test_dataset_and_reproducibility.py` | Research/eval test | Tracked | `historical-tests/live_eval/` |
| `tests/unit/live_eval/test_docker_store_orchestrator_cli.py` | Research/eval test | Tracked | `historical-tests/live_eval/` |
| `tests/unit/live_eval/test_openrouter_provider.py` | Research/eval test | Untracked | `historical-tests/live_eval/` |
| `tests/unit/live_eval/test_orchestrator_integration.py` | Research/eval test | Untracked | `historical-tests/live_eval/` |
| `tests/unit/pilot/test_pilot_remediation_b1_b8.py` | Research pilot test | Tracked | `historical-tests/pilot/` |
| `tests/unit/pilot/test_pilot_runner_integration.py` | Research pilot test | Tracked | `historical-tests/pilot/` |
| `tests/unit/pilot/test_provider_observability_and_config.py` | Research pilot test | Tracked | `historical-tests/pilot/` |
| `tests/unit/product/test_task_aware_engine.py` | **Mixed** (product engine + frozen spec checks) | Untracked | `historical-tests/product_mixed/` |

*Originals in `graphlox` were retained (no research files deleted, no Git history rewritten).*

## 2. CLI `eval`, `pilot`, and `benchmark` Decoupling
- **Finding:** `src/graphlox/cli.py` previously imported `graphlox.benchmarks`, `graphlox.live_eval`, and `graphlox.pilot` **at top level**, which would crash every command in a research-free wheel.
- **Fix applied:** Moved all 3 imports inside their command handlers (`benchmark`, `_handle_eval_command`, `_handle_pilot_command`) and replaced exception tuple references with class-name checks.
- **Behavior preserved:**
  - Inside a full source/research checkout: `graphlox eval`, `pilot`, and `benchmark` work **unchanged**.
  - Inside the standalone product wheel: those commands exit cleanly with `rc=1` and a clear message pointing to `graphlox-research` (zero tracebacks). All product commands (`init`, `index`, `status`, `inspect`, `mcp`, `open`, `doctor`, `--version`) work 100% independently.

## 3. Wheel Packaging Decoupling (`pyproject.toml`)
Added `[tool.setuptools.packages.find]` `exclude` rules removing:
`graphlox.live_eval*`, `graphlox.pilot*`, `graphlox.benchmarks*`, `graphlox.adco_v13*`, `graphlox.product.v28*`, `graphlox.product.v29*`, `graphlox.product.v30*`, `graphlox.product.v31*`, `graphlox.product.v32*`, `graphlox.product.v33*`.

- **Wheel before:** `672 KB` (`190` entries, `77` research entries)
- **Wheel after (clean build):** **`361 KB` (`113` entries, `0` research entries, `-46.3%` size!)**
- **`studio_ui/index.html` bundled:** `True`

## 4. Verification Results
- **Clean-venv standalone wheel test (`cwd=/tmp`, zero access to `graphlox-research`):**
  - `graphlox --version` → `graphlox 0.2.0`
  - `init`, `index --product`, `status`, `doctor` (`healthy: true`), `mcp` (`10` tools, `get_task_context` `isError: false`), Local API (`/api/health` `200`, `/` `200` `GraphLox Studio`) → **PASS**
  - `eval preflight`, `pilot validate-config`, `benchmark` → graceful `rc=1` message pointing to `graphlox-research` (no traceback) → **PASS**
- **Full repo unit suite:** **`263/263 passed`** (`exit 0`, `21s`, 3 pre-existing `PytestCollectionWarning`s)
- **Frozen manifests:** `V33_FROZEN_MANIFEST.json` **9/9**, `v2.8` **3/3**, `v28-CR` **6/6**, `v2.9` **6/6**, `v3.0` **9/9**, `v3.1` **6/6** (3 pre-existing `RC-V33-00` diffs in `FROZEN_V32_MANIFEST.json` untouched).

## 5. Remaining Dependencies & Unresolved Blockers
- **Only non-runtime reference in core product code:** docstring mentions of `research/28_adco_v1_2_1_specification.md` in `src/graphlox/adco_v121/{__init__,models}.py` (zero runtime reads).
- **Heavy core deps (`numpy`, `scipy`):** Still required by `graphlox/__init__.py` eagerly importing `adco_v121/accel.py`. Optional future refactor: lazy-import `adco_v121`.
- **Source-tree originals retained in `graphlox`:** Original `research/`, `experiments/`, `audit/`, `GraphLox_Phase4_Execution_Package/`, `live_eval/`, `pilot/`, `benchmarks/`, `adco_v13/`, and `product/v28–v33/` remain on disk in `graphlox` pending explicit deletion approval (note: removing `research/`/`experiments/` from the source checkout would break the 8 retained tests listed in §1 unless those tests are also moved out at the same time).
- **External-only items:** Node.js >= 18 is still absent on this Mac (`studio/` Vite build & `npm-graphlox` runtime test remain blocked).
