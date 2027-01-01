# GraphLox Configuration Reference, Troubleshooting & FAQ

---

## 1. Configuration File (`.graphlox/config.json`)

Created by `graphlox init --root <repo>` and editable via `PATCH /api/config` or GraphLox Studio → **Settings**.

| Key | Type | Default | Description |
|---|---|---|---|
| `retrieval_engine` | string | `"repo_intel"` | Default retrieval engine (`repo_intel`, `hybrid_v27`, `adco_v1_1`, `adco_v1_2_1`). |
| `default_context_budget` | int | `4096` | Default token budget (`100` to `max_context_budget`). |
| `max_context_budget` | int | `32768` | Upper bound on requested token budgets. |
| `api_host` | string | `"127.0.0.1"` | Localhost-only bind host (`127.0.0.1`, `localhost`, or `::1`; non-localhost rejected). |
| `api_port` | int | `8765` | Preferred Local API / Studio port (auto-scans upward if occupied). |
| `mcp_timeout_seconds` | float | `30.0` | Per-tool MCP execution timeout (indexing uses a `180s` minimum floor). |
| `telemetry_enabled` | bool | `true` | Record local retrieval/indexing telemetry in `.graphlox/telemetry.sqlite`. |
| `telemetry_privacy_mode` | string | `"redacted"` | `redacted` (scrub secrets), `summary_only` (omit snapshots), or `full`. |
| `telemetry_store_context_snapshot` | bool | `true` | Persist bounded redacted context snapshots (`<= 24,000` chars). |
| `telemetry_retention_days` | int | `30` | Retention horizon (`>= 1` day) for automatic event pruning. |
| `telemetry_max_events` | int | `500` | Maximum stored retrieval events (`>= 10`). |
| `logging_level` | string | `"INFO"` | Diagnostic log verbosity (`DEBUG`, `INFO`, `WARNING`, `ERROR`) on `stderr`. |

## 2. Environment Variables

| Variable | Effect |
|---|---|
| `GRAPHLOX_MCP_TOOL_PROFILE` | Default MCP tool profile (`full`, `compact`, `minimal`, `adaptive`) when `--tool-profile` is omitted. |
| `GRAPHLOX_PYTHON` | Explicit Python `>= 3.12` executable path used by the optional `packages/npm-graphlox` launcher. |

---

## 3. Troubleshooting

### `Malformed or unreadable GraphLox config JSON`
`.graphlox/config.json` contains invalid JSON or out-of-range values. Regenerate clean defaults safely:
```bash
graphlox init --root /path/to/repo --force
```

### Corrupted Graph Database (`status: corrupted` or `doctor` unhealthy)
If an indexing process was killed or the SQLite file was damaged, rebuild cleanly without touching your source files:
```bash
graphlox index --product --full --root /path/to/repo
```

### `Python >= 3.12 required`
macOS ships an older system `/usr/bin/python3` (e.g., 3.9). Create a Python 3.12+ environment via `uv venv --python 3.12 .venv` or install Python 3.12+ and point your IDE MCP `"command"` to `/path/to/.venv/bin/graphlox`.

### MCP Client Fails to Parse JSON-RPC
Ensure your wrapper script does **not** redirect `stderr` into `stdout` (`2>&1`). GraphLox writes all logs strictly to `stderr` and protocol frames strictly to `stdout`.

### Port 8765 Already in Use
`graphlox open` automatically detects whether GraphLox Studio is already running for the same repository (reusing it) or selects the next free localhost port automatically. You can also pass `--port <port>`.

---

## 4. Frequently Asked Questions (FAQ)

**Q: Does GraphLox send my source code to external servers or make paid API calls?**  
No. All indexing, graph storage, retrieval, MCP serving, and Studio telemetry run 100% locally.

**Q: Why does Studio show `Unavailable` for Verified API Spend and Verified Financial Savings?**  
GraphLox never fabricates financial savings from offline token estimates. Those fields populate only when actual provider usage records (`input_tokens`, `output_tokens`, `cache_read_input_tokens`, billed USD) are recorded via `POST /api/cost-optimization/usage`.

**Q: Which MCP profile should I use?**  
Use `--tool-profile adaptive`. It exposes 1 tool (`80` tokens/turn) on tiny/small repositories to eliminate schema overhead and 5 core tools (`422` tokens/turn) on medium/large repositories.

**Q: Are files modified, deleted, or renamed reflected immediately without stale cache hits?**  
Yes. GraphLox validates per-file SHA-256 hashes and a WAL-aware blake2b fingerprint of `repo_graph.sqlite` + `repo_graph.sqlite-wal` on every lookup, and evicts adaptive caches on file additions, modifications, deletions, renames, and rebuilds.
