# GraphLox 0.3.10 — Final Release Checklist

**Package Version:** `0.2.0` (Unchanged) | **Date:** 2027-01-01 | **Final Status:** **`PARTIALLY READY`**

## Release Gate Checklist (`9 PASS` / `0 FAIL` / `4 BLOCKED`)

- [x] **RG-01 [PASS]** — Independent 0.3.9 baseline verification & zero unresolved internal code defects *(Evidence: `docs/audit/cost-optimization/040/01_INDEPENDENT_039_VERIFICATION.md`)*
- [x] **RG-02 [PASS]** — Clean Python installations (pip + uv x wheel + sdist, no dev/optional deps, neutral /tmp cwd) *(Evidence: `docs/audit/cost-optimization/040/python_installation_results.json`)*
- [ ] **RG-03 [BLOCKED]** — Node.js / npm launcher runtime validation across macOS, Linux, Windows *(Evidence: `docs/audit/cost-optimization/040/npm_validation_results.json`)*
- [x] **RG-04 [PASS]** — GraphLox Studio production validation (zero-build UI served by installed wheel) *(Evidence: `docs/audit/cost-optimization/040/studio_validation_results.json`)*
- [ ] **RG-05 [BLOCKED]** — React/Vite Studio bundle build (`studio_dist`) & live browser console audit *(Evidence: `docs/audit/cost-optimization/040/studio_validation_results.json`)*
- [x] **RG-06 [PASS]** — Real MCP STDIO integration for Claude Code, Cursor, VS Code, Windsurf configs *(Evidence: `docs/audit/cost-optimization/040/ide_integration_results.json`)*
- [x] **RG-07 [PASS]** — Complete, accurate, tested product documentation (all 12 areas) *(Evidence: `docs/audit/cost-optimization/040/06_DOCUMENTATION_COMPLETION_AUDIT.md`)*
- [x] **RG-08 [PASS]** — Cross-platform compatibility — macOS native runtime *(Evidence: `docs/audit/cost-optimization/040/cross_platform_results.json`)*
- [ ] **RG-09 [BLOCKED]** — Cross-platform compatibility — Linux & Windows native runtime *(Evidence: `docs/audit/cost-optimization/040/cross_platform_results.json`)*
- [x] **RG-10 [PASS]** — Defensive security & failure-recovery audit (20 scenarios) *(Evidence: `docs/audit/cost-optimization/040/security_results.json`)*
- [x] **RG-11 [PASS]** — Performance, startup latency, DB stability & bounded cache verification *(Evidence: `docs/audit/cost-optimization/040/performance_results.json`)*
- [ ] **RG-12 [BLOCKED]** — Honest 6-way cost optimization accounting & live paid API savings verification *(Evidence: `docs/audit/cost-optimization/040/cost_evidence.json`)*
- [x] **RG-13 [PASS]** — Full regression suite & artifact/research integrity *(Evidence: `docs/audit/cost-optimization/040/regression_results.json`)*

## Pre-Publication Actions (Only When Explicitly Authorized by Maintainer)
1. Run CI workflow on Linux + Windows Python 3.12 runners to close `RG-09`.
2. Run Node 22 LTS build & launcher smoke tests (`studio/` Vite build + `packages/npm-graphlox/`) to close `RG-03` & `RG-05`.
3. Perform desktop IDE GUI click-throughs (Claude Code, Cursor, VS Code, Windsurf) and live browser console check.
4. Execute one user-approved live 3-arm Claude API evaluation (after lifting `LIVE_EXECUTION_LOCKED`) before making any live financial savings claims (`RG-12`).
5. Tag and publish only after explicit maintainer approval.
