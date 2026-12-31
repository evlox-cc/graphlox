# Security & Privacy Review (`SECURITY_REVIEW.md`)

**Date:** 2026-12-31

## 1. Findings & Resolutions

| # | Finding | Severity | Status | Fix / Evidence |
|---|---|---|---|---|
| 1 | URL-embedded credentials (e.g., `postgres://user:pass@host`) leaked in `get_task_context` (service & MCP) | **High** | **FIXED** | Added `src/graphlox/studio_product/security_util.py` scrubbing URL credentials, secret env assignments (`AWS_SECRET_ACCESS_KEY`, `DB_PASSWORD`, etc.), `github_pat_`, `xox[baprs]-`, and `hf_` tokens across `service.py`, `telemetry.py`, `mcp_server.py`, and `local_api.py`. |
| 2 | `GET /api/graph?module=/etc` returned HTTP `200` (empty list) instead of rejecting absolute paths outside repo | **Low–Med** | **FIXED** | Added `validate_repo_relative_path()` returning HTTP `403` for absolute paths outside `repo_root`, `..` traversal, and NUL bytes. |
| 3 | Local API lacked `Host` header check (DNS rebinding exposure against localhost ports) | **Medium** | **FIXED** | Added `_is_allowed_host()` on `GET`/`POST`/`PATCH` rejecting non-localhost `Host` headers (e.g., `evil.attacker.com`) with HTTP `403`. |
| 4 | Symlinks pointing outside `repo_root` & sensitive files (`.env`, `id_rsa`, `credentials.json`) | **Info** | **PASS** | Active test confirmed `app/escape.py`, `.env`, `id_rsa`, and `credentials.json` were ALL excluded from indexing. |
| 5 | Non-localhost binding (`0.0.0.0`, `192.168.1.5`, `example.com`) | **Info** | **PASS** | Refused with `ValueError` in both `ProductConfig.validate()` and `create_local_http_server()`. |
| 6 | Config API mutation (`PATCH /api/config`) | **Info** | **PASS** | Disallowed keys (`api_host`) -> `400`; out-of-range budget (`10`) -> `400`; invalid privacy mode -> `400`. |

## 2. Privacy Modes Verified (With Real Matching Query)
| Mode | Task Description | Context Snapshot Stored | Secret Scrubbing |
|---|---|---|---|
| `redacted` *(default)* | Scrubbed, multi-line preserved (max 4,000 chars) | Yes (scrubbed) | **PASS** |
| `summary_only` | Scrubbed first line only (max 140 chars) | **No** | **PASS** |
| `full` | Scrubbed (max 16,000 chars) | Yes (scrubbed) | **PASS** |

## 3. Unresolved / Residual Risks
- Regex-based secret scrubbing reduces accidental exposure of known formats but cannot guarantee detection of arbitrary high-entropy secrets or obfuscated credentials.
- No user authentication exists on the localhost-only HTTP API (by design for single-user local tooling; DNS rebinding is mitigated via `Host` validation, non-localhost binding is refused, and CORS is allowlisted).
- Optional `create_fastapi_app()` uses FastAPI's `CORSMiddleware` without an explicit `TrustedHostMiddleware`; add `TrustedHostMiddleware` if ever exposing beyond stdlib server.
