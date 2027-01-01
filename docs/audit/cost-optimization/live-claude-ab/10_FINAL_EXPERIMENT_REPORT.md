# 10 — Final Experiment Report: GraphLox 0.3 Live Claude API A/B Evaluation

**Date:** 2026-12-31  
**Model:** `claude-sonnet-5-6` (Official Anthropic API)  
**Repository:** Isolated `django/django` snapshot (`bb4be85f88aa6535bcebf2cf2f7ea5661d8b45b5`, `7,109` total files, `2,989` indexed by GraphLox in `13.97 s`)  
**Total Actual API Spend:** **`\$1.676404 USD`** (Hard cap: `\$2.00`; Operating cap: `\$1.70`; Protected reserve: `\$0.30` intact)

---

## 1. FINAL VERDICT

### **D. INCONCLUSIVE**

**Justification (strictly evidence-grounded):**
1. **Quality-adjusted cost per completed task could not be reliably established** because `max_tokens = 1200` caused `5/6` completed matched runs (`T1_A`, `T2_A`, `T2_B`, `T3_A`, `T3_B`) to hit `stop_reason = "max_tokens"` before emitting final answer text, `T4` was halted after Turn 1 by the `\$1.70` operating budget cap, and on `T3_B` Claude chose not to invoke any GraphLox MCP tool (`0` MCP calls).
2. **However, on actual observed token consumption and API expenditure across the 3 completed matched pairs (`T1`–`T3`), GraphLox 0.3 did NOT reduce cost — it materially INCREASED cost and tokens whenever MCP was invoked:**
   - **Matched-pair input tokens:** `304,255` (Baseline A) vs `405,885` (GraphLox B) → **`+33.40%` MORE input tokens (`−33.40%` reduction)**.
   - **Matched-pair total tokens:** `316,456` (Baseline A) vs `418,559` (GraphLox B) → **`+32.26%` MORE total tokens (`−32.26%` reduction)**.
   - **Matched-pair actual API spend:** **`\$0.730520`** (Baseline A) vs **`\$0.938510`** (GraphLox B) → **`+28.47%` HIGHER actual cost (`−28.47%` reduction)**.
   - **Matched-pair API requests:** `16` (Baseline A) vs `18` (GraphLox B) → **`+12.50%` MORE requests (`−12.50%` reduction)**.
   - On the two tasks where Claude actually called GraphLox MCP (`T1`, `T2`), Condition B cost **`+43.70%` more (`T1`)** and **`+29.42%` more (`T2`)**.

---

## 2. Three Concrete Engineering Defects Uncovered by This Live Experiment

This real-world live test paid for itself in engineering clarity — it exposed three exact reasons why offline context-token savings (`−29.74%`) did **not** translate into live agent API savings:

1. **Bloated Pretty-Printed JSON Envelope in `GraphLoxProductMCPServer.call_tool()`:**
   - `mcp_server.py` currently serializes the full structured result dict with `json.dumps(scrubbed, indent=2, sort_keys=True)` into the MCP `text` block, duplicating `stable_prefix`, `context_text`, snippet arrays, and telemetry metadata into **`>12,000` characters (`~3,500+` tokens) per single MCP call**.
   - **Fix needed:** Return **compact, plain-text rendered `stable_prefix` only** (zero redundant JSON keys or indentation) in the MCP `content[0].text` payload, cutting MCP tool-result size by `~60–75%`.
2. **MCP Tool Schema Overhead (`+1,029` Input Tokens per Turn) Without Prompt Caching:**
   - Registering 5 verbose MCP tool schemas added **`+1,029` input tokens on every single turn** (`~7,200–8,232` extra tokens per 7–8 turn task).
   - **Fix needed:** Consolidate MCP tool definitions (tighter descriptions/schemas) and enable Anthropic ephemeral prompt caching on `[system + tools + stable_prefix]` (`\$0.10/MTok` cache read vs `\$2.00/MTok` base input).
3. **Retrieval Relevance Gap on Large Codebases Causing Full Fallback Exploration:**
   - After calling `get_task_context(mode="adaptive")` on `T1` and `T2`, Claude still made **more** `read_file` calls (`13` vs `10`, `26` vs `25`) and **+1 extra turn** than Baseline A. Unless GraphLox's first-turn MCP response directly delivers the exact files/symbols needed (eliminating 2–4 follow-up exploration turns), MCP acts as *additive* token overhead instead of a cost saver.

---

## 3. Complete Artifact Index (`docs/audit/cost-optimization/live-claude-ab/`)

- Reports:
  1. [01_REPOSITORY_SELECTION.md](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/live-claude-ab/01_REPOSITORY_SELECTION.md)
  2. [02_EXPERIMENT_CONFIGURATION.md](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/live-claude-ab/02_EXPERIMENT_CONFIGURATION.md)
  3. [03_BUDGET_AND_SPEND_LEDGER.md](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/live-claude-ab/03_BUDGET_AND_SPEND_LEDGER.md)
  4. [04_TASK_DEFINITIONS_AND_EVALUATION.md](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/live-claude-ab/04_TASK_DEFINITIONS_AND_EVALUATION.md)
  5. [05_BASELINE_RESULTS.md](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/live-claude-ab/05_BASELINE_RESULTS.md)
  6. [06_GRAPHLOX_RESULTS.md](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/live-claude-ab/06_GRAPHLOX_RESULTS.md)
  7. [07_ACTUAL_TOKEN_AND_COST_COMPARISON.md](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/live-claude-ab/07_ACTUAL_TOKEN_AND_COST_COMPARISON.md)
  8. [08_QUALITY_EVALUATION.md](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/live-claude-ab/08_QUALITY_EVALUATION.md)
  9. [09_PROMPT_CACHING_RESULTS.md](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/live-claude-ab/09_PROMPT_CACHING_RESULTS.md)
  10. [10_FINAL_EXPERIMENT_REPORT.md](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/live-claude-ab/10_FINAL_EXPERIMENT_REPORT.md)
- Machine-readable artifacts:
  - [experiment_manifest.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/live-claude-ab/experiment_manifest.json)
  - [snapshot_identifier.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/live-claude-ab/snapshot_identifier.json)
  - [spend_ledger.jsonl](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/live-claude-ab/spend_ledger.jsonl)
  - [cost_and_token_comparison.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/live-claude-ab/cost_and_token_comparison.json)
  - [quality_evaluation.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/live-claude-ab/quality_evaluation.json)
  - [primary_ab_results.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/live-claude-ab/primary_ab_results.json)
  - [pilot_result.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/live-claude-ab/pilot_result.json)
