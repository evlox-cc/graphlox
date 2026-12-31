# GraphLox Product — Release Readiness Report

**Date:** 2026-12-31  
**Repository:** `/Users/asifrec/Desktop/graphlox` (`main` @ `efcfc1575b89162159012dd3b7c69396669260ee`)  
**Overall Release Status:** **READY FOR PYTHON/MCP LOCAL DISTRIBUTION (WITH DOCUMENTED NODE.JS BLOCKER)**

---

## 1. Executive Summary

Independent verification caught and resolved **10 real product, protocol, security, and packaging defects** — including two release-blocking issues (`numpy`/`scipy` missing from `[project].dependencies` in `pyproject.toml`, and `create_fastapi_app()` returning `422` on all `/api/*` routes) and one potential infinite-recursion bug in the npm launcher. The **Python package, CLI, zero-dependency STDIO MCP server, optional `FastMCP` adapter, optional `FastAPI` adapter, and zero-build GraphLox Studio SPA** all passed real end-to-end execution, official MCP SDK client interoperability (`mcp==1.30.0`), security/privacy attack tests, clean-venv wheel installation, and the full **262/262** unit regression suite.

Distribution of the **optional React/Vite frontend (`studio/`)** and **npm launcher runtime verification (`packages/npm-graphlox/`)** remain **BLOCKED** solely because Node.js/npm is not installed on this Mac.

## 2. Scorecard (Evidence-Based)

| Area | Status | Key Evidence |
|---|---|---|
| Product Core & Service Architecture | **PASS** | Isolated in `src/graphlox/studio_product/`; `hybrid_v27` routing fixed & tested |
| MCP Compatibility (Custom STDIO + Official Client) | **PASS** | Tested with real `mcp==1.30.0` `ClientSession` + `stdio_client`; 10/10 tools, version negotiation, `additionalProperties`, `isError`, clean EOF, pure `stdout` |
| Optional Official `FastMCP` Adapter | **PASS** | `build_official_mcp_app()` registered 10/10 tools under `mcp==1.30.0` |
| Local HTTP API (stdlib `ThreadingHTTPServer`) | **PASS** | 16+ routes verified live; localhost-only, DNS rebinding `Host` guard, traversal `403` |
| Optional `FastAPI` Adapter | **PASS** | Fixed nested annotation bug; verified `200`/`200`/`200`/`403`/`200` via `httpx.ASGITransport` |
| Live Zero-Build Studio UI (`studio_ui/index.html`) | **PARTIAL** | Served `200 OK` from built wheel; UI polish fixes applied; visual browser click-through not run |
| React/TypeScript/Vite Studio (`studio/`) | **BLOCKED** | Node.js/npm not installed locally; `npm install && npm run build` could not run |
| Real Repo E2E (`bookstore_app` + `126`-file repo) | **PASS** | `14.27ms`/`79.6ms` full index, exact context parity, `tiktoken` delta `0`, `104.3MB` peak RSS |
| Data Integrity & Token Accounting | **PASS** | Exact parity between service, MCP, and SQLite snapshots; `"Not measured"` when no GT |
| Security & Privacy Review | **PASS** | Fixed DB URL password scrubbing, `/etc` `403`, DNS rebinding `Host` check; all 3 privacy modes verified |
| CLI Commands & Exit Codes | **PASS** | All 7 commands (`init`, `index`, `status`, `mcp`, `open`, `inspect`, `doctor`) verified |
| Python Packaging (Wheel & Sdist) | **PASS** | Fixed missing `numpy`/`scipy` deps & `mcp<2.0` pin; built & verified in clean venv (unpublished) |
| npm Launcher (`packages/npm-graphlox/`) | **BLOCKED** | Fixed self-recursion bug via static review; runtime test blocked by missing Node.js (unpublished) |
| Regression Suite | **PASS** | **262/262 passed** (up from 261 baseline; 0 failures; 3 pre-existing warnings) |
| Frozen Research Integrity | **PASS** | `V33` `9/9`, `V32_LOCKED` `10/10`, `v2.8–v3.1` `30/30`; 3 `FROZEN_V32_MANIFEST.json` diffs confirmed pre-existing (`RC-V33-00`, `2026-12-29`) |

