# 04 — Cross-Platform Results Summary (GraphLox 0.3.12)

| Platform | Python 18-Check Suite | Node 22 npm Launcher | React Studio Vite Build | Status |
|---|---|---|---|---|
| **macOS (`Darwin 24.6.0 (x86_64)`)** | **PASS** (wheel, sdist, CLI, 4 MCP profiles, Studio, Chrome 159, 266 pytest, 20 security, Unicode/spaces) | **PASS** (`12/12` under Node `v22.14.0` / `npm 10.9.2`) | **PASS** (`tsc && vite build`) | **PASS** |
| **Linux (`ubuntu-24.04`)** | Workflow ready (`cross-platform-release-validation.yml`) | Workflow ready | Workflow ready | **BLOCKED (Awaiting Push / Docker)** |
| **Windows (`windows-2022`)** | Workflow ready + `msvcrt` binary-lock fix applied | Workflow ready | Workflow ready | **BLOCKED (Awaiting Push)** |
