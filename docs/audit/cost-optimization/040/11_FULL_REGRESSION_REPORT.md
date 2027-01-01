# 11 — Full Regression & Artifact Integrity Report (0.3.10 Phase K)

**Source Data:** [regression_results.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/040/regression_results.json)

---

- **Full `pytest` Suite:** **`266 / 266` PASSED** (`0` failures, `0` skipped, `0` weakened tests):
  - `262` unit tests + `4` integration tests (including `5` new 0.3.10 release-readiness tests in [test_v040_release_readiness.py](file:///Users/asifrec/Desktop/graphlox/tests/unit/product/test_v040_release_readiness.py)).
- **Clean Isolated Installs:** `4/4` (`uv` wheel, `pip` wheel, `pip` sdist, `uv` sdist) passed from neutral `/tmp` working directories.
- **Security & Failure Suite:** `20/20` passed.
- **Protection Checks:**
  - Public package version: **`0.2.0`** (unchanged)
  - Frozen research (`graphlox-research`, ADCO v1.1/v1.2.1, Spec 37): **Untouched**
  - Historical reports (`031`–`039`): **Preserved intact**
  - `LIVE_EXECUTION_LOCKED`: **`True`** (`0` paid API calls)
