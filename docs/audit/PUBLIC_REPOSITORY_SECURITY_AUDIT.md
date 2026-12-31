# Public Repository Security & Privacy Audit (`PUBLIC_REPOSITORY_SECURITY_AUDIT.md`)

**Date:** 2026-12-31  
> *No discovered secret values are printed anywhere in this report.*

## 1. Environment Files & Git History
| File | Exists on Disk? | Tracked by Git? | In Git History? | Status |
|---|---|---|---|---|
| `.env` | No | No | No | OK |
| **`.env.local`** | **YES** | No *(gitignored)* | No | **KEEP LOCAL — never commit** |
| `.env.example` | YES | YES | YES | OK (template) |

> **Important Operational Security Warning (Out-of-Band):** API keys were pasted in earlier chat messages prior to this audit. **Rotate/revoke any OpenRouter or Anthropic API keys that were previously pasted into chat transcripts**, even though they are not committed to Git history.

## 2. Automated Non-Printing Secret & PII Scan Summary

### Product, Source, Tests & Docs
| Category | Hits | Real Secret or Synthetic/Doc? | Action |
|---|---:|---|---|
| `openai_or_openrouter_key` | 20 | All in `tests/unit/` (synthetic test fixtures verifying redaction/providers) | OK (keep fake prefixes obvious, e.g., `sk-test-fake-...`) |
| `anthropic_key` | 11 | All in `tests/unit/` (synthetic test fixtures) | OK |
| `github_token` | 1 | `tests/unit/product/test_studio_product.py:322` (synthetic redaction test) | OK |
| `private_key_block` | 1 | `tests/unit/product/test_v23_reliability_audit.py:205` (synthetic redaction test) | OK |
| `db_url_with_creds` | 6 | Docstring/report examples & synthetic unit tests (`security_util.py:4`, `docs/product/*.md`, `test_studio_product.py`) | Replace with `<user>:<password>` placeholders in docs if desired |
| **`local_home_path` (`/Users/asifrec`)** | **6** | `src/graphlox/adco_v13/experiments.py:324` + 5 `docs/product/*.md` reports | **REPLACE** with `<repo_root>` before going public |
| `email_address` | 11 | Synthetic unit test fixtures in `tests/unit/product/` | OK |

### `research/`, `experiments/`, `audit/`, `GraphLox_Phase4_Execution_Package/`
- **`local_path` (`/Users/asifrec`):** **119 files** (`78` in `research/`, `22` in `audit/`, `18` in `experiments/`, `1` in `GraphLox_Phase4_Execution_Package/`). **Do NOT publish those folders raw without path scrubbing or separating into a private research archive.**
- **`openai_openrouter` pattern matches in `experiments/`:** **20 files** — all inside `experiments/research_benchmark/overnight_full_campaign/retrieval/raw/pallets__flask-5014/*.json` (likely Flask source code snippets matching `sk-...`, NOT API keys, **flagged for manual verification without printing** before any public release).

## 3. `.gitignore` Gaps (NEEDS UPDATE)
Add the following rules to root `.gitignore`:
```gitignore
# SQLite WAL sidecars & GraphLox local state
*.sqlite-shm
*.sqlite-wal
*.lock
.graphlox/
studio/node_modules/
studio/dist/
src/graphlox/studio_product/studio_dist/
```
Currently **190 `.sqlite-shm`**, **190 `.sqlite-wal`**, and **101 `.lock`** files show as untracked because `.gitignore` only lists `*.sqlite` and `*.db`.

## 4. Runtime Security Posture (`studio_product/`)
- Verified: localhost-only binding (`127.0.0.1` / `localhost` / `::1`), DNS rebinding `Host` header rejection (`403`), CORS allowlist, repo boundary enforcement (`..`, NUL, and absolute paths outside repo → `403`), symlink escape exclusion, sensitive file filtering (`.env`, `id_rsa`, `credentials.json`, `*.pem`, `*.key`), secret scrubbing across API/MCP/telemetry, and 1 MiB POST body cap.
