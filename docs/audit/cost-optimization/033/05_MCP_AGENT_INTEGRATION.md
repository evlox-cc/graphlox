# 05 — MCP & Coding Agent Integration (0.3.3)

**Date:** 2026-12-31  
**Modified File:** [mcp_server.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/mcp_server.py)

---

## 1. MCP Surface & Security Verification

- **Tool Profiles Preserved (100% Backward Compatible):**
  - `tool_profile="full"` (default): `10` tools (`3,313` chars / `714` real tiktoken tokens).
  - `tool_profile="compact"` (recommended for coding agents): `5` core tools (`1,889` chars / **`416` real tiktoken tokens** — `−63.80%` chars vs 0.3 full).
  - Primary tool (`get_task_context`) alone: `489` chars / **`117` tiktoken tokens**.
- **Security hardening in 0.3.3:** `_validate_rel_path()` now delegates to `validate_repo_relative_path()` so relative symlinks escaping `repo_root` are rejected with `isError=True` before touching the filesystem.
- **Mocked MCP client verification:** Verified end-to-end across all 3 arms in `test_live_validation_harness.py` and security tests in `test_v033_security_and_performance.py`.
