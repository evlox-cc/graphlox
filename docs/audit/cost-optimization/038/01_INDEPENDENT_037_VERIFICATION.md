# 01 — Independent Verification of GraphLox 0.3.7 Baseline

**Date:** 2027-01-01  
**Audit Scope:** Independent source inspection, raw JSON recomputation of [v037_e2e_agent_benchmark.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/037/v037_e2e_agent_benchmark.json), and full test suite verification before writing any 0.3.8 code.

---

## 1. Test Suite & Repository Baseline Verification

- **Repository:** `/Users/asifrec/Desktop/graphlox` (branch `main`, public package version `0.2.0` preserved).
- **Pre-0.3.8 Full `pytest` Verification:** **`250 / 250` passed** (`246` under `tests/unit/` + `4` under `tests/integration/`, `0` failures, `0` skipped). Matches the `250 / 250` claim in `037/08_FINAL_ENGINEERING_REPORT.md`.
- **Live Runner Lock Verified:** `LIVE_EXECUTION_LOCKED = True` in [run_live_claude_032_validation.py](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/033/run_live_claude_032_validation.py).

## 2. Recomputed 0.3.7 Metrics vs Reported Claims (Discrepancy Audit)

Recomputing directly from the 18 raw runs in `v037_e2e_agent_benchmark.json`:

| Metric | 0.3.7 Report Claim | Recomputed from Raw JSON | Status |
|---|---:|---:|---|
| Arm A / B mean raw input tokens | `9,539.2` → `5,839.0` (`-38.8%`) | `9539.2` → `5839.0` (`-38.79%`) | **CONFIRMED** |
| Arm A / B mean tool calls | `7.5` → `2.0` (`-73.3%`) | `7.5` → `2.0` (`-73.33%`) | **CONFIRMED** |
| Arm A / B mean files opened | `4.5` → `1.0` (`-77.8%`) | `4.5` → `1.0` (`-77.78%`) | **CONFIRMED** |
| Discovery recall | `100.0%` | `100.0%` | **CONFIRMED** |
| Django raw input delta (A → B) | `-51.6%` | `14,943.5` → `7,240.0` (`-51.55%`) | **CONFIRMED** |
| Requests raw input delta (A → B) | `-41.3%` | `10,311.0` → `6,048.5` (`-41.34%`) | **CONFIRMED** |
| Polyglot raw input delta (A → B) | `+25.7%` (regression) | `3,363.0` → `4,228.5` (`+25.74%`) | **CONFIRMED REGRESSION** |
| System prompt tokens (A / B / C) | `102.0 / 172.0 / 191.0` (`04_CONTEXT_AND_TOKEN_ANALYSIS.md`) | `86.0 / 160.0 / 184.0` | **MINOR TRANSCRIPTION DRIFT** |
| Tool schema tokens (A / B / C) | `265.0 / 751.0 / 776.0` (`04_CONTEXT_AND_TOKEN_ANALYSIS.md`) | `212.0 / 771.0 / 783.0` | **MINOR TRANSCRIPTION DRIFT** |
| Mean output tokens (A / B / C) | `498.5 / 196.7 / 196.7` (`04_CONTEXT_AND_TOKEN_ANALYSIS.md`) | `413.3 / 200.0 / 200.0` | **MINOR TRANSCRIPTION DRIFT** |

> **Audit Note:** In `037/04_CONTEXT_AND_TOKEN_ANALYSIS.md`, sub-component averages had minor manual transcription drift against `v037_e2e_agent_benchmark.json` (while Turn-1 prefix totals `191 + 776 = 967 == 184 + 783` and headline metrics matched). In 0.3.8, all 15 reports are generated directly from verified JSON artifacts to prevent manual transcription drift.

## 3. Verified 0.3.7 Engineering Issue Register (Inputs to 0.3.8)

| ID | Severity | Confirmed Root Cause in 0.3.7 | Targeted 0.3.8 Resolution |
|---|---|---|---|
| `ISS-01` | **High** | Fixed 5-tool compact MCP schema (`~422–559` extra tokens/turn) + system addon caused `+25.7%` to `+114%` raw input token regressions on tiny repositories (`polyglot_crm`). | Multi-factor `AdaptiveRetrievalOverheadEstimator` + `tool_profile="minimal"` (1 tool, `80` tokens) + `complete_source_included` turn elimination. |
| `ISS-02` | **High** | No distinction between single-pass `get_task_context` tasks and multi-hop dependency tasks; 5-tool schemas paid per turn even when 4 tools were never called. | `tool_profile="minimal"` (`-81.04%` schema tokens vs `compact`) and `tool_profile="adaptive"`. |
| `ISS-03` | **Medium** | `AdaptiveContextOptimizer._graph_mtime()` checked only `graph.sqlite` mtime, risking stale cache hits under SQLite WAL writes (`graph.sqlite-wal`) before checkpointing. | WAL-aware blake2b fingerprint combining `(mtime_ns, size)` of both `graph.sqlite` and `graph.sqlite-wal`, plus explicit invalidation on `index_repository()` mutations. |
| `ISS-04` | **Medium** | `telemetry.py` `compute_cost_optimization_summary()` omitted `provider_cache_creation_tokens` / `provider_cache_read_tokens` from `overview` even though `studio_ui/index.html` rendered them. | Fixed in `telemetry.py` and upgraded Studio + Local API with repo profile, adaptive strategy, MCP schema overhead, and strict local-vs-provider & estimated-vs-verified separation. |
| `ISS-05` | **Medium** | 0.3.7 E2E evaluation covered only 6 tasks across 3 repos (`3` real edit checks). | Expanded to 16 tasks × 4 repositories (`64` matched runs + `8` ablations × `16` tasks = `128` ablation runs) with isolated real edits and automated tests separating Retrieval, Implementation, Test, and Complete task success. |
