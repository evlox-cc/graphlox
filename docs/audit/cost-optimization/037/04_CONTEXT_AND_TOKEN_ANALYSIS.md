# 04 — Context & Real Tokenizer Analysis (GraphLox 0.3.7)

**Date:** 2027-01-01  
**Tokenizer:** Real `TiktokenTokenizer` (`cl100k_base`) measured on serialized Anthropic Messages API JSON payloads (`0` estimated/heuristic token counts; `0` paid API calls; **no financial savings claimed without live provider billing**).

---

## 1. Exact Multi-Turn Token Breakdown (Mean Across 6 Tasks)

| Token Component (Measured via `TiktokenTokenizer`) | Arm A (Baseline) | Arm B (GraphLox 0.3.6, No Cache) | Arm C (GraphLox 0.3.6, Cached Payload) |
|---|---:|---:|---:|
| **System prompt tokens (per turn)** | `102.0` | `172.0` | `191.0` *(includes `cache_control` JSON wrapper)* |
| **Tool schema tokens (per turn)** | `265.0` | `751.0` *(3 baseline + 5 compact MCP)* | `776.0` *(includes `cache_control` JSON key)* |
| **MCP response tokens (total/task)** | `0.0` | **`929.2`** | **`929.2`** |
| **Total raw input tokens (accumulated across turns)** | `9,539.2` | **`5,839.0`** (`−38.8%`) | `5,971.0` |
| **Total output tokens (mocked assistant turns)** | `498.5` | **`196.7`** | **`196.7`** |
| **Repeated context tokens re-sent on turns `>=2`** | `4,125.0` | **`3,080.7`** (`−25.3%`) | `3,164.7` |
| **Max cacheable prefix tokens (`cache_control` covered)** | `0.0` | `0.0` | **`2,135.3`** *(range: `1,543–2,731`)* |

## 2. Per-Repository Repeated Context & Token Efficiency

| Repository | Arm A Repeated Context Tok | Arm B Repeated Context Tok | Arm C Max Cacheable Prefix Tok | Turn-2 Cache Eligibility (`>=1,024`) |
|---|---:|---:|---:|---|
| `django/django` | `5,713.5` | `3,585.5` (`−37.2%`) | **`2,628.5`** | **100% ELIGIBLE** |
| `psf/requests` | `4,678.5` | `3,132.5` (`−33.0%`) | **`2,198.0`** | **100% ELIGIBLE** |
| `polyglot_crm` | `1,983.0` | `2,524.0` | **`1,579.5`** | **100% ELIGIBLE** |
