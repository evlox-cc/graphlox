# 08 — Independent Quality Evaluation

**Date:** 2026-12-31  
**Machine-Readable Record:** [quality_evaluation.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/live-claude-ab/quality_evaluation.json)

---

## 1. Critical Output-Truncation Confounder

On **all 6 completed runs (`T1`–`T3`, Arms A & B)**, the final synthesis turn terminated with **`stop_reason = "max_tokens"`** at `1,200` output tokens. Because `claude-sonnet-5-6` consumes output tokens for internal reasoning before/during final response emission:
- **5 of 6 runs** (`T1_A`, `T2_A`, `T2_B`, `T3_A`, `T3_B`) hit `1,200` output tokens **before emitting final answer text** (`final_answer` = `0` chars).
- **1 of 6 runs (`T1_B`)** emitted **`2,879` chars** of grounded architecture analysis citing **3/5 expected files** (`django/core/handlers/wsgi.py`, `django/core/handlers/base.py`, `django/urls/resolvers.py`) and **6/6 valid snapshot `.py` files (`0` fabricated paths)** before truncating prior to `django/core/handlers/exception.py` and `tests/handlers/tests.py`.

---

## 2. Rubric Scores (`0`–`5` per Dimension, Max `30`)

| Task | Arm | Final Answer Emitted? | Expected Files Found | Correctness | Relevant Files | Dependency Understanding | Completeness | Unsupported Claims | Technical Usefulness | **Total (/30)** |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `T1_feature_flow` | `A_baseline` | No (`max_tokens`) | 0 / 5 | 0 | 0 | 0 | 0 | 0 | 0 | **0** |
| `T1_feature_flow` | `B_graphlox` | Partial (`2,879` chars) | 3 / 5 | 4 | 3 | 4 | 2 | 5 | 3 | **21** |
| `T2_cross_module_deps` | `A_baseline` | No (`max_tokens`) | 0 / 5 | 0 | 0 | 0 | 0 | 0 | 0 | **0** |
| `T2_cross_module_deps` | `B_graphlox` | No (`max_tokens`) | 0 / 5 | 0 | 0 | 0 | 0 | 0 | 0 | **0** |
| `T3_bug_investigation` | `A_baseline` | No (`max_tokens`) | 0 / 4 | 0 | 0 | 0 | 0 | 0 | 0 | **0** |
| `T3_bug_investigation` | `B_graphlox` | No (`max_tokens`) | 0 / 4 | 0 | 0 | 0 | 0 | 0 | 0 | **0** |
| `T4_change_impact` | `B_graphlox` | Halted (`\$1.70` cap) | — | — | — | — | — | — | — | *N/A* |

---

## 3. Honest Assessment

Because `max_tokens = 1200` starved the final synthesis turn on `5/6` runs across both arms, **quality comparison between Condition A and Condition B is confounded by the output cap** and cannot support a claim that GraphLox improved or degraded end-to-end answer quality. Any future live re-run must raise `max_tokens` for the final synthesis turn (e.g., `2,500–4,000`) while keeping tool-use turns compact.
