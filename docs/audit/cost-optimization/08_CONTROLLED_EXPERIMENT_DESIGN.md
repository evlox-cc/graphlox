# 08 — Controlled Offline Experiment Design

**Date:** 2026-12-31  
**Manifest:** [experiment_manifest.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/experiment_manifest.json)  
**Raw Results:** [ablation_results.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/ablation_results.json)

---

## 1. Scope & Honesty Disclosure

- **Execution mode:** **100% offline controlled retrieval ablation (`0` paid API calls, `\$0.00` spend).**
- **Waplox repository status:** The Waplox repository is **not present** on this machine. Rather than skipping evaluation or fabricating Waplox numbers, we constructed a clean, disposable **14-file polyglot CRM fixture** mirroring Waplox's multi-language architecture (`Python` 9 files, `Go` 2 files, `TSX` 2 files, `TypeScript` 1 file) with realistic cross-language workflows (WhatsApp webhook gateway → Python router/lead service → React Inbox/Lead UI + tests).
- **Live paid LLM evaluation:** Explicitly **deferred** until user authorization. This experiment measures local context tokens, expected-file recall, deduplication counts, cache reuse hits, cache invalidation correctness, stable-prefix token counts, and local retrieval latency.

---

## 2. 10-Task Polyglot Benchmark Suite

| Task ID | Query Type | Expected Relevant Files |
|---|---|---|
| `T01` | Cross-language webhook trace (Go → Python) | `backend/whatsapp_router.py`, `gateway/webhook_handler.go` |
| `T02` | Localized symbol lookup | `backend/assignment.py` |
| `T03` | Cross-stack workflow (TSX → Python) | `frontend/CreateLeadForm.tsx`, `backend/lead_service.py` |
| `T04` | Single-function explanation | `backend/phone_utils.py` |
| `T05` | Cross-language auth verification (Go → Python) | `gateway/auth_client.go`, `backend/auth_service.py` |
| `T06` | Schema change impact analysis | `backend/models.py`, `backend/lead_service.py` |
| `T07` | Test discovery | `tests/test_assignment.py` |
| `T08` | End-to-end UI → API trace (TSX → TS → Python) | `frontend/InboxView.tsx`, `frontend/api_client.ts`, `backend/messages_api.py` |
| `T09` | Cross-module retry refactor (Python + Go) | `backend/whatsapp_router.py`, `gateway/webhook_handler.go` |
| `T10` | Duplicate message delivery bug | `backend/whatsapp_router.py` |

---

## 3. Eight Controlled Experimental Arms (`A`–`H`)

| Arm | Description | Variable Isolated |
|---|---|---|
| `A_existing_graphlox` | Existing GraphLox v2.6/0.2 baseline (`RepoIntelligenceEngine.context`) | Baseline control |
| `B_minimal_symbol` | Aggressive minimal mode (`minimal`, tight spans, no dedup) | Extreme budget truncation |
| `C_adaptive_budget` | Adaptive complexity-based budget sizing only | Dynamic budget estimation |
| `D_balanced_deps` | Balanced mode with dependency deduplication | Dependency pruning |
| `E_dedup_only` | Overlapping snippet & symbol span deduplication | Span deduplication |
| `F_reuse_second_pass` | Second pass on unchanged repo with content-hash reuse cache | Content-hash reuse |
| `G_cache_prefix_only` | Deterministic `[STABLE PREFIX] + [DYNAMIC SUFFIX]` formatting only | Prompt-cache layout |
| `H_combined_adaptive` | Full GraphLox 0.3 combined adaptive optimizer | Combined production candidate |

In addition, a dedicated **cache invalidation test** mutates a tracked source file by a single line after `F_reuse_second_pass` and verifies that the cached entry is immediately invalidated (`cache_invalidation_verified: true`).
