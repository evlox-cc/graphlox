# 04 — Expanded 24-Task Retrieval Benchmark (Dev / Val / Held-Out)

**Date:** 2026-12-31  
**Snapshot:** `django/django` @ `bb4be85f88aa6535bcebf2cf2f7ea5661d8b45b5` (`2,989` indexed files)  
**Machine-Readable Evidence:** [expanded_benchmark_results.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/032/expanded_benchmark_results.json)

---

## 1. Split-Level Summary (Zero Tuning on Held-Out!)

| Split | Tasks | Micro Recall | Macro Recall | Recall@5 | Recall@10 | Precision@5 | Precision@10 | Mean MRR | Mean Tiktoken Tokens | Mean Cold (ms) | Mean Warm (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Development** | 8 | **91.89%** | **91.88%** | 72.50% | 91.88% | 67.50% | 53.12% | **1.0000** | 1,704.6 | 2,171.1 *(incl. 1st index)* | **44.4** |
| **Validation** | 8 | **85.71%** | **85.42%** | 75.00% | 85.42% | 52.50% | 37.50% | **0.9375** | 1,709.4 | 893.8 | **33.1** |
| **Held-Out** *(unseen)* | 8 | **88.46%** | **88.54%** | 78.13% | 88.54% | 50.00% | 35.94% | **0.9375** | 1,722.5 | 928.9 | **39.3** |
| **All 24 Tasks** | **24** | **89.01%** | **88.61%** | **75.21%** | **88.61%** | **56.67%** | **42.19%** | **0.9583** | **1,712.2** | **1,331.3** *(926.4 post-1st)* | **38.9** |

---

## 2. Individual Task Results (All 24 Tasks Reported Honestly)

| Task ID | Split | Category | Recall | Hits | Precision | MRR | Tiktoken Tok | Deps | Cold (ms) | Warm (ms) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `DEV_01_feature_flow` | dev | `feature_flow` | 80.0% | 4/5 | 50.0% | 1.00 | 1,745 | 229 | 10,642.3 | 41.2 |
| `DEV_02_cross_module_deps` | dev | `cross_module_deps` | **100.0%** | 5/5 | 62.5% | 1.00 | 1,728 | 474 | 1,097.8 | 71.7 |
| `DEV_03_bug_investigation` | dev | `bug_investigation` | **100.0%** | 4/4 | 50.0% | 1.00 | 1,619 | 213 | 909.9 | 37.5 |
| `DEV_04_change_impact` | dev | `change_impact` | **100.0%** | 5/5 | 62.5% | 1.00 | 1,743 | 221 | 865.0 | 41.2 |
| `DEV_05_api_route_tracing` | dev | `api_route_tracing` | 80.0% | 4/5 | 50.0% | 1.00 | 1,724 | 170 | 938.6 | 34.5 |
| `DEV_06_data_flow` | dev | `data_flow` | **100.0%** | 5/5 | 62.5% | 1.00 | 1,637 | 397 | 1,045.1 | 59.4 |
| `DEV_07_test_discovery` | dev | `test_discovery` | **100.0%** | 4/4 | 50.0% | 1.00 | 1,740 | 228 | 935.8 | 43.1 |
| `DEV_08_config_investigation` | dev | `config_investigation` | 75.0% | 3/4 | 37.5% | 1.00 | 1,701 | 91 | 934.3 | 26.8 |
| `VAL_01_feature_flow` | val | `feature_flow` | 75.0% | 3/4 | 37.5% | 1.00 | 1,730 | 128 | 930.4 | 29.9 |
| `VAL_02_cross_module_deps` | val | `cross_module_deps` | **100.0%** | 4/4 | 50.0% | 1.00 | 1,698 | 145 | 861.5 | 31.4 |
| `VAL_03_bug_investigation` | val | `bug_investigation` | 66.7% | 2/3 | 25.0% | 1.00 | 1,706 | 369 | 921.4 | 57.1 |
| `VAL_04_change_impact` | val | `change_impact` | 75.0% | 3/4 | 37.5% | 1.00 | 1,726 | 82 | 858.7 | 25.5 |
| `VAL_05_api_route_tracing` | val | `api_route_tracing` | 66.7% | 2/3 | 25.0% | 1.00 | 1,728 | 215 | 893.3 | 39.2 |
| `VAL_06_data_flow` | val | `data_flow` | **100.0%** | 4/4 | 50.0% | 0.50 | 1,734 | 106 | 899.7 | 26.8 |
| `VAL_07_test_discovery` | val | `test_discovery` | **100.0%** | 3/3 | 37.5% | 1.00 | 1,723 | 93 | 914.0 | 29.5 |
| `VAL_08_config_investigation` | val | `config_investigation` | **100.0%** | 3/3 | 37.5% | 1.00 | 1,630 | 104 | 871.5 | 25.5 |
| `HO_01_feature_flow` | held_out | `feature_flow` | 75.0% | 3/4 | 37.5% | 0.50 | 1,739 | 242 | 881.8 | 40.7 |
| `HO_02_cross_module_deps` | held_out | `cross_module_deps` | **100.0%** | 4/4 | 50.0% | 1.00 | 1,718 | 146 | 942.1 | 35.6 |
| `HO_03_bug_investigation` | held_out | `bug_investigation` | **100.0%** | 3/3 | 37.5% | 1.00 | 1,683 | 294 | 936.9 | 48.1 |
| `HO_04_change_impact` | held_out | `change_impact` | **100.0%** | 3/3 | 37.5% | 1.00 | 1,750 | 73 | 910.1 | 21.7 |
| `HO_05_api_route_tracing` | held_out | `api_route_tracing` | 66.7% | 2/3 | 25.0% | 1.00 | 1,684 | 383 | 955.9 | 58.4 |
| `HO_06_data_flow` | held_out | `data_flow` | 66.7% | 2/3 | 25.0% | 1.00 | 1,734 | 316 | 967.4 | 50.0 |
| `HO_07_test_discovery` | held_out | `test_discovery` | **100.0%** | 2/2 | 25.0% | 1.00 | 1,720 | 168 | 904.8 | 33.8 |
| `HO_08_config_investigation` | held_out | `config_investigation` | **100.0%** | 4/4 | 50.0% | 1.00 | 1,752 | 106 | 932.1 | 26.1 |

*Honest note:* Held-out macro recall (`88.54%`) generalizes strongly without overfitting (`14/24` tasks at `100%` recall, `0` tasks below `66.7%`), though it sits `6.46 pp` below the `95%` stretch target.
