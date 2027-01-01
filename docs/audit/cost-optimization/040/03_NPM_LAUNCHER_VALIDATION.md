# 03 — Node.js & npm Launcher Validation (0.3.10 Phase C)

**Source Data:** [npm_validation_results.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/040/npm_validation_results.json)  
**Runtime Validation Status:** **`BLOCKED`**

---

## 1. Honest Environment Finding

- `node`: **Not installed** (`node_available: False`)
- `npm`: **Not installed** (`npm_available: False`)
- `npx`: **Not installed** (`npx_available: False`)
- Per strict safety rules (*"Do not install system-wide packages without permission. Do not claim runtime validation based only on static analysis"*), runtime npm/npx execution is recorded strictly as **`BLOCKED`**.

## 2. Static Code Audit & Hardening Applied in 0.3.10

- **Package Metadata ([package.json](file:///Users/asifrec/Desktop/graphlox/packages/npm-graphlox/package.json)):**
  - `"name": "graphlox"`, `"version": "0.2.0"`, `"private": True` (intentional private preparation package; visibility and naming preserved per scope rules — note the package is named `"graphlox"`, not `"@evlox/graphlox"`).
- **Launcher Hardening Applied ([graphlox.js](file:///Users/asifrec/Desktop/graphlox/packages/npm-graphlox/bin/graphlox.js)):**
  1. Added `pythonVersionInfo()` enforcing Python `>= 3.12` so macOS system `/usr/bin/python3` (`3.9`) is never misclassified as compatible.
  2. Added explicit incompatible-Python diagnostic message when only Python `< 3.12` is present.
  3. Added `GRAPHLOX_PYTHON` explicit executable override.
  4. Updated Python module delegation from `-m graphlox.cli` to `-m graphlox` (matching new `src/graphlox/__main__.py`).
  5. Verified `shell: false` (safe for spaces & Unicode arguments), `selfPaths` infinite-recursion guard, and `SIGINT`/`SIGTERM`/`SIGHUP` signal forwarding.

## 3. Required Next Step on a Node-Equipped Host
Execute `npm pack`, local `npm install`, and `npx graphlox --help/--version/mcp/open` across macOS, Linux, and Windows hosts equipped with Node.js `>= 18`.
