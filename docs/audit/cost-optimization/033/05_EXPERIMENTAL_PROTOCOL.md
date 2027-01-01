# 05 — Controlled 3-Arm Experimental Protocol

**Date:** 2026-12-31  
**Machine-Readable Config:** [experiment_config.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/033/experiment_config.json)

---

## 1. Three Experimental Arms & Factor Separation

| Comparison | Variable Isolated |
|---|---|
| **Arm B (`B_graphlox_032`) vs Arm A (`A_baseline`)** | Pure **retrieval + compact context + MCP overhead** effect (both have `cache_control = OFF`). |
| **Arm C (`C_graphlox_032_cached`) vs Arm B (`B_graphlox_032`)** | Pure **Anthropic prompt caching** effect (identical GraphLox 0.3.2 MCP, `cache_control` ON vs OFF). |
| **Arm C vs Arm A** | **Total combined** end-to-end GraphLox 0.3.2 + prompt caching effect. |
| **Turn-1 `input_tokens` + MCP response size** | Isolates **MCP schema & payload overhead** from exploration savings. |

## 2. Strict Fairness & Reproducibility Controls

- Identical `django/django` snapshot (`bb4be85f88aa6535bcebf2cf2f7ea5661d8b45b5`, tree `120c14078a6c80017d8704945426edfb28198430`).
- Identical model (`claude-sonnet-5-6`), identical standard repo tools (`list_directory`, `search_files`, `read_file`), identical turn limits (`max_turns=7`, `1,200` tool-turn / `3,000` final-turn output caps).
- Latin-square counterbalanced arm order across 6 tasks (`2` Dev + `4` Held-Out) so no arm benefits from ordering bias.
- Clean conversation per run; strictly sequential execution; zero automatic retries; every request logged with `request_id` in `spend_ledger.jsonl`.