## 3. Summary of Fixes Applied During Stabilization
1. `src/graphlox/studio_product/mcp_server.py` — Fixed MCP version negotiation (`SUPPORTED_MCP_VERSIONS`), `additionalProperties: false` enforcement, strict `int` check (reject floats), `isError=True` on failed `get_task_context`, and non-blocking `ThreadPoolExecutor` timeout shutdown.
2. `src/graphlox/studio_product/security_util.py` *(new)* — Added URL-embedded credential scrubbing (`postgres://user:pass@host`), secret assignment scrubbing, extra token prefixes (`github_pat_`, `xox[baprs]-`, `hf_`), and `validate_repo_relative_path()`.
3. `src/graphlox/studio_product/service.py` — Wired `security_util`, fixed `hybrid_v27` to actually invoke `HybridRepoIntelligenceEngine`, and scrubbed `rendered` context before returning.
4. `src/graphlox/studio_product/telemetry.py` — Wired `security_util.redact_secrets`.
5. `src/graphlox/studio_product/local_api.py` — Added `validate_repo_relative_path()` (`403` on `/etc` & traversal), localhost `Host` header check (DNS rebinding guard), and fixed `create_fastapi_app()` postponed-annotation `422` bug.
6. `src/graphlox/studio_product/studio_ui/index.html` — Cleared stale graph selection on level/filter change and added client-side integer validation in Settings.
7. `pyproject.toml` — Added required `numpy>=2.0,<3.0` and `scipy>=1.16,<2.0` to `[project].dependencies`, and pinned `mcp>=1.0,<2.0` in `[project.optional-dependencies].product`.
8. `packages/npm-graphlox/bin/graphlox.js` — Fixed potential infinite self-recursion when globally installed on `PATH`.
9. `tests/unit/product/test_studio_product.py` — Added `test_stabilization_regressions_mcp_security_privacy_and_hybrid`.

## 4. Regression & Manifest Comparison
- **Tests before stabilization:** `261/261` passed (`6` product tests).
- **Tests after stabilization:** **`262/262` passed** (`7` product tests, `0` failures, `0` skipped, `3` pre-existing `PytestCollectionWarning`s in `adco_v13` and `v32_bottleneck_corrections`).
- **Frozen manifests:** `V33_FROZEN_MANIFEST.json` **9/9 OK**, `V32_LOCKED_SNAPSHOT` **10/10 OK**, `frozen_candidate_checksums.json` (`v2.8`) **3/3 OK**, `frozen_cr_checksums.json` (`v28-CR`) **6/6 OK**, `frozen_v29_checksums.json` **6/6 OK**, `frozen_v30_checksums.json` **9/9 OK**, `frozen_v31_checksums.json` **6/6 OK**.
- **`FROZEN_V32_MANIFEST.json`:** `4/7` match; the 3 differences (`__init__.py`, `retrieval_fixes.py`, `v32_orchestrator.py`) are verified pre-existing `v3.2` context-packing drift (`2026-12-29 17:08–17:13 IST`, `RC-V33-00`), completely untouched by product work.

## 5. Remaining External-Only Steps
> All internal repository items (including React Studio `Symbols`/`Settings` views, Tailwind/PostCSS configs, and `0.2.0` version alignment across all 6 product locations) are now complete. See [FINAL_INTERNAL_COMPLETION_REPORT.md](FINAL_INTERNAL_COMPLETION_REPORT.md) for the final internal test run.

1. **Frontend install & build (requires Node.js >= 18):** `cd studio && npm install && npm run build`
2. **npm launcher runtime test (requires Node.js >= 18):** `node packages/npm-graphlox/bin/graphlox.js --version && node packages/npm-graphlox/bin/graphlox.js doctor --root /path/to/repo`
3. **Visual browser click-through:** `graphlox open --root /path/to/repo --port 8765`
4. **External IDE MCP client tests:** Register `graphlox mcp --root /absolute/path/to/repo` in Claude Desktop, Cursor, Windsurf, or VS Code.
5. **Release governance:** Publish to PyPI / npm only after steps 1–4 pass and explicit maintainer approval is given.

## 6. Related Verification Reports
- [VERIFICATION_BASELINE.md](VERIFICATION_BASELINE.md)
- [MCP_VERIFICATION.md](MCP_VERIFICATION.md)
- [STUDIO_VERIFICATION.md](STUDIO_VERIFICATION.md)
- [E2E_VERIFICATION.md](E2E_VERIFICATION.md)
- [SECURITY_REVIEW.md](SECURITY_REVIEW.md)
- [PACKAGING_VERIFICATION.md](PACKAGING_VERIFICATION.md)
