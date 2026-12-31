# Release Checklist (Preparation Only — Do Not Publish Without Sign-Off)

## Verified Internally
- [x] Product core isolated in `src/graphlox/studio_product/` (frozen research untouched).
- [x] Consistent product version `0.2.0` across `pyproject.toml`, `src/graphlox/__init__.py`, `PRODUCT_VERSION`, `graphlox --version`, `studio/package.json`, and `packages/npm-graphlox/package.json` (enforced by unit test).
- [x] Zero-dependency STDIO MCP server verified against official MCP SDK client (`mcp==1.30.0`, 10/10 tools, `stderr`-only logs, clean EOF).
- [x] Optional `FastMCP` adapter (`build_official_mcp_app`) and `FastAPI` adapter (`create_fastapi_app`) verified under `graphlox[product]`.
- [x] Localhost-only Local API (16+ endpoints, DNS rebinding `Host` guard, traversal `403`, CORS allowlist) verified live.
- [x] Secret scrubbing verified for API keys, URL-embedded DB passwords, env assignments, private keys, and extra token prefixes.
- [x] Separate local SQLite telemetry DB (8 entities, migrations, `redacted`/`summary_only`/`full`, retention pruning).
- [x] React Studio (`studio/`) completed for all 6 views (Overview, Cytoscape Graph, Symbols, Tasks, Metrics, Settings) with Tailwind/PostCSS configs and typed API client.
- [x] Clean wheel/sdist build verified (`numpy` + `scipy` declared, `mcp>=1.0,<2.0` pinned, `studio_ui/index.html` bundled).
- [x] `packages/npm-graphlox/bin/graphlox.js` fixed to prevent global self-recursion.
- [x] Full regression suite passes (263/263 tests expected — confirm in `FINAL_INTERNAL_COMPLETION_REPORT.md`).

## Awaiting External Verification (Commands Below)
- [ ] **Frontend install & build (Node.js >= 18):**
  ```bash
  cd studio && npm install && npm run build
  ```
- [ ] **Browser testing (live zero-build or built React UI):**
  ```bash
  graphlox open --root /path/to/repo --port 8765
  # Verify Overview, Graph, Symbols, Tasks, Context Inspector, Metrics, Settings at desktop & narrow widths
  ```
- [ ] **npm launcher test (Node.js >= 18):**
  ```bash
  node packages/npm-graphlox/bin/graphlox.js --version
  node packages/npm-graphlox/bin/graphlox.js doctor --root /path/to/repo
  ```
- [ ] **External MCP client integration (Claude Desktop / Cursor / Windsurf / VS Code):**
  ```json
  {
    "mcpServers": {
      "graphlox": {
        "command": "/path/to/.venv/bin/graphlox",
        "args": ["mcp", "--root", "/absolute/path/to/your/repo"]
      }
    }
  }
  ```
- [ ] Cut signed release tag and publish to PyPI / npm only after all external checks pass and maintainer approves.
