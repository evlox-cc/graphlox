# GraphLox Installation & Quick-Start Guide

**Version:** `0.2.0` | **Python Requirement:** `>= 3.12`

---

## 1. Installation Methods

### Using `pip` (Recommended)
```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install graphlox
```

### Using `uv`
```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python graphlox
```

### Installing from Local Wheel or Source Distribution
```bash
pip install ./dist/graphlox-0.2.0-py3-none-any.whl
# or from sdist:
pip install ./dist/graphlox-0.2.0.tar.gz
```

### Optional Extras
GraphLox works out of the box with zero optional extras (built-in STDIO MCP server + built-in localhost HTTP API + zero-build Studio UI). If you want the optional FastAPI adapter or official MCP Python SDK adapter:
```bash
pip install "graphlox[product]"
```

### Node.js / `npx` Launcher Status
`packages/npm-graphlox` is a lightweight Node.js (`>= 18`) wrapper that locates Python `>= 3.12` (or `GRAPHLOX_PYTHON`) and delegates to the installed Python `graphlox` CLI. It is currently configured as a private preparation package (`"private": true`) and is not published to npm.

---

## 2. Supported Platforms

| Platform | Verification Status | Notes |
|---|---|---|
| **macOS** | **Verified (Native Runtime)** | Tested on macOS with Python 3.12 via clean `pip` and `uv` installs, wheel and sdist, spaces & Unicode paths, SQLite WAL, STDIO MCP, and Studio HTTP server. |
| **Linux** | **Code-Compatible (Native Runtime Pending)** | Standard POSIX `fcntl` locking and paths supported; verify on target Linux CI container before certifying Linux builds. |
| **Windows** | **Code-Compatible (Native Runtime Pending)** | `storage.py` includes an `msvcrt` fallback for POSIX `fcntl` and `npm-graphlox` handles `.exe` paths; native Windows runtime testing has not yet been executed. |

---

## 3. Quick Start (Tested Commands)

```bash
# Verify CLI and module entrypoints
graphlox --version
python -m graphlox --version
graphlox --help

# Initialize workspace and build the polyglot dependency graph
graphlox init --root /path/to/repo
graphlox index --product --root /path/to/repo

# Check indexing stats and environment diagnostics
graphlox status --root /path/to/repo
graphlox doctor --root /path/to/repo

# Open GraphLox Studio in your browser (http://127.0.0.1:8765)
graphlox open --root /path/to/repo

# Headless Studio launch on a custom port
graphlox open --root /path/to/repo --no-browser --port 8765

# Start STDIO MCP server with adaptive profile (1 tool on tiny/small repos, 5 on medium/large)
graphlox mcp --root /path/to/repo --tool-profile adaptive
```

---

## 4. Upgrading & Uninstalling

### Upgrading
```bash
pip install --upgrade graphlox
# Re-index incrementally (local telemetry DB auto-migrates via schema_migrations)
graphlox index --product --root /path/to/repo
```
If upgrading from a legacy JSON graph store (`.graphlox/repo_graph.json`), `RepoGraphStore` migrates cleanly to `.graphlox/repo_graph.sqlite` on the next index run.

### Uninstalling
```bash
pip uninstall graphlox
# Optional: remove per-repository local state
rm -rf /path/to/repo/.graphlox
```
