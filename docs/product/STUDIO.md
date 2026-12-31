# GraphLox Studio

GraphLox Studio is the local-first developer dashboard for inspecting repository graphs, symbols, retrieval history, contexts, metrics, and local configuration.

## Launching Studio
```bash
graphlox init --root .
graphlox index --product --root .
graphlox open --root . --port 8765
```
Open `http://127.0.0.1:8765` in your browser. Studio binds strictly to localhost (`127.0.0.1`, `localhost`, or `::1`).

## Views
1. **Overview** — Repository status, onboarding **Index** action when unindexed, KPI counts, language distribution bar, top modules, and recent retrievals.
2. **Repository Graph** — Interactive Canvas force-directed graph defaulting to **module-level aggregation** for responsiveness on large repos. Supports zoom/pan, search, edge-type filtering, click-to-inspect, incoming/outgoing highlight, and double-click module drill-down.
3. **Symbols** — Searchable, paginated symbol directory with kind filtering and inline source/metadata inspector.
4. **Task History** — Recorded retrieval events from CLI, MCP, and Studio with a **New Retrieval** modal.
5. **Context Inspector** — Safe task description, engine/status/warnings, token budget utilization bar, selected files/symbols with reasons, and exact stored context snapshot with truncation indicator and copy button.
6. **Metrics** — Real indexing and retrieval counts, average latency, token usage SVG bar charts, and honest **`Not measured`** panels for ground-truth quality and task outcomes when no external labels or verification runs exist.
7. **Settings** — Edit retrieval engine, default token budget, privacy mode, retention limits, and log level (`PATCH /api/config`).

## Two Frontend Artifacts
- **Active Zero-Build Runtime:** `src/graphlox/studio_product/studio_ui/index.html` — served directly by `graphlox open` with zero Node/npm build required.
- **React/TypeScript/Vite/Cytoscape.js Source Tree:** `studio/` — ready for `npm install && npm run build` once Node.js is installed on your machine. (Not built in the Node-less environment used during initial creation.)
