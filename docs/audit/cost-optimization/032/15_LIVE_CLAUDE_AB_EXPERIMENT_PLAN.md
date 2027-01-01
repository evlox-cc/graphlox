# 15 — Next Live Claude API A/B Experiment Plan (Pending Approval — NOT Executed)

**Date:** 2026-12-31  
**Status:** **DRAFT FOR EXPLICIT USER APPROVAL — ZERO PAID CALLS EXECUTED**

---

## 1. Experimental Design (3 Controlled Arms)

- **Repository Snapshot:** `django/django` @ `bb4be85f88aa6535bcebf2cf2f7ea5661d8b45b5` (tree `120c14078a6c80017d8704945426edfb28198430`, isolated `git archive`).
- **Model & Verified Pricing:** `claude-sonnet-5-6` (`\$2.00/MTok` input, `\$10.00/MTok` output, `\$2.50/MTok` 5m cache write, `\$0.10/MTok` cache read — re-verify on `claude.com` before Turn 1).
- **Arms:**
  - **Arm A (Baseline):** `list_directory`, `search_files`, `read_file` only (`cache_control` OFF).
  - **Arm B (GraphLox 0.3.2):** Same 3 tools + GraphLox 0.3.2 MCP (`tool_profile="compact"`, `416` tokens schema, compact wire text, acronym+IDF+test-slot retrieval; `cache_control` OFF for clean A vs B comparison).
  - **Arm C (GraphLox 0.3.2 + Prompt Caching):** Same as Arm B with Anthropic `cache_control: {"type": "ephemeral"}` on `[system, tools[-1], stable_repo_prefix]` verifying actual `cache_creation_input_tokens` and `cache_read_input_tokens`.
- **Tasks:** 4 Held-Out tasks (`HO_01`, `HO_02`, `HO_03`, `HO_04`) — never seen during 0.3.1/0.3.2 tuning — executed in counterbalanced order.

## 2. Critical Fixes vs Previous Live Run

1. **Output capacity fix:** Set `max_tokens = 3000` on the final synthesis turn (eliminating the `1,200`-token truncation that invalidated `5/6` runs in `live-claude-ab`) while keeping intermediate tool turns bounded (`max_tokens = 1200`, `max_turns = 7`).
2. **Budget & Safety Guard:** Confirm live Anthropic credit balance first; enforce a strict operating cap with `\$0.30` protected reserve, sequential execution only, `0` automatic retries, and persistent `spend_ledger.jsonl` flushed after every call.
3. **Strict Attribution & Quality Rubric:** Score every completed answer on the 6-dimension `0–5` rubric against Django source code; include failed-task spend in totals; never attribute savings to GraphLox on any run where Claude did not invoke MCP; report primary metric **Actual USD per Successfully Completed Task**.
