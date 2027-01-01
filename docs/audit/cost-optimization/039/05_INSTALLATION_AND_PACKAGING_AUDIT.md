# 05 — Installation, Packaging & Distribution Audit (GraphLox 0.3.9)

**Source Data:** [packaging_audit.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/039/packaging_audit.json)  
**Policy:** Local inspection and temporary offline wheel build ONLY — zero publishing, zero Git push.

---

## 1. Python Package & Offline Wheel Verification

| Packaging Check | Result | Detail |
|---|---|---|
| `pyproject.toml` version | `0.2.0` | Unchanged per freeze rule |
| Offline wheel build (`uv build --wheel`) | **PASS** | `graphlox-0.2.0-py3-none-any.whl` (`402.4 KiB`, `116` files) |
| Includes zero-build Studio UI (`studio_ui/index.html`) | **PASS** | Works out-of-the-box with zero Node.js dependency |
| Includes 0.3.8/0.3.9 `adaptive_strategy.py` | **PASS** | Bundled inside `graphlox.studio_product` |
| Excludes research modules (`live_eval`, `pilot`, `benchmarks`, `adco_v13`, `v28–v33`) | **PASS** | Clean standalone product wheel |
| Excludes `.env` / secrets | **PASS** | Zero credential files packaged |
| CLI entrypoints (`graphlox --version` & `python -m graphlox.cli --version`) | **PASS** | Both return `graphlox 0.2.0` |
| SQLite telemetry & config migration path | **PASS** | Versioned `schema_migrations` table in `telemetry.py`; `RepoGraphStore` migrates legacy `repo_graph.json` → `repo_graph.sqlite` |

## 2. npm Launcher, Studio Frontend & Platform Compatibility Findings

- **npm Launcher (`packages/npm-graphlox/`):**
  - `package.json` is `"private": True` (not published).
  - `bin/graphlox.js` cleanly resolves `.venv`/`venv` → `PATH` `graphlox` → `python -m graphlox.cli` → `uv run graphlox`, uses `shell: false`, guards against self-recursion (`selfPaths`), and forwards `SIGINT`/`SIGTERM`/`SIGHUP`.
  - **Limitation on This Host:** `node` / `npm` are not installed locally (`node_available_locally: False`), so `npx graphlox` runtime execution and React Vite `studio_dist/` compilation (`studio_dist_built: False`) remain unverified on this host. Zero-build `studio_ui/index.html` (`studio_ui_zero_build_present: True`) is verified and active.
- **Cross-Platform Fix Applied in 0.3.9:** Fixed unconditional POSIX `import fcntl` in [storage.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/product/storage.py) by adding a safe Windows `msvcrt.locking` fallback (POSIX keeps `fcntl.flock`). Note: Windows runtime execution itself has not yet been tested on a native Windows host.
- **Documentation Drift Found:**
  1. Top-level [README.md](file:///Users/asifrec/Desktop/graphlox/README.md) still states *"A standalone long-lived stdio/HTTP MCP server daemon CLI is not yet packaged"* — outdated relative to shipped `graphlox mcp` and `graphlox open`.
  2. [MCP_SETUP.md](file:///Users/asifrec/Desktop/graphlox/docs/product/MCP_SETUP.md) lists `protocolVersion: 2024-11-05` (server supports `2025-06-18`, `2025-03-26`, `2024-11-05`) and does not yet document `--tool-profile`.
