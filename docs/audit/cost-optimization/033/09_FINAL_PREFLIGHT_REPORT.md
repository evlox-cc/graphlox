# 09 — Final Preflight Report (GraphLox 0.3.2 Live Validation)

**Date:** 2026-12-31  
**Repository:** `/Users/asifrec/Desktop/graphlox` (`main`, source version `0.2.0` / `0.3.2` dev working tree)  
**Paid API Calls Executed:** `0` (`\$0.00`)

---

## FINAL STATUS: **NOT READY — FIXES REQUIRED**

*(GraphLox 0.3.2 itself is fully verified offline — `225/225` tests passing, `88.54%` held-out Django recall, `416`-token compact MCP schema, `38.9 ms` warm cache — **however**, the live 3-arm execution runner is intentionally safety-locked during this preflight-only phase and requires wiring the 3-arm execution loop before the first paid API call.)*

---

## Direct Answers to the 7 Required Preflight Questions

1. **Is the experiment harness ready?**
   - **Preflight & budget calculator:** Ready and verified (`PREFLIGHT_OK`, `0` paid calls).
   - **Live 3-arm executor:** **NOT YET READY** — existing scratch runner (`run_live_claude_ab.py`) only ran 2 arms with `max_tokens=1200` and `tool_profile="full"`, and the new runner (`run_live_claude_032_validation.py`) currently has `--execute` safety-locked during Phase 033 Preflight.
2. **What must be fixed before live execution?**
   1. Unlock and wire the 3-arm execution loop in [run_live_claude_032_validation.py](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/033/run_live_claude_032_validation.py) with `tool_profile="compact"`, `max_tokens=3000` on the final synthesis turn, Arm C `cache_control` breakpoints, full transcript persistence, and mocked-HTTP offline unit tests.
   2. User must verify remaining Anthropic account credit balance (previous run spent `\$1.676404` of `~\$2.90`, leaving `~\$1.22` unless topped up) and explicitly approve a hard spending cap.
3. **Expected cost under several spending limits (`claude-sonnet-5-6`, 3 arms/task = `\$0.3953` expected, `\$1.2410` worst-case):**
   - **`\$1.00` cap** (`\$0.85` operating): `2` tasks (`6` runs) — expected `\$0.7905`
   - **`\$1.50` cap** (`\$1.28` operating): `3` tasks (`9` runs) — expected `\$1.1858`
   - **`\$2.00` cap** (`\$1.70` operating): `4` tasks (`12` runs) — expected `\$1.5810`
   - **`\$3.00` cap** (`\$2.70` operating): `6` tasks (`18` runs, full manifest) — expected `\$2.3715`
   - **`\$5.00` cap** (`\$4.70` operating): `6` tasks (`18` runs + repeat headroom) — expected `\$2.3715`
4. **Can provider-side prompt caching be measured?**
   - **Yes:** Anthropic Messages API returns exact `usage.cache_creation_input_tokens` and `usage.cache_read_input_tokens` on every HTTP 200 response. Comparing Arm C (`cache_control` ON) against Arm B (`cache_control` OFF) cleanly isolates real provider cache-read savings.
5. **How will incomplete or failed tasks be handled?**
   - Zero automatic retries; every failed/partial request is logged in `spend_ledger.jsonl`, its actual billed cost is included in arm totals, incomplete runs fail the completion gate (`0` completed tasks), and any Arm B/C run with `0` MCP calls is excluded from GraphLox savings attribution.
6. **Exact command required to execute the experiment (AFTER fixes + explicit user approval):**
   ```bash
   # Preflight check (0 API calls — works today):
   /Users/asifrec/Desktop/graphlox/.venv/bin/python \
     /Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/033/run_live_claude_032_validation.py \
     --preflight-only

   # Live execution (ONLY after wiring the 3-arm loop and explicit user cap approval):
   /Users/asifrec/Desktop/graphlox/.venv/bin/python \
     /Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/033/run_live_claude_032_validation.py \
     --execute --i-approve-paid-api-spend --budget-cap <APPROVED_USD_CAP>
   ```
7. **Remaining risks:**
   - Unknown remaining Anthropic prepaid balance (likely `~\$1.22` unless topped up), small sample size (`2–6` tasks — no statistical significance claims), and possibility that Claude skips MCP on simple tasks or still issues follow-up reads.
