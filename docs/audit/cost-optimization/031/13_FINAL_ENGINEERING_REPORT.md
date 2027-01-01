# 13 — Final Engineering Report (GraphLox 0.3.1)

**Date:** 2026-12-31  
**Repository:** `/Users/asifrec/Desktop/graphlox` (version `0.2.0` preserved; `0` paid API calls executed)

---

## FINAL VERDICT: **READY FOR PAID VALIDATION**

*(Offline engineering targets achieved on MCP response size `−48.25%`, lean schema overhead `−63.80%`, recall `+68.13 pp` to `81.25%`, precision `4.7×` to `53.57%`, dependencies `51.7×`, `100%` cache reuse, and `224/224` tests passing. Actual live API cost reduction is NOT claimed until an explicitly approved paid A/B validation run proves it.)*

---

## Direct Answers to All 15 Required Questions

1. **What was wrong with GraphLox 0.3?**
   - On the 2,989-file `django/django` snapshot, unmodified 0.3 had only **`13.12%` relevant-file recall** (`0%` on 4/8 tasks), emitted **`13,260`-char pretty-printed duplicated JSON MCP responses**, carried **`1,304` est tokens/turn** of verbose MCP tool schemas, suffered `29.4%` recall collapse in `minimal` mode, had an outdated `0.20/1M` cache-read rate, and lacked a live Anthropic `cache_control` builder.
2. **Which root causes were confirmed?**
   - All 3 live-experiment root causes were directly verified in source and raw data: (1) duplicated/indented MCP JSON wire bloat, (2) `+1,029` actual tokens/turn schema overhead, and (3) low retrieval recall forcing Claude into full fallback exploration — plus the `max_tokens=1200` harness truncation confounder.
3. **Which source files changed?**
   - [adaptive_context.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/adaptive_context.py), [mcp_server.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/mcp_server.py), [service.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/service.py), [telemetry.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/telemetry.py), [index.html](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/studio_ui/index.html), and [test_studio_product.py](file:///Users/asifrec/Desktop/graphlox/tests/unit/product/test_studio_product.py).
4. **What was implemented?**
   - Compact deduplicated MCP wire renderer, lean 10-tool & compact 5-tool MCP profiles, 8-category IDF-weighted graph-grounded retrieval with 1-hop dependencies and sufficiency reporting, recall-safe adaptive budgets with per-snippet body caps, 5-layer caching, Anthropic `build_anthropic_cached_payload()`, verified `2026-12-31` pricing, idempotent `request_id` cost accounting, and Studio dashboard enhancements.
5. **How much smaller are MCP responses?**
   - Mean MCP wire payload dropped from **`13,260.12` chars (`~3,314.6` est tok)** to **`6,863.62` chars (`~1,715.4` est tok)** — **`−48.25%` smaller**.
6. **How much schema overhead was removed?**
   - Full 10-tool schema: **`−36.51%`** (`5,218 → 3,313` chars; `1,304 → 828` est tok). Compact 5-tool profile: **`−63.80%`** vs 0.3 full (`5,218 → 1,889` chars; `1,304 → 472` est tok).
7. **How much did context-token consumption change?**
   - Offline MCP estimated context tokens dropped **`−48.25%`** (`3,314.6 → 1,715.4` adaptive; `950.5` in recall-safe `minimal` mode). Actual live billed token consumption awaits approved paid validation.
8. **Did relevant-file recall improve?**
   - **Yes, dramatically:** `13.12%` → **`81.25%`** (`+68.13 pp`), precision `11.37%` → **`53.57%`**, MRR **`1.00`**, dependencies `2.0` → **`103.38`**, and `minimal` mode recall `81.25%` (zero collapse).
9. **Did GraphLox reduce unnecessary exploration?**
   - Offline, 0.3.1 now surfaces `81.25%` of expected files and `103.38` cross-file dependencies on Turn 1 at `~1,715` tokens vs `~6,472` tokens for ordinary file reading (`−73.5%` estimated). Live turn-count reduction must be proven in the next approved paid experiment.
10. **Does prompt caching actually work?**
    - **Offline structure verified (`8/8` Django tasks `≥ 1,024` cacheable tokens, mean `2,449` tokens, 3 breakpoints); live provider `cache_read_input_tokens` NOT yet verified** because zero paid API calls were run in 0.3.1.
11. **Is actual provider cost accounting correct?**
    - **Yes:** verified against `2026-12-31` `claude.com` pricing (`\$0.10/MTok` cache read on `claude-sonnet-5-6`), `None` for unpriced models, and idempotent `request_id` deduplication verified by unit tests.
12. **Which tests passed?**
    - **All `224 / 224` offline unit & regression tests passed** (`0` failures, `0` errors).
13. **Which tests failed?**
    - **None (`0` failures).**
14. **What remains unresolved?**
    - (a) Mean Django recall (`81.25%`) is still below the `95%` aspiration target (7 companion files edged out of the top-7 anchor cap); (b) live paid API cost reduction and live Anthropic `cache_read_input_tokens` remain unproven until an authorized paid validation run is executed; (c) React `studio/` build still requires Node.js/npm on this iMac.
15. **Is GraphLox ready for another paid A/B experiment?**
    - **YES — READY FOR PAID VALIDATION** (pending explicit user approval & confirmed Anthropic balance).

---

## Paid Validation Plan (For Future User Approval — NOT Executed)

- **Budget:** Confirm live Anthropic credit balance first; set strict operating cap (e.g. `\$1.50`–`\$2.00` depending on confirmed remaining credits).
- **Critical Harness Fix vs Previous Run:** Raise `max_tokens` on the final synthesis turn to **`3,000`** (preventing the `1,200`-token truncation confounder) while keeping tool turns bounded (`max_tokens=1,200`).
- **3-Arm Controlled Comparison on `django/django` (`bb4be85f88aa6535bcebf2cf2f7ea5661d8b45b5`):**
  - **Arm A:** Baseline without GraphLox (`list_directory`, `search_files`, `read_file`).
  - **Arm B:** GraphLox 0.3.1 (`tool_profile="compact"`, compact wire text, IDF graph-grounded retrieval, caching OFF for fair base comparison).
  - **Arm C:** GraphLox 0.3.1 + verified Anthropic `cache_control: {"type": "ephemeral"}` on `[system + tools + stable_prefix]`.
- **Primary Endpoint:** Actual Anthropic-billed USD per completely answered, rubric-verified developer task (including all failed/partial calls and zero credit for tasks where MCP is not invoked).
