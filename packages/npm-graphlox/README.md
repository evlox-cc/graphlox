# `graphlox` npm launcher (preparation only — not published)

Lightweight Node.js wrapper that locates an installed local GraphLox Python CLI (`graphlox`, `uv run graphlox`, or `python3 -m graphlox.cli`), forwards all arguments, preserves `stdin`/`stdout`/`stderr` (safe for STDIO MCP), forwards signals, and propagates exit codes.

## Prerequisites
- Python >= 3.12
- GraphLox installed locally (`pip install -e .` or `uv tool install graphlox`)

## Usage (once published or linked locally)
```bash
node ./bin/graphlox.js doctor
node ./bin/graphlox.js init --root .
node ./bin/graphlox.js index --product --root .
node ./bin/graphlox.js mcp --root .
node ./bin/graphlox.js open --root .
```

> **Note:** This package is marked `"private": true` and has NOT been published to npm. Node.js was not installed in the build environment used to prepare these files, so runtime execution of `bin/graphlox.js` has not yet been tested on Node.
