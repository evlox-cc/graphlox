# Security Model

GraphLox is designed to operate locally with strict repository and network boundaries.

## Key Protections
- **Localhost-only Local API:** `create_local_http_server` and `ProductConfig.validate()` reject non-localhost hosts (e.g., `0.0.0.0`).
- **CORS Allowlist:** Only configured localhost origins and the server's active localhost port receive `Access-Control-Allow-Origin`.
- **No Remote Telemetry / No Paid Calls:** Zero outbound network calls are made by `studio_product` core, MCP, Local API, or Studio UI.
- **Repository Boundary Enforcement:** MCP and Local API reject `..` path traversal, NUL bytes, and absolute paths resolving outside `repo_root`.
- **Static Asset Confinement:** Static UI serving confines resolved paths inside `studio_ui/`.
- **Sensitive File Exclusion:** Common secret files (`.env`, `*.pem`, `*.key`, `credentials.json`, etc.) are filtered out of search, symbols, graph views, and source previews via `is_sensitive_file()`.
- **Secret Scrubbing:** `redact_secrets()` scrubs API keys/tokens from symbol source previews, MCP responses, API error messages, and stored telemetry.
- **No Code Execution:** Graph indexing uses static AST / Tree-sitter / structural parsing only; repository code is never imported or executed.
- **Request Limits:** Local API enforces a 1 MiB JSON body cap; MCP enforces per-tool timeouts and bounded pagination limits.
- **Security Headers:** Local API sets `X-Content-Type-Options: nosniff`, `Cache-Control: no-store` on API JSON, and `Referrer-Policy: no-referrer` on Studio HTML.
