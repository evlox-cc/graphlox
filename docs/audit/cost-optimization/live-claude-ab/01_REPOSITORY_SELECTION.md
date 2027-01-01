# 01 — Repository Selection & Snapshot Verification

**Date:** 2026-12-31  
**Machine-Readable Record:** [snapshot_identifier.json](file:///Users/asifrec/Desktop/graphlox/docs/audit/cost-optimization/live-claude-ab/snapshot_identifier.json)

---

## 1. Selection Criteria & Local Repository Audit

We inspected all locally available repositories on this machine before selecting the target:
- **Waplox:** Verified **absent** on this Mac (`/Users/asifrec/Desktop/*waplox*`, `/Users/asifrec/*waplox*`).
- **Selected Repository:** **`django/django`** (`/Users/asifrec/GraphLox-Live-Experiment/django`) — the largest real-world, multi-layer, multi-language codebase present locally.

## 2. Isolated Snapshot Identity

Created a clean, read-only experimental snapshot via `git archive` (excluding `.git`, untracked files, credentials, and binaries) so the original repository was never modified and both experimental conditions used the exact same bytes:

| Field | Value |
|---|---|
| **Repository Name** | `django/django` |
| **Original Location** | `/Users/asifrec/GraphLox-Live-Experiment/django` |
| **Snapshot Location** | `/Users/asifrec/.gemini/antigravity/brain/de7bc49b-7855-47d9-81cb-bae5dd927150/scratch/django_snapshot_ab` |
| **Git Commit SHA** | `bb4be85f88aa6535bcebf2cf2f7ea5661d8b45b5` |
| **Git Tree SHA** | `120c14078a6c80017d8704945426edfb28198430` |
| **Branch** | `main` |
| **Total Snapshot Files** | `7,109` |
| **Top File Extensions** | `.py` (`2,943`), `.po` (`1,274`), `.mo` (`1,263`), `.txt` (`735`), `.html` (`371`), `.js` (`111`), `.json` (`58`), `.css` (`44`) |

## 3. GraphLox Indexing Verification

- Indexed the isolated snapshot cleanly using `GraphLoxProductService.index_repository(force_full=True)`:
  - **Status:** `success`
  - **Duration:** `13.97 s`
  - **Source Files Indexed:** `2,989` (`2,944` Python, `45` JavaScript)
  - **Index Run ID:** `idx_851076108b51`
  - **MCP Server Verification:** `initialize` + `tools/list` (`10` tools) + `tools/call` verified over JSON-RPC 2.0 before any paid API call.
