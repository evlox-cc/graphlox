# 06 — Task & Quality Evaluation Plan

**Date:** 2026-12-31  
**Machine-Readable Artifacts:** [task_manifest.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/033/task_manifest.json), [evaluation_criteria.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/033/evaluation_criteria.json)

---

## 1. Selected 6 Matched Tasks (2 Dev Calibration + 4 Unseen Held-Out)

| Task ID | Split | Category | Counterbalanced Arm Order | Expected Files |
|---|---|---|---|---:|
| `DEV_01_feature_flow` | `dev` | `feature_flow` | `A → B → C` | 5 |
| `DEV_03_bug_investigation` | `dev` | `bug_investigation` | `B → C → A` | 4 |
| `HO_01_feature_flow` | `held_out` | `feature_flow` | `C → A → B` | 4 |
| `HO_02_cross_module_deps` | `held_out` | `cross_module_deps` | `A → C → B` | 4 |
| `HO_03_bug_investigation` | `held_out` | `bug_investigation` | `B → A → C` | 3 |
| `HO_04_change_impact` | `held_out` | `change_impact` | `C → B → A` | 3 |

## 2. Independent Quality Rubric & Completion Gate

- **6 dimensions (`0–5` each, max `30`):** Correctness, Relevant files identified, Dependency understanding, Completeness, Unsupported claims (`5` = zero fabricated paths/symbols), Technical usefulness.
- **Task Completion Gate:** A run counts as **completed** ONLY if (1) `final_answer` is non-empty, (2) final `stop_reason != "max_tokens"`, (3) rubric score `≥ 21/30`, and (4) `0` fabricated file paths verified against `django_snapshot_ab`.
- **Primary Endpoint:** **Actual provider-billed USD per successfully completed task** (failed/incomplete run costs are ALWAYS included in the numerator!).
- **Strict Attribution:** If Claude makes `0` MCP calls in Arm B or C, that run is logged honestly and NEVER credited as a GraphLox saving.
