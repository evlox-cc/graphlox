# 02 — Three-Arm Parity Report (Phase 033.1)

**Date:** 2026-12-31  
**Verified By:** `test_01_all_three_arms_completion_and_bc_parity` in [test_live_validation_harness.py](file:///Users/asifrec/Desktop/graphlox/tests/unit/product/test_live_validation_harness.py)

---

## 1. Side-by-Side Arm Equivalence Verification

| Dimension | `A_baseline` | `B_graphlox_032` | `C_graphlox_032_cached` |
|---|---|---|---|
| **Model & Endpoint** | `claude-sonnet-5-6` (`/v1/messages`) | Identical | Identical |
| **Repository Snapshot** | `django_snapshot_ab` (`bb4be85f...`) | Identical | Identical |
| **Standard Repo Tools** | `list_directory`, `search_files`, `read_file` | Identical | Identical |
| **GraphLox 0.3.2 Compact MCP (`5` tools, `416` tok)** | Disabled (`0` MCP tools) | Enabled (`8` tools total) | **Identical to B** (`8` tools total) |
| **System Prompt** | Base prompt | Base + GraphLox addon | **Identical text to B** |
| **Turn & Output Caps** | `7` turns (`1,200` tool / `3,000` final) | Identical | Identical |
| **Anthropic `cache_control: {"type": "ephemeral"}`** | OFF | OFF | **ON** (`system[0]`, `tools[-1]`, first MCP `tool_result`) |

## 2. Strict B vs C Parity Proof

Mocked request inspection confirmed that **B and C are byte-for-byte identical in model, tool list, tool schemas, system prompt text, and turn limits — ONLY `cache_control` differs.** `provider_caching_verified` is set to `True` ONLY when the provider returns `cache_read_input_tokens > 0` (never inferred from sending `cache_control`).
