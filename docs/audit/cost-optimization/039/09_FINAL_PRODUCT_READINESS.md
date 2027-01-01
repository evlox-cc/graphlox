# 09 — GraphLox 0.3.9 Final Product Readiness Report

**Date:** 2027-01-01  
**Repository:** `/Users/asifrec/Desktop/graphlox` (Public Version `0.2.0` Unchanged)  
**Paid API Calls Executed:** `0` (`LIVE_EXECUTION_LOCKED = True`)  
**Final Status:** **`PARTIALLY READY`**

---

## 1. Executive Verdict

GraphLox **0.3.9** is **ready for local Python developer & STDIO MCP coding-agent usage today** (via `.venv` / `pip` + `graphlox mcp --tool-profile adaptive` + `graphlox open`), backed by:

- **`261 / 261` automated tests PASSED** (`0` failures, `0` skipped, `0` weakened tests).
- **`12 / 12` production failure & recovery chaos tests PASSED** (interrupted indexing, corrupt DB detection + full rebuild, SQLite WAL recovery, deleted files, renamed files, concurrent retrieval, concurrent indexing, cache invalidation, process restart, malformed MCP requests, 10,000-line bounded secret-scrubbed responses, and `chmod 0o000` permission errors).
- **Real subprocess STDIO MCP contract verified** across all 4 tool profiles (`full`, `compact`, `minimal`, `adaptive`) with pure JSON-RPC `stdout`, `stderr`-only logging, multi-turn cache consistency, repository isolation, and graceful EOF exit.
- **`100.0%` recall across all 4 true repository size tiers** (`tiny` `10` files, `small` `75` files, `medium` `pytest` `253` files, `large` `django` `2,989` files) × `8` workload types (`32/32` runs) with **`8.3–9.8 ms` warm P50** and `0` concurrent errors.
- **Clean offline Python wheel build verified** (`graphlox-0.2.0-py3-none-any.whl`, `402.4 KiB`, `116` files, zero research modules, zero `.env`/secrets, zero-build Studio UI included).

## 2. Production Fixes Shipped in 0.3.9

1. **CLI `--tool-profile` Support ([cli_ext.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/cli_ext.py)):** Exposed `--tool-profile full|compact|minimal|adaptive` and `GRAPHLOX_MCP_TOOL_PROFILE` on `graphlox mcp` (defaulting to `full` for backward compatibility).
2. **Rename Cache Invalidation & Telemetry ([service.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/service.py)):** Exposed `renamed_files` in `index_repository()` and wired pure file renames into adaptive cache invalidation.
3. **Cross-Platform Lock Portability ([storage.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/product/storage.py)):** Replaced unconditional POSIX `import fcntl` with a guarded `fcntl` / Windows `msvcrt` fallback.

## 3. Why Status Is `PARTIALLY READY` (Honest Remaining Gaps Before Public Release)

| # | Remaining Gap | Impact | Concrete Next Action |
|---|---|---|---|
| 1 | **Zero Live Paid API Verification** (`LIVE_EXECUTION_LOCKED = True`) | Actual provider API spend, live prompt-cache read hits, and real hosted LLM editing outcomes remain `Unavailable`. | Run a small, budget-capped, explicitly user-approved live 3-arm Claude validation experiment. |
| 2 | **External IDE / Agent GUI Click-Throughs** | Subprocess STDIO contract is verified, but Claude Desktop / Cursor / Windsurf / VS Code host integrations have not been click-tested yet. | Verify MCP config & tool calls inside target desktop clients on developer workstations. |
| 3 | **Node.js / npm Launcher & React `studio_dist/`** | Node.js is absent on this host; `packages/npm-graphlox` (`private: true`) and React Vite bundle were not runtime-executed (zero-build `studio_ui/index.html` works cleanly). | Install Node 22 LTS on build host, verify `npm run build` in `studio/` and `npx graphlox` smoke tests. |
| 4 | **Documentation Refresh** | Top-level `README.md` still contains an outdated "no stdio MCP CLI daemon" limitation note, and `MCP_SETUP.md` does not yet document `--tool-profile`. | Update `README.md` and `docs/product/MCP_SETUP.md` prior to external distribution. |
| 5 | **Large-Repo Cold First-Query P95 (`~3.8s` on 2,989-file Django)** | First query builds the in-memory O(1) index; subsequent cold queries are `~416 ms` P50 and warm queries are `~9.8 ms` P50. | Optional future optimization: persist the lightweight lookup index to SQLite. |

---

**FINAL STATUS:** **`PARTIALLY READY`**
