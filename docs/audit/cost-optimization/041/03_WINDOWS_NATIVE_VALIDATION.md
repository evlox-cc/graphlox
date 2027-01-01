# 03 — Native Windows Validation Report (0.3.11)

**Test Name:** Native Windows Clean Install, CLI, MCP, SQLite/WAL, `msvcrt` Locking, Paths/Unicode, Security, Studio, npm & Full Regression Suite  
**Actual Environment:** Unavailable locally (host is `Darwin 24.6.0 (x86_64)`; no native Windows machine or executed Windows CI runner available).  
**Execution Method:** Audited `storage.py` (`msvcrt.locking` fallback) and `packages/npm-graphlox/bin/graphlox.js` (`win32` `.exe`/`.cmd` resolution), and created pinned GitHub Actions workflow [cross-platform-release-validation.yml](file:///Users/asifrec/Desktop/graphlox/.github/workflows/cross-platform-release-validation.yml) targeting `windows-2022` (Python `3.12.10`, Node.js `22.14.0`).  
**Result:** **`BLOCKED`** *(Mocked/static checks and unexecuted workflows are NOT counted as native Windows PASS.)*  
**Evidence:** `.github/workflows/cross-platform-release-validation.yml`, `src/graphlox/product/storage.py`, `external_validation_results.json`  
**Limitations:** Native Windows runtime execution awaits pushing the workflow to GitHub Actions (`windows-2022` matrix jobs) or running on a native Windows 11/Server host.

---

## How to Execute Windows Validation
Push the branch when authorized and trigger `Cross-Platform Release Validation` (`workflow_dispatch`) to run `python-cross-platform (windows-2022)` and `npm-and-studio-validation (windows-2022)`.
