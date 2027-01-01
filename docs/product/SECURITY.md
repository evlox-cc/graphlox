# GraphLox Security Model

GraphLox operates strictly locally with defense-in-depth repository, process, and network boundaries.

## Key Protections (Verified in Automated Security Suite)

- **Localhost-Only Local API:** `create_local_http_server()`, `serve_local_api()`, and `ProductConfig.validate()` reject non-localhost bind hosts (e.g., `0.0.0.0`) with `ValueError`, and enforce localhost `Host` header validation (`403 Forbidden` on DNS-rebinding attempts).
- **CORS Allowlist:** Only localhost origins receive `Access-Control-Allow-Origin`.
- **Zero Remote Telemetry & Paid-Call Lock:** Core product, MCP, Local API, and Studio make zero outbound network calls; live evaluation harnesses remain locked (`LIVE_EXECUTION_LOCKED = True`).
- **Path Traversal & Symlink Escape Rejection:** `validate_repo_relative_path()` rejects `..`, NUL bytes, absolute paths outside `repo_root`, and symlinks whose resolved target escapes `repo_root`.
- **Static Asset Confinement:** Studio static serving confines all resolved files inside the active UI directory.
- **Sensitive File Exclusion & Secret Scrubbing:** `is_sensitive_file()` excludes `.env*`, `*.pem`, `*.key`, `credentials.json`, etc., and `redact_secrets()` scrubs API keys (`sk-ant-...`, `sk-or-v1-...`, `github_pat_...`, `hf_...`, Slack tokens), `Bearer` tokens, URL-embedded credentials, and secret assignments across source previews, MCP responses, API errors, and stored telemetry.
- **Strict Input & Output Bounds:** Local API caps JSON bodies at `1 MiB`; MCP validates types, rejects unexpected keys (`additionalProperties: false`), bounds `task_description` (`<= 16,000` chars) and `token_budget`, and enforces per-tool timeouts.
- **No Code Execution:** Indexing uses static AST / Tree-sitter parsing only; repository code is never imported or executed.
- **Corrupt State & Permission Safety:** Unreadable files (`chmod 0o000`), malformed `.graphlox/config.json`, and corrupted `repo_graph.sqlite` files fail cleanly with actionable diagnostics and zero secret leakage.
- **Security Headers:** Local API sets `X-Content-Type-Options: nosniff`, `Cache-Control: no-store` on API JSON, and `Referrer-Policy: no-referrer` on Studio HTML.
