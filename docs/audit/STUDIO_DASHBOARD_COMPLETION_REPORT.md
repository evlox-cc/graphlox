# GraphLox Studio — Dashboard & `graphlox open` Completion Report

**Date:** 2026-12-31  
**Project:** GraphLox by EVLOX (`https://evlox.cc`)  
**Product Repo:** `/Users/asifrec/Desktop/graphlox` (`0.2.0`)  
**Research Repo:** `/Users/asifrec/Desktop/graphlox-research` (untouched)

---

## 1. What Already Existed vs. What Changed / Was Implemented

- **Already existed:** Unified `GraphLoxProductService`, WAL SQLite telemetry, 10-tool STDIO MCP server, 16-endpoint localhost Local API, basic 7-view zero-build Studio SPA, 6-view React/Vite scaffold (`studio/`), and `packages/npm-graphlox/` launcher.
- **Changed & newly implemented:**
  - `src/graphlox/studio_product/service.py` — Added `nodes_by_kind`, `edges_by_kind`, and `last_index_duration_ms` to `get_repository_summary()`.
  - `src/graphlox/studio_product/local_api.py` — Added `GET /api/doctor`, `GET /api/related-files/{target}`, `GET /api/index/status`, `repository_root` in `/api/health`, `studio_dist/`-first static asset resolution (falling back cleanly to zero-build `studio_ui/`), `find_running_studio_url()` (duplicate-server reuse), `select_available_port()` (busy-port auto-fallback), `open_browser_safe()`, `flush=True` startup prints for piped launchers, and graceful `SIGINT`/`SIGTERM` shutdown.
  - `src/graphlox/studio_product/cli_ext.py` — Added `--auto-index` to `graphlox open`.
  - `src/graphlox/studio_product/studio_ui/index.html` — Upgraded to all **8 dedicated sidebar views** (`Overview`, `Code Graph`, `Symbols`, `Dependencies`, `Task Context`, `Context Metrics`, `Task History`, `Settings` + live `graphlox doctor` diagnostics), topbar quick search & indexing badge, 6 Overview KPI cards + Symbol/Relationship/Language distributions, and subtle `GraphLox by EVLOX` attribution.
  - `studio/` (`package.json`, `src/api.ts`, `src/App.tsx`) — Removed unused `lucide-react`, added `relatedFiles()` & `doctor()` API clients, and added dedicated `DependenciesView` & `TaskContextView` (all 8 sidebar views wired to real API endpoints).
  - `packages/npm-graphlox/bin/graphlox.js` — Added local `.venv`/`venv` detection across macOS/Linux/Windows, non-self `PATH` resolution, distinct missing-Python vs missing-GraphLox remediation guides, and zero hardcoded paths.
  - `tests/unit/product/test_studio_product.py` — Added `test_studio_open_port_selection_reuse_and_new_endpoints`.

---

## 2. Phase 19 Release Verification Checklist (Evidence-Based)

| Item | Status | Evidence |
|---|---|---|
| React/Vite production build (`cd studio && npm install && npm run build`) | **BLOCKED** | Node.js/npm is not installed on this Mac |
| Python slim wheel builds (`uv build --wheel`) | **PASS** | `graphlox-0.2.0-py3-none-any.whl` (`365 KB`, `0` research entries) |
| Studio frontend bundled in wheel | **PASS** | `studio_ui/index.html` bundled & served `200 OK` from `site-packages/` |
| `graphlox open` works (busy-port fallback, `--auto-index`, reuse, `SIGTERM`) | **PASS** | Verified in unit tests + clean-venv wheel E2E (`http://127.0.0.1:50069`, `SIGTERM rc=0`) |
| `npx graphlox open` runtime execution | **BLOCKED** | Node.js/npx is not installed on this Mac |
| Automatic desktop browser opening & visual click-through | **NOT RUN** | Terminal-only environment (`open_browser_safe()` error handling unit-tested; HTTP verified) |
| Local API responds (all 8 GET + POST endpoints) | **PASS** | Verified live against installed wheel (`/`, `/api/health`, `/api/doctor`, `/api/repository/stats`, `/api/graph`, `/api/symbols`, `/api/related-files`, `/api/metrics`, `POST /api/tasks/retrieve`) |
| Dashboard serves real repository data (all 8 views) | **PASS** | Verified via unit + live HTTP tests; zero mock data |
| MCP functionality remains intact | **PASS** | 10-tool STDIO MCP verified in unit suite (`9/9` product tests) |
| Full product unit test suite | **PASS** | **`222/222 passed`** (`exit 0`, `19s`, **`0` failures**, **`0` warnings**) |
| Research repository & frozen manifests untouched | **PASS** | `/Users/asifrec/Desktop/graphlox-research` untouched; `0` research entries in wheel |
| No hardcoded developer paths in npm launcher / no secrets introduced | **PASS** | Verified in `packages/npm-graphlox/bin/graphlox.js` |

---

## 3. Remaining External-Only Blockers
1. **Install Node.js >= 18** on a build machine to run:
   ```bash
   cd studio && npm install && npm run build
   node packages/npm-graphlox/bin/graphlox.js --version
   node packages/npm-graphlox/bin/graphlox.js open --root /path/to/repo --no-browser
   ```
2. **Perform a real desktop browser click-through** of `graphlox open --root /path/to/repo` (and capture screenshots if needed for release docs).
3. **Verify external IDE MCP clients** (Claude Desktop, Cursor, Windsurf, VS Code).

## 4. Related Deliverables
- [CLI_OPEN_VERIFICATION_REPORT.md](CLI_OPEN_VERIFICATION_REPORT.md)
- [NPM_LAUNCHER_VERIFICATION_REPORT.md](NPM_LAUNCHER_VERIFICATION_REPORT.md)
- [STUDIO_USER_GUIDE.md](../product/STUDIO_USER_GUIDE.md)
- [MCP_INTEGRATION_GUIDE.md](../product/MCP_INTEGRATION_GUIDE.md)
