# Node.js & GraphLox Studio Verification (`STUDIO_VERIFICATION.md`)

**Date:** 2026-12-31

## 1. Environment Blocker (Honest Status)
- **Node.js / npm / npx / Homebrew:** **NOT installed** on this Mac (`/opt/homebrew/bin/node`, `/usr/local/bin/node`, `~/.nvm`, `~/.fnm`, `~/.volta` checked).
- Because Node.js is absent, `cd studio && npm install && npm run build` could **NOT** be executed on this machine. The React/TypeScript/Vite/Cytoscape.js source tree (`studio/`) is **BLOCKED** for build verification until Node.js >= 18 is installed.

## 2. Live Zero-Build Studio SPA (`src/graphlox/studio_product/studio_ui/index.html`)
- **HTTP Serving:** Verified `200 OK` from both the stdlib `ThreadingHTTPServer` and the optional `FastAPI` adapter (`/` serves the bundled 59KB `index.html` from inside the built wheel's `site-packages/`).
- **UI Fixes Applied During Verification:**
  1. Clear `state.graph.selectedNode = null` on graph `level` changes and `Apply` search filter so stale node highlights never linger across views.
  2. Add client-side integer validation in Settings (`budget: 100..32768`, `retention_days >= 1`, `max_events >= 10`) before submitting `PATCH /api/config`.
- **Visual Browser Click-Through:** Not executed (terminal-only verification environment); API integration of all 7 views verified via live HTTP checks.

## 3. React/TypeScript Source Tree (`studio/`)
- Inspected `studio/package.json`, `studio/tsconfig.json`, `studio/vite.config.ts`, `studio/index.html`, `studio/src/{main.tsx,api.ts,App.tsx,styles.css}`.
- **Known limitation:** `symbols` and `settings` tabs in `studio/src/App.tsx` currently render concise pointers to `studio_ui/index.html`; `overview`, `graph` (Cytoscape.js), `tasks`, and `metrics` are wired to real API endpoints (`graphloxApi`).
- **Build command required on a Node >= 18 host:**
  ```bash
  cd studio
  npm install
  npm run build
  ```
