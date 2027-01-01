# 06 — Prompt Caching Compatibility Analysis

**Date:** 2026-12-31  
**Implementation:** `format_cache_friendly_context()` in [adaptive_context.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/adaptive_context.py)

---

## 1. Why Previous Experiments Achieved `0` Prompt Cache Hits

In `v33_matched_bm25_claude` (72 API calls), `cache_read_tokens = 0` and `cache_write_tokens = 0` across every single request because:
1. Context blocks were not separated into a deterministic, immutable prefix vs. per-turn dynamic suffix.
2. Snippet ordering could vary with task-specific score perturbations, invalidating prefix byte-equality.
3. No provider cache breakpoints (e.g., Anthropic `cache_control: {"type": "ephemeral"}`) were attached to the stable prefix.

---

## 2. GraphLox 0.3 Cache-Friendly Structure

`format_cache_friendly_context()` enforces a strict two-zone deterministic layout:

1. **Zone 1 — Stable Prefix (`stable_prefix`):**
   - Canonical repository summary header.
   - Deduplicated code snippets sorted deterministically by `(file_path, start_line, end_line, symbol_name)`.
   - Deduplicated dependency relationships sorted deterministically by `(source, edge_type, target)`.
   - Accompanied by `stable_prefix_sha256` and `stable_prefix_tokens` so callers and telemetry can verify prefix stability across turns.
2. **Zone 2 — Dynamic Suffix (`dynamic_suffix`):**
   - Current task prompt, user instructions, and turn-specific metadata (e.g., error trace or revision feedback).

Because Zone 1 depends only on the canonical set of retrieved repository symbols and their file contents, multi-step workflows (e.g., `Plan → Patch → Revision` on the same retrieved bundle) share an **identical byte-for-byte prefix**.

---

## 3. Provider Minimum-Token Threshold Caveat (Honest Engineering Note)

- **Anthropic Prompt Caching** requires a minimum cacheable prefix of **1,024 tokens** (for Claude Sonnet models) and **2,048–4,096 tokens** for certain other tiers.
- **OpenAI Prompt Caching** activates automatically for prefixes **≥ 1,024 tokens** (in 128-token increments).
- **Verified offline measurement:** On our compact 14-file polyglot fixture, `H_combined_adaptive` produced a mean `stable_prefix_tokens` of **`896.7` tokens** (and `1,008.5` tokens before deduplication).
- **Practical implication:** On small repositories or narrow tasks, GraphLox's `stable_prefix` alone may sit just below the `1,024`-token provider threshold unless combined with the agent's **system prompt + tool definitions** in the same cached prefix block. On real multi-file repositories (e.g., Django or Waplox-scale codebases) combined with a standard coding-agent system prompt (~600–1,500 tokens), the combined stable prefix reliably exceeds `1,024` tokens.

---

## 4. Verification Status

- **Verified offline:** Deterministic `stable_prefix_sha256` stability across repeated queries, immediate invalidation on file edit, and exact `stable_prefix_tokens` accounting.
- **Not yet verified live:** Actual provider `cache_read_tokens` / `cache_write_tokens` discount rates require a future, explicitly authorized live API experiment.
