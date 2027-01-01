# GraphLox Studio User Guide

GraphLox Studio is a local-first web dashboard served directly by `graphlox open --root /path/to/repo` at `http://127.0.0.1:8765`. It requires **zero external cloud services, zero authentication, and zero Node.js runtime** (powered by the zero-build SPA packaged inside `studio_ui/index.html`; a React/Vite source tree is also maintained in `studio/`).

---

## 1. Launching Studio

```bash
# Default launch (opens browser automatically)
graphlox open --root /path/to/repo

# Headless launch with automatic initial indexing if unindexed
graphlox open --root /path/to/repo --no-browser --auto-index --port 8765
```

- Binds strictly to localhost (`127.0.0.1`, `localhost`, or `::1`).
- Reuses an existing Studio instance if already running for the same repository, or picks the next free localhost port if occupied.
- Supports direct URL navigation and browser refresh across all views (`/`, `/overview`, `/graph`, `/symbols`, `/dependencies`, `/context`, `/metrics`, `/cost`, `/cost-optimization`, `/tasks`, `/settings`).

---

## 2. All 9 Studio Views

1. **Overview (`/`)** — Repository status, file/symbol/edge counts, language distribution, top modules, and indexing triggers.
2. **Code Graph (`/graph`)** — Interactive module-, file-, and symbol-level dependency explorer with search and bounded pagination.
3. **Symbols (`/symbols`)** — Paginated searchable symbol directory with file/line provenance, redacted source preview, and incoming/outgoing edge counts.
4. **Dependencies (`/dependencies`)** — Direct dependencies, reverse callers/importers, and transitive impact exploration.
5. **Task Context (`/context`)** — Interactive retrieval workbench inspecting selected files, symbols, token utilization, and exact copyable context.
6. **Context Metrics (`/metrics`)** — Local retrieval counts, token usage charts, latency trends, and honest `"Not measured"` ground-truth cards.
7. **AI Cost Optimization (`/cost` or `/cost-optimization`)** — Displays:
   - Repository scale (`tiny`/`small`/`medium`/`large`), file/byte/symbol/edge counts, and adaptive MCP schema overhead (`minimal` / `compact` / `full` / `adaptive`).
   - Strict separation between **Local Cache Reuse** (`GraphLox telemetry`) and **Provider Prompt Cache** (`Actual provider usage` or `Unavailable`).
   - Strict separation between **Estimated Context Tokens (Non-Financial)** and **Verified API Spend / Verified Financial Savings** (`Unavailable` whenever live provider usage records are absent).
8. **Task History (`/tasks`)** — Chronological local SQLite audit trail of CLI, MCP, and Studio retrievals.
9. **Settings (`/settings`)** — Live editor for `.graphlox/config.json` plus real-time `graphlox doctor` health checks.
