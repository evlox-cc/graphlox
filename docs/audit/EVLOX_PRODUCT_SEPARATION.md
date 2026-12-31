# EVLOX Product Separation Plan (`EVLOX_PRODUCT_SEPARATION.md`)

**Date:** 2026-12-31

## 1. Brand & Portfolio Hierarchy
```text
EVLOX (https://evlox.cc)
├── GraphLox (https://graphlox.evlox.cc — proposed)
│   ├── Docs (https://docs.graphlox.evlox.cc — proposed)
│   ├── Public OSS Repo (e.g. github.com/<evlox-org>/graphlox)
│   ├── PyPI package: graphlox
│   └── npm launcher: graphlox (or @evlox/graphlox)
└── Future EVLOX products
```
GraphLox should lead with its own product identity, logo, documentation, versioning (`0.2.0`), changelog, and security reporting, while carrying a clean, understated **"by EVLOX"** attribution linking to `https://evlox.cc`.

## 2. Separation Requirements Before Public Launch
- **GitHub Org:** Move repository out of personal `midlajmidu/graphlox` into an EVLOX organization (keep research archive in a separate repo or branch/tag if desired).
- **Package Metadata:** Add `[project.urls]` (`Homepage`, `Repository`, `Documentation`, `Issues`, `Changelog`) in `pyproject.toml` and `repository`/`homepage`/`bugs` in `packages/npm-graphlox/package.json`.
- **Issue & PR Templates:** Replace placeholder `.github/ISSUE_TEMPLATE/README.md` with concise bug report, feature request, and pull request templates.
- **Security Reporting:** Add root `SECURITY.md` with a real EVLOX security contact email (do NOT use personal Gmail addresses).

## 3. Proposed Product Website IA (`graphlox.evlox.cc` — Future, Not Built Here)
1. Hero: Positioning statement + `pip install graphlox` / `graphlox open` quickstart + GitHub link.
2. Why GraphLox: Token efficiency, dependency awareness, provenance, zero-API local architecture.
3. How It Works: Static Indexing → Dependency Graph → Budgeted Context → MCP / Studio.
4. Interactive Graph Studio showcase (real screenshots).
5. MCP Integration guide (Claude Desktop, Cursor, Windsurf, VS Code).
6. CLI Reference & Task History / Context Inspector.
7. Privacy & Local-First Security (no outbound code transmission).
8. Open-Source License (Apache-2.0), Documentation link, and EVLOX footer (`evlox.cc`).
