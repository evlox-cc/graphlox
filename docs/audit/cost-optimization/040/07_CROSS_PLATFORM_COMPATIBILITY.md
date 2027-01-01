# 07 — Cross-Platform Compatibility Audit (0.3.10 Phase G)

**Source Data:** [cross_platform_results.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/040/cross_platform_results.json)

---

| Platform | Runtime Status | Evidence / Reason |
|---|---|---|
| **macOS** (`Darwin 24.6.0 (x86_64)`) | **`PASS`** | Native runtime verified: spaces + Unicode repo paths (`My Project café_日本語/sub dir/módulo_α.py`), escaping symlink blocked, SQLite WAL, `fcntl` locking, `GRAPHLOX_MCP_TOOL_PROFILE` propagation, `SIGTERM`/EOF handling. |
| **Linux** | **`BLOCKED`** | No Linux host available and local Docker Desktop daemon is stopped (docker.sock unreachable). |
| **Windows** | **`BLOCKED`** | No native Windows host or Windows CI runner available; storage.py msvcrt lock fallback audited statically only. |

> **Honesty Rule Applied:** Linux and Windows are NOT labeled `PASS` because native runtime execution could not be performed on this host.
