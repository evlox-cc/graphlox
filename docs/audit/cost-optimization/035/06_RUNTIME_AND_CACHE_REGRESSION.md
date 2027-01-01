# 06 — Runtime & Cache Regression Report (0.3.5)

**Date:** 2026-12-31

---

## 1. Latency, Token & Cache Verification Across 52 Tasks

| Repository / Split | Mean Tiktoken Tokens | Cold P50 (ms) | Cold P95 (ms) | Warm P50 (ms) | Warm Hit Rate |
|---|---:|---:|---:|---:|---:|
| `polyglot_crm` (`10` tasks) | `340.6` | `15.14` | `18.42` | **`7.77`** | **`100.0%`** |
| `psf/requests` (`10` tasks) | `831.6` | `31.03` | `67.12` | **`12.19`** | **`100.0%`** |
| `django/django` (`32` tasks, `2,989` files) | `1,463.7` (`1,368.3` HO-16) | `455.9` | `534.2` | **`21.4`** (`16.6` HO-16) | **`100.0%`** |
| **Combined All 36 Held-Out** | **`933.8`** | **`32.68`** | `534.21` | **`13.00`** | **`100.0%`** (`36/36`) |

- Warm cache latency (`7.8–21.4 ms`), `100%` warm hit rate (`52/52`), and `100%` file-mutation invalidation correctness are all preserved.
