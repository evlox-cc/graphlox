# 14 — Regression, Backward Compatibility & Research Integrity (GraphLox 0.3.8)

**Source Data:** [regression_results.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/038/regression_results.json)

---

## 1. Automated Test Suite Results

- **Full `pytest` Suite:** **`256 / 256` PASSED** (`0` failures, `0` skipped, `0` weakened tests):
  - `252` unit tests (`tests/unit/`), including `6` new 0.3.8 tests in [test_v038_adaptive_overhead_and_quality.py](file:///Users/asifrec/Desktop/graphlox/tests/unit/product/test_v038_adaptive_overhead_and_quality.py)
  - `4` integration tests (`tests/integration/`)
  - All `7` GraphLox 0.3.6 deep retrieval tests (`test_v036_deep_retrieval.py`) and `4` GraphLox 0.3.7 offline E2E & cost-accounting tests (`test_v037_agent_cost_readiness.py`) pass unchanged.

## 2. Backward Compatibility & Research Protection

- **Public package version:** Preserved at **`0.2.0`** (no version bump, no package publication, no Git push).
- **Default MCP server behavior:** `GraphLoxProductMCPServer(service)` still defaults to `tool_profile="full"` (`10` tools). New `"minimal"` and `"adaptive"` profiles are strictly opt-in.
- **Frozen Research & Historical Audits:** `0` edits to `graphlox-research`, frozen ADCO v1.1/v1.2.1 algorithms, Spec 37, or historical `031–037` audit directories.
- **External Repositories:** `django`, `psf/requests`, and `pallets/flask` snapshots were never mutated; all edits ran inside isolated disposable temp workspaces.
