# 01 — Linux Final Validation (`PRG-10`, GraphLox 0.3.12)

**Status:** **`BLOCKED` (Authorization Boundary Reached — Git Push Required)**

---

## 1. Workflow Inspection & Upgrade Completed
Upgraded [cross-platform-release-validation.yml](file:///Users/asifrec/Desktop/graphlox/.github/workflows/cross-platform-release-validation.yml) to execute **all 18 required native Linux checks** on `ubuntu-24.04` (pinned Python `3.12.10`, `uv`, pinned Node.js `22.14.0`, zero secrets, zero publishing, JSON artifact upload):
- Clean wheel & sdist isolated installs, CLI (`graphlox` & `python -m graphlox`), all 4 MCP profiles (`full`=10, `compact`=5, `minimal`=1, `adaptive`=1), Node/npm launcher (`npm pack`, `npm install`, `npx --no-install graphlox`), Studio launch + `/api/health` + `/cost-optimization` + `SIGTERM`, SQLite/WAL, `fcntl` file locking, spaces & Unicode paths, cache invalidation, symlink protection, security regression suite, and full `266`-test `pytest` suite.
- Embedded Python validation script parsed cleanly with `ast.parse()`.

## 2. GitHub Actions Readiness & Authorization Boundary
- Remote verified: `origin -> git@github.com:evlox-cc/graphlox.git`
- SSH authentication verified (read-only): `Hi evlox-cc! You've successfully authenticated`
- Local Docker Desktop daemon: **Stopped** (`docker.sock` unreachable).
- Because pushing/dispatching without explicit user permission is forbidden, native Linux execution remains **`BLOCKED`**.

## 3. Exact Commands Ready Upon User Authorization
```bash
git checkout -b ci/cross-platform-validation-0312
git add .github/workflows/cross-platform-release-validation.yml src/ tests/ docs/ packages/ studio/ README.md
git commit -m "ci: run 18-check cross-platform release validation"
git push -u origin ci/cross-platform-validation-0312
```
*(Alternatively, start Docker Desktop locally to run native Linux container validation without pushing.)*
