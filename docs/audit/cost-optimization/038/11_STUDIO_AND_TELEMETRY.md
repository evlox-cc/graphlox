# 11 — GraphLox Studio & Telemetry Upgrade (GraphLox 0.3.8)

**Modified Files:**
- [service.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/service.py) (`get_repo_profile`, `recommend_retrieval_strategy`, upgraded `get_cost_optimization_summary`)
- [telemetry.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/telemetry.py) (added `provider_cache_creation_tokens` & `provider_cache_read_tokens` to `overview`)
- [local_api.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/local_api.py) (added `GET /api/cost-optimization/strategy`)
- [index.html](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/studio_ui/index.html) (upgraded `renderCostOptimization` view)

---

## 1. Studio Cost-Optimization View Enhancements

The local Studio `AI Cost Optimization` view and `GET /api/cost-optimization` now transparently expose:
1. **Repository Profile & Adaptive Strategy Card:** `size_tier`, `file_count`, `total_code_bytes`, `avg_file_bytes`, `symbol_count`, `edge_count`, `graph_density`, indexing status, retrieval mode, and `adaptive_resolved_profile`.
2. **MCP Schema Overhead Telemetry:** exact `tiktoken`-measured per-turn schema + system addon cost for `minimal` / `compact` / `full` / `adaptive` profiles.
3. **Strict Local Cache vs Provider Prompt Cache Separation:**
   - Local cache reuse hits (`measurement_source: "graphlox_telemetry"`)
   - Provider cache creation & read tokens (`measurement_source: "actual_provider_usage"` or `"Unavailable"`)
4. **Strict Estimated vs Verified Financial Separation:**
   - Estimated context tokens explicitly labeled `"Estimated (non-financial)"`
   - Verified API spend and verified cost reduction explicitly render **`"Unavailable"`** whenever live provider usage records are absent (never fabricated `$0.00` or percentage claims).
