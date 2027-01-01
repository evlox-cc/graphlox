# 04 — Actual IDE GUI Integration Validation (0.3.11)

**Actual Environment:** `Darwin 24.6.0 (x86_64)`  
**Host Application Inspection (`/Applications` & `PATH`):** Only `Antigravity.app` and `Antigravity IDE.app` are installed. None of the 4 target external IDE applications (`Claude Code`, `Cursor`, `VS Code`, `Windsurf`) are installed on this iMac. Per strict rules, no external applications were installed and no user IDE settings were modified.

---

## Per-IDE Status Matrix

| Target IDE | Installed on Host | STDIO Command & Protocol Contract (Installed Wheel) | Actual GUI Click-Through | Evidence | Limitations |
|---|---|---|---|---|---|
| **Claude Code** | No | **PASS** (10-step STDIO subprocess verified) | **BLOCKED** | `040/ide_integration_results.json` | Requires Claude Code CLI/app installed on workstation |
| **Cursor** | No | **PASS** (10-step STDIO subprocess verified) | **BLOCKED** | `040/ide_integration_results.json` | Requires Cursor IDE installed on workstation |
| **VS Code** | No | **PASS** (10-step STDIO subprocess verified) | **BLOCKED** | `040/ide_integration_results.json` | Requires VS Code + MCP support installed on workstation |
| **Windsurf** | No | **PASS** (10-step STDIO subprocess verified) | **BLOCKED** | `040/ide_integration_results.json` | Requires Windsurf IDE installed on workstation |

- Copy-paste-ready MCP JSON configurations for all 4 IDEs remain published in [MCP_INTEGRATION_GUIDE.md](file:///Users/asifrec/Desktop/graphlox/docs/product/MCP_INTEGRATION_GUIDE.md).
