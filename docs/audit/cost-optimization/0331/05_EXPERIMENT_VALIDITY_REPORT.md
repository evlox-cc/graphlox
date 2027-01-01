# 05 — Experiment Validity Report (Phase 033.1)

**Date:** 2026-12-31

---

## 1. Scientific Validity Checklist

| Validity Criterion | Enforcement in Harness & Protocol | Status |
|---|---|---|
| Identical task prompts & snapshot across arms | Loaded from `task_manifest.json` against read-only `django_snapshot_ab` (`bb4be85f...`) | **VERIFIED** |
| Identical model & generation settings | `claude-sonnet-5-6`, `max_turns=7`, `1,200` tool / `3,000` final turn across all 3 arms | **VERIFIED** |
| Counterbalanced execution order | Latin-square `arm_order` per task in `task_manifest.json` (`2` Dev + `4` Held-Out) | **VERIFIED** |
| Complete response capture & no silent truncation | Full `transcript` persisted; `stop_reason == "max_tokens"` explicitly flagged `incomplete_max_tokens` | **VERIFIED** |
| Independent quality scoring | 6-dimension `0–5` rubric in `evaluation_criteria.json` verified against snapshot files, independent of token cost | **VERIFIED** |
| Honest GraphLox attribution | `graphlox_attributed = False` whenever `mcp_tool_calls == 0` | **VERIFIED** |
| Honest prompt-caching verification | `provider_caching_verified = True` ONLY when provider returns `cache_read_input_tokens > 0` | **VERIFIED** |
