# 02 — Intent-Adaptive & Confidence-Aware Ranking Design (0.3.5)

**Date:** 2026-12-31  
**Modified File:** [adaptive_context.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/adaptive_context.py)

---

## 1. Six Generalizable Ranking Signals Implemented (Zero Hardcoding)

1. **Test-Fixture Helper Attenuation (`0.12×`):** Separates genuine test modules (`tests.py`, `test_*.py`, `*_test.py`, `*_test.go`, `*.test.*`, `*.spec.*`) from non-test fixture helpers inside `tests/` (`_is_test_fixture_helper`), eliminating fixture FPs without hiding real test suites.
2. **Explicit-Path Basename Isolation (`bare_basenames`):** Restricts bare basename matching strictly to filenames not already part of a longer explicit path fragment.
3. **Strict Test-Intent Signal Separation:** Awards top test-suite priority (`+65.0` for `exact_test_suite`, `+55.0` for `exact_test_module`) ONLY to words explicitly tied to test intent (`test_topic_words`, `*_tests`, `test_*`), downgrading coincidental body words (`dispatch`, `request`) to `+12.0`.
4. **Package-Aligned Test Tie-Breaking & Fallback Stem Matching:** Boosts test modules sharing a package directory token with top production anchors (`+8.0`), and boosts `test_<prod_stem>.py` (`+28.0`) ONLY inside an exact matched test suite directory that does not already have a primary `tests.py`.
5. **Guarded Package + Graph Coherence (`package_graph_coherence`):** Boosts same-directory, direct-import-linked companions (`+10.0`) ONLY when they already carry genuine non-`dir_prefix` lexical/symbol evidence (`score >= 6.5`), surfacing `django/core/handlers/exception.py` without flooding sibling backends.
6. **Capped Confidence Threshold + Unique-Symbol Protection:** Caps `top_prod_sc` at `65.0` in `prod_cutoff = max(14.5, min(top_prod_sc, 65.0) * 0.30)` and protects exact unique-symbol definitions (`unique_symbol`, `df <= 2`, `len >= 5`) from over-pruning.
