# 02 — Native Linux Validation Report (0.3.11)

**Test Name:** Native Linux Clean Install, CLI, MCP, SQLite/WAL, Locking, Security, Studio, npm & Full Regression Suite  
**Actual Environment:** Unavailable locally (host is `Darwin 24.6.0 (x86_64)`; local Docker Desktop daemon is stopped; Git push forbidden so GitHub Actions was not triggered).  
**Execution Method:** Created pinned GitHub Actions workflow [cross-platform-release-validation.yml](file:///Users/asifrec/Desktop/graphlox/.github/workflows/cross-platform-release-validation.yml) targeting `ubuntu-24.04` with pinned Python `3.12.10` and pinned Node.js `22.14.0` (zero secrets, zero publishing).  
**Result:** **`BLOCKED`** *(A workflow file that has not executed is NOT a passing test.)*  
**Evidence:** `.github/workflows/cross-platform-release-validation.yml`, `external_validation_results.json`  
**Limitations:** Native Linux execution awaits either starting Docker Desktop locally or pushing the branch to GitHub to run the `python-cross-platform (ubuntu-24.04)` and `npm-and-studio-validation (ubuntu-24.04)` jobs.

---

## How to Execute Linux Validation
1. **Via GitHub Actions (recommended):** Push the branch when authorized and trigger `Cross-Platform Release Validation` via `workflow_dispatch` or PR; inspect both `ubuntu-24.04` jobs.
2. **Via local Docker (when Docker Desktop is running):**
   ```bash
   docker run --rm -v "$PWD:/repo:ro" python:3.12-slim bash -lc "cp -r /repo /tmp/w && cd /tmp/w && pip install -e '.[dev]' && pytest -q"
   ```
