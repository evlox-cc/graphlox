# CLI & Packaging Verification (`PACKAGING_VERIFICATION.md`)

**Date:** 2026-12-31

## 1. CLI Command Matrix
| Command | `--help` | Exit Codes / Edge Cases | Status |
|---|---|---|---|
| `graphlox init` | OK | Creates `.graphlox/config.json` + `.gitignore` without overwriting unless `--force` | **PASS** |
| `graphlox index --product` | OK | Full & incremental modes verified; records `IndexRun` | **PASS** |
| `graphlox status` | OK | Bad `--root /nonexistent_dir_xyz` -> exit `1` | **PASS** |
| `graphlox mcp` | OK | Pure STDIO JSON-RPC, spaces in repo path, EOF exit `0` | **PASS** |
| `graphlox open` | OK | `--host 0.0.0.0` refused with exit `1` | **PASS** |
| `graphlox inspect --product` | OK | Backward-compatible ADCO default preserved | **PASS** |
| `graphlox doctor` | OK | Reports `healthy: true`, Python/deps/config/DB/MCP/API status | **PASS** |
| Invalid top-level flag | — | `--bogus-flag` -> exit `2` | **PASS** |

## 2. Python Packaging (`pyproject.toml` & Wheel Build)
- **CRITICAL BUG FOUND & FIXED:** Installing the initial wheel into a clean virtualenv crashed immediately on `import graphlox` with `ModuleNotFoundError: No module named 'numpy'` because `src/graphlox/adco_v121/accel.py` unconditionally imports `numpy` and `scipy.sparse.csr_matrix`!
  - **Fix:** Added `"numpy>=2.0,<3.0"` and `"scipy>=1.16,<2.0"` to `[project].dependencies`.
- **CRITICAL BUG FOUND & FIXED:** `mcp>=1.0` resolved to `mcp==2.4.1`, which pulled `cryptography==51.0.1` and failed Cargo/Rust compilation on Intel macOS!
  - **Fix:** Pinned `"mcp>=1.0,<2.0"` in `[project.optional-dependencies].product`, which installs cleanly with prebuilt wheels (`mcp==1.30.0`, `fastapi==0.170.8`, `uvicorn==0.58.0`, `pydantic==2.14.4`).
- **CRITICAL BUG FOUND & FIXED:** `create_fastapi_app()` returned `HTTP 422` on all `/api/*` requests due to `from __future__ import annotations` postponed annotations inside a nested factory function!
  - **Fix:** Explicitly resolved `api_proxy.__annotations__` before `app.api_route(...)` registration. Verified **5/5** routes (`200`/`200`/`200`/`403`/`200`).
- **Build & Clean-Venv Install Evidence:**
  - `uv build --out-dir /tmp/graphlox_dist_test` → produced `graphlox-0.1.0.tar.gz` (`575K`) and `graphlox-0.1.0-py3-none-any.whl` (`671K`).
  - Verified `graphlox/studio_product/studio_ui/index.html` (`59,255` bytes) is bundled inside the wheel and served from `site-packages/`.
  - **Not published to PyPI** (local verification only).

## 3. npm Launcher (`packages/npm-graphlox/`)
- **BUG FOUND & FIXED (Static Review):** Original `bin/graphlox.js` checked `graphlox --help` on `PATH` without excluding itself — which would cause infinite recursion if installed globally as `graphlox`!
  - **Fix:** Added `fs.realpathSync` self-path detection skipping `__filename` and `process.argv[1]`, searching non-self `graphlox`, then `python3`/`python`/`py -m graphlox.cli`, then `uv run graphlox`.
- **Runtime Verification:** **BLOCKED** — Node.js is not installed on this Mac. Not published to npm (`"private": true`).
