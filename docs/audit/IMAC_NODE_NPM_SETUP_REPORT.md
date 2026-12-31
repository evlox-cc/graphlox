# iMac Node.js, npm & npx Setup Report (`IMAC_NODE_NPM_SETUP_REPORT.md`)

**Date:** 2026-12-31  
**Project:** `/Users/asifrec/Desktop/graphlox`  
**Status:** **AWAITING MANUAL NODE.JS INSTALLATION (Steps 1–2 Complete; Steps 3–6 Pending)**

---

## Step 1 — iMac Environment Inspection (Verified)
- **macOS:** `macOS 15.8.4` (`Build 24H326`)
- **CPU:** `Intel(R) Core(TM) i9-9900K CPU @ 3.60GHz`
- **Architecture:** **`x86_64` (Intel — NOT Apple Silicon)**
- **Homebrew:** Not installed (`/opt/homebrew/bin/brew` and `/usr/local/bin/brew` absent)
- **Node.js / npm / npx:** Not installed (`node`, `npm`, `npx`, `nvm`, `fnm`, `volta` all absent)
- **Project Node constraints:**
  - `packages/npm-graphlox/package.json`: `"engines": { "node": ">=18" }`
  - No `.nvmrc` or `.node-version` present in `/Users/asifrec/Desktop/graphlox`
  - Note: `studio/package-lock.json` does not exist yet (will be generated on first `npm install`)

## Step 2 — Recommended Installation (Manual Action Required)
- **Recommended version:** **Node.js 22 LTS**
- **Required architecture:** **x64 (Intel)** — do **NOT** download ARM64 (Apple Silicon).
- **Recommended method:** Official Node.js macOS Installer (`.pkg`) from https://nodejs.org/en/download
  - Installs `node`, `npm`, and `npx` cleanly into `/usr/local/bin` without modifying Python, `.venv`, or `uv`.
  - Nothing was installed automatically.

## Steps 3–6 — Pending After Installation
- **Step 3:** Verify `node -v`, `npm -v`, `npx -v` in a new Terminal session.
- **Step 4:** Build GraphLox Studio (`cd /Users/asifrec/Desktop/graphlox/studio && npm install && npm run build`).
- **Step 5:** Verify `packages/npm-graphlox/` launcher in a clean temporary environment (without publishing).
- **Step 6:** End-to-end verification of `graphlox open` and the local npm launcher equivalent of `npx graphlox open`.
