# 17 — Final Engineering Report (GraphLox 0.3.2)

**Date:** 2026-12-31  
**Repository:** `/Users/asifrec/Desktop/graphlox` (`main`, version `0.2.0` preserved, `0` paid API calls executed)

---

## FINAL ENGINEERING VERDICT: **1. READY FOR PAID VALIDATION**

*(With an explicit, honest disclosure that held-out recall reached **`88.54%`** across 2,989-file Django — a massive `+75.42 pp` leap from 0.3's `13.12%` with zero held-out overfitting — though `6.46 pp` below the `95%` stretch goal, and actual live API cost reduction + live Anthropic prompt-cache hits remain unproven until the approved paid experiment runs.)*

---

## Direct Answers to All 15 Final Verification Questions

1. **Were previous 0.3.1 results independently verified?** **Yes** — compact MCP wire format, 5-tool compact profile, idempotent cost accounting, and cache invalidation were confirmed, while 4 real weaknesses (rough `chars/4` estimates, acronym-CamelCase regex bug, missing test-suite slots, and `1,247 ms` warm-cache bypass bug) were uncovered and fixed.
2. **Were the previous root causes correctly identified?** **Yes** — all 3 live-experiment root causes (MCP wire bloat, schema overhead, low retrieval recall) plus the `max_tokens=1200` harness truncation were confirmed in code and raw data.
3. **Why were files missed in 0.3.1?** All `7/7` missed files were indexed; `5/7` were `tests/<suite>/tests.py` crowded out of top-7, and `2/7` (`wsgi.py`, `resolvers.py`) were missed due to the acronym-CamelCase regex ignoring `WSGIHandler`/`URLResolver`.
4. **What changed in retrieval?** Fixed acronym-CamelCase extraction, added `O(1)` pre-indexed graph lookup cache (`_get_graph_index`), added directory-prefix matching, anchor-importer test boosting, dedicated test-suite slots, and fast pre-retrieval warm-cache bypass.
5. **Did held-out retrieval quality improve?** **Yes:** Dev macro recall rose `13.12% (0.3) → 81.25% (0.3.1) → 91.88% (0.3.2)`; unseen Validation achieved `85.42%`; unseen Held-Out achieved **`88.54%`** (`5/8` held-out tasks at `100%`, MRR `0.9375`, `0` tasks below `66.7%`).
6. **Did context efficiency improve?** **Yes:** Real `TiktokenTokenizer` MCP context averaged `1,712.2` tokens across all 24 tasks (`−47.1%` chars vs 0.3), with zero blind budget-filling up to `6,000` tokens (`2,039.5` ceiling) and `91.88%` recall preserved even in `minimal` mode (`1,015.1` tokens).
7. **Did MCP response size improve?** **Yes:** `13,260.1` chars (0.3) → `7,014.9` chars (0.3.2 Dev, `−47.10%`) while carrying `7×` higher recall and `100×` more graph dependencies.
8. **Did schema overhead improve?** **Yes:** `5,218` chars (0.3 full) → `3,313` chars / `714` tiktoken tokens (0.3.2 full) → `1,889` chars / **`416` tiktoken tokens** (0.3.2 compact 5-tool, `−63.80%`) → `489` chars / `117` tiktoken tokens (primary tool only).
9. **Did dependency accuracy improve?** **Yes:** Established cross-file graph edges rose from `2.00` (0.3) to `208.04` mean across 24 tasks (`252.9` Dev, `216.0` Held-Out), all grounded in real indexed `graph.edges()`.
10. **Does caching work locally?** **Yes:** `24/24` (`100%`) warm hits on Django at **`38.94 ms`** (`32.0×` faster than 0.3.1's `1,246.94 ms`), with verified file-mutation invalidation and cross-task isolation.
11. **Has actual Anthropic caching been demonstrated?** **No** — offline breakpoints and `≥1,024`-token eligibility are verified, but live provider `cache_read_input_tokens` require the approved paid test.
12. **Is API cost accounting correct?** **Yes** — verified against `2026-12-31` `claude.com` pricing (`\$0.10/MTok` cache read on `claude-sonnet-5-6`), `None` for unpriced models, and idempotent `request_id` deduplication.
13. **Did all regression tests pass?** **Yes — `225 / 225` passed (`0` failures, `0` errors).**
14. **What remains unresolved?** (a) Held-out recall (`88.54%`) is `6.46 pp` below the `95%` stretch target; (b) live paid API dollar savings and live Anthropic cache-read hits await approved live testing; (c) generalization to non-Django polyglot repos in live agent workflows remains to be tested live.
15. **Is another paid experiment justified?** **Yes** — with all 3 live-experiment root causes fixed, `32×` faster warm caching, `88.54%` held-out recall, `416`-token compact schemas, and the `max_tokens=3000` synthesis fix in [15_LIVE_CLAUDE_AB_EXPERIMENT_PLAN.md](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/032/15_LIVE_CLAUDE_AB_EXPERIMENT_PLAN.md), GraphLox 0.3.2 is **READY FOR PAID VALIDATION** once you explicitly approve budget and execution.
