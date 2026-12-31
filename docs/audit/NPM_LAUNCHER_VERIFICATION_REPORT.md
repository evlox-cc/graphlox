# npm Launcher Verification Report (`NPM_LAUNCHER_VERIFICATION_REPORT.md`)

**Date:** 2026-12-31  
**Package:** `packages/npm-graphlox/` (`version: 0.2.0`, `"private": true`, unpublished)

## Static Verification & Improvements Applied
- **Metadata (`packages/npm-graphlox/package.json`):** `name: "graphlox"`, `version: "0.2.0"`, `bin: { "graphlox": "./bin/graphlox.js" }`, `engines: { "node": ">=18" }`, zero external dependencies.
- **Launcher (`packages/npm-graphlox/bin/graphlox.js`):**
  1. Checks local `.venv`/`venv` (`bin/graphlox` on macOS/Linux, `Scripts/graphlox.exe` on Windows) in `process.cwd()`.
  2. Checks non-self `graphlox` on `PATH` using `fs.realpathSync` self-exclusion (prevents infinite recursion if installed globally!).
  3. Checks `python3`/`python`/`py` (`-m graphlox.cli`) with `import graphlox` probe.
  4. Falls back to `uv run graphlox` only when `pyproject.toml` exists in `process.cwd()`.
  5. Prints distinct, actionable messages when Python is missing vs when GraphLox is not installed (never silently installs unverified packages).
  6. Forwards all CLI arguments (`open`, `init`, `index`, `status`, `doctor`, `mcp`, `--version`), preserves `stdio: "inherit"`, forwards `SIGINT`/`SIGTERM`/`SIGHUP`, and propagates exit codes.
  7. Zero hardcoded developer paths.

## Runtime Verification Status: **BLOCKED**
- **Blocker:** `node`, `npm`, and `npx` are **not installed** on this Mac (`/opt/homebrew/bin/node`, `/usr/local/bin/node`, `~/.nvm`, `~/.fnm`, `~/.volta` verified absent).
- **Commands to run on a Node >= 18 host:**
  ```bash
  node packages/npm-graphlox/bin/graphlox.js --version
  node packages/npm-graphlox/bin/graphlox.js doctor --root /path/to/repo
  node packages/npm-graphlox/bin/graphlox.js open --root /path/to/repo --no-browser
  ```
