# 01 — Node.js & npm Launcher Runtime Validation (0.3.11)

**Actual Environment:** macOS x86_64 (disposable user-space Node v22.14.0 in /tmp/gx_node22, zero system-wide installs) (`Node v22.14.0`, `npm 10.9.2`, `npx 10.9.2`)  
**Execution Method:** Disposable user-space Node 22 LTS extracted to `/tmp/gx_node22` (zero system-wide installs; cleaned up after validation).  
**Result (macOS):** **`PASS` (`12/12` runtime scenarios passed)**  
**Result (Linux / Windows):** **`BLOCKED`** (pinned CI job added in `.github/workflows/cross-platform-release-validation.yml`, not yet executed)

---

## 1. Installed Package Inspection
- Actual packed & installed package: `node_modules/graphlox/` (`package.json` `"name": "graphlox"`, `"version": "0.2.0"`, `"private": true`).
- Installed files verified: `README.md, bin/graphlox.js, package.json`.
- **Naming Transparency:** The private preparation package is named `graphlox` (not `@evlox/graphlox`), so local runtime testing executed `npx --no-install graphlox --help`, `--version`, `mcp`, and `open` without altering package visibility or publishing.

## 2. 12-Scenario Runtime Execution Matrix (macOS)

| Test Name | Actual Environment | Execution Method | Result | Evidence |
|---|---|---|---|---|
| `01_npm_pack_and_local_install` | `macOS x86_64 (disposable user-space Node v22.14.0 in /tmp/gx_node22, zero system-wide installs)` | Real `npm`/`npx`/`node` subprocess | **PASS** | `external_validation_results.json` |
| `02_npx_help_and_version_via_GRAPHLOX_PYTHON` | `macOS x86_64 (disposable user-space Node v22.14.0 in /tmp/gx_node22, zero system-wide installs)` | Real `npm`/`npx`/`node` subprocess | **PASS** | `external_validation_results.json` |
| `03_python_discovery_on_PATH` | `macOS x86_64 (disposable user-space Node v22.14.0 in /tmp/gx_node22, zero system-wide installs)` | Real `npm`/`npx`/`node` subprocess | **PASS** | `external_validation_results.json` |
| `04_local_dot_venv_discovery_and_reuse` | `macOS x86_64 (disposable user-space Node v22.14.0 in /tmp/gx_node22, zero system-wide installs)` | Real `npm`/`npx`/`node` subprocess | **PASS** | `external_validation_results.json` |
| `05_python_missing_error` | `macOS x86_64 (disposable user-space Node v22.14.0 in /tmp/gx_node22, zero system-wide installs)` | Real `npm`/`npx`/`node` subprocess | **PASS** | `external_validation_results.json` |
| `06_python_incompatible_version_error` | `macOS x86_64 (disposable user-space Node v22.14.0 in /tmp/gx_node22, zero system-wide installs)` | Real `npm`/`npx`/`node` subprocess | **PASS** | `external_validation_results.json` |
| `07_compatible_python_missing_graphlox_guidance` | `macOS x86_64 (disposable user-space Node v22.14.0 in /tmp/gx_node22, zero system-wide installs)` | Real `npm`/`npx`/`node` subprocess | **PASS** | `external_validation_results.json` |
| `08_arg_forwarding_spaces_unicode_and_multi_root` | `macOS x86_64 (disposable user-space Node v22.14.0 in /tmp/gx_node22, zero system-wide installs)` | Real `npm`/`npx`/`node` subprocess | **PASS** | `external_validation_results.json` |
| `09_npx_mcp_env_forwarding_and_unicode` | `macOS x86_64 (disposable user-space Node v22.14.0 in /tmp/gx_node22, zero system-wide installs)` | Real `npm`/`npx`/`node` subprocess | **PASS** | `external_validation_results.json` |
| `10_npx_multi_repo_isolation` | `macOS x86_64 (disposable user-space Node v22.14.0 in /tmp/gx_node22, zero system-wide installs)` | Real `npm`/`npx`/`node` subprocess | **PASS** | `external_validation_results.json` |
| `11_exit_code_propagation` | `macOS x86_64 (disposable user-space Node v22.14.0 in /tmp/gx_node22, zero system-wide installs)` | Real `npm`/`npx`/`node` subprocess | **PASS** | `external_validation_results.json` |
| `12_npx_open_and_sigterm_forwarding` | `macOS x86_64 (disposable user-space Node v22.14.0 in /tmp/gx_node22, zero system-wide installs)` | Real `npm`/`npx`/`node` subprocess | **PASS** | `external_validation_results.json` |

## 3. Bonus Closure — React/Vite Studio Build & Real Headless Chrome 159 Verification
- **React/TypeScript/Vite Build (`studio/` isolated copy, Node `v22.14.0`):** **`PASS`** in `23.7s` (`3` built assets: `assets/index-7JTZ_J_9.js, assets/index-TlXTTSgE.css, index.html`).
- **Real Headless `Google Chrome 159.0.8154.113` against live `graphlox open`:** **`PASS`** across `/`, `/cost-optimization`, `/graph`, `/settings` with **zero JS console errors**!

## 4. Limitations
- Verified natively on **macOS x86_64** only; Linux and Windows npm launcher runs require executing `.github/workflows/cross-platform-release-validation.yml` on GitHub Actions.
