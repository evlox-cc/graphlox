# MCP Real Client Compatibility Verification (`MCP_VERIFICATION.md`)

**Date:** 2026-12-31  
**Client Tested:** Official MCP Python SDK `mcp==1.30.0` (`ClientSession` + `stdio_client`) in isolated temp venv `/tmp/graphlox_mcp_test_venv`  
**Servers Tested:**
1. Built-in zero-dependency STDIO JSON-RPC 2.0 server (`graphlox mcp --root <repo>`)
2. Optional official `FastMCP` adapter (`build_official_mcp_app()`)

---

## 1. Defects Found & Fixed

| # | Defect | Severity | Fix Applied |
|---|---|---|---|
| 1 | `initialize` echoed arbitrary unsupported `protocolVersion` (e.g., `"1999-01-01"`) | High | Added `SUPPORTED_MCP_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")`; replies with requested version only if supported, else `"2025-03-26"`. |
| 2 | `get_task_context` on an unindexed repo returned `isError: false` despite `status: "failed"` | Medium | Operational failure `status == "failed"` now returns `isError: true` while preserving structured error payload. |
| 3 | `additionalProperties: false` declared in tool schemas was not enforced | Medium | Added strict unknown-argument check in `_dispatch_tool`. |
| 4 | `_validate_int` accepted `float` values (e.g., `limit: 2.9`) via `int()` truncation | Low | Rejected non-`int` types (including `bool` and `float`). |
| 5 | `with ThreadPoolExecutor(max_workers=1)` blocks indefinitely on timeout during `__exit__` | High | Replaced context manager with explicit `ex.shutdown(wait=False, cancel_futures=True)` on timeout. |
| 6 | DB URL passwords (`postgres://user:pass@host`) leaked in `get_task_context` | High | Created `security_util.py` scrubbing URL-embedded credentials, secret assignments, and extra token prefixes across `service`, `telemetry`, `mcp_server`, and `local_api`. |

## 2. Official MCP Client Execution Matrix (All 10 Tools)

| Tool | Discovery | Valid Call | Empty / Error / Boundary | Status |
|---|---|---|---|---|
| `index_repository` | OK | OK (`force_full=True`) | Schema rejects extra keys | **PASS** |
| `get_repository_summary` | OK | OK (pre-index `indexed=False` & post-index) | — | **PASS** |
| `search_code_graph` | OK | OK (`AuthManager` / `TokenValidator`) | Empty query -> 0 hits; missing `query` / extra key / float `limit` -> `isError=True` | **PASS** |
| `get_symbol_details` | OK | OK | `include_source="yes"` -> `isError=True`; secrets scrubbed | **PASS** |
| `get_dependencies` | OK | OK | `../etc/passwd` -> `isError=True` | **PASS** |
| `get_task_context` | OK | OK (`status=success`, DB password scrubbed) | Unindexed repo -> `isError=True`; telemetry event recorded | **PASS** |
| `get_related_files` | OK | OK | Path traversal rejected | **PASS** |
| `get_graph_data` | OK | OK (`level=module`) | Bounded pagination | **PASS** |
| `get_context_metrics` | OK | OK (`ground_truth_quality.measured=False`) | Real retrieval counts only | **PASS** |
| `get_task_history` | OK | OK | Paginated | **PASS** |

## 3. Protocol Checks
- `initialize` handshake (official SDK `ClientSession`): **PASS** (`protocolVersion=2025-03-26`).
- `notifications/initialized` & `notifications/cancelled`: emit **zero** bytes on `stdout` (**PASS**).
- Malformed JSON line -> JSON-RPC `-32700`; scalar JSON -> `-32600` (**PASS**).
- Path with spaces (`/tmp/.../real mcp repo`): **PASS**.
- `stdout` purity: strictly JSON-RPC frames; diagnostic logs written strictly to `stderr` (`434` bytes in probe) (**PASS**).
- Clean EOF shutdown: exit code `0` (**PASS**).
- Optional `FastMCP` adapter (`build_official_mcp_app`): **PASS** (10 tools registered under `mcp==1.30.0`).
- **Important packaging note:** `mcp==2.4.1` pulls in `cryptography==51.0.1` which fails compiling via Rust/Cargo on Intel macOS. Pinning `"mcp>=1.0,<2.0"` in `pyproject.toml` resolved cleanly with prebuilt wheels (`mcp==1.30.0`).
