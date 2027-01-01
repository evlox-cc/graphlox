# GraphLox — Local-First Repository Intelligence & Adaptive Context Engine

**By EVLOX** (`https://evlox.cc`) | **Package Version:** `0.2.0` | **License:** Apache-2.0

GraphLox is a local-first, model-agnostic code knowledge graph and adaptive context retrieval engine for AI coding agents. It indexes your repository into a local SQLite dependency graph, computes minimal dependency-aware code context for natural-language tasks, exposes a zero-dependency **STDIO MCP server** (`full`, `compact`, `minimal`, and `adaptive` tool profiles), and ships with a local **GraphLox Studio** dashboard.

---

## What GraphLox Does (and Does Not Do)

**GraphLox does:**
- Build and incrementally synchronize a local polyglot code knowledge graph (`.graphlox/repo_graph.sqlite`, SQLite WAL mode) with SHA-256 freshness checks.
- Retrieve compact, deduplicated, dependency-aware source context under strict token budgets (`tiktoken`).
- Automatically adapt retrieval strategy and MCP tool-schema overhead to repository scale (`tiny`, `small`, `medium`, `large`) and query complexity.
- Serve AI coding agents via STDIO JSON-RPC 2.0 MCP (`graphlox mcp`) and developers via localhost-only GraphLox Studio (`graphlox open`).
- Keep 100% of indexing, retrieval, and telemetry local inside `<repo>/.graphlox/`.

**GraphLox does not:**
- Execute repository code during indexing (static parsing only).
- Make remote telemetry calls or hidden paid LLM API requests.
- Edit files or run tests on your behalf (it delivers verified source context to your coding agent).
- Substitute offline token estimates for actual provider API billing (Studio displays `Unavailable` whenever real provider usage records are absent).

---

## Installation

**Requirements:** Python `>= 3.12`.

```bash
# Install with pip
pip install graphlox

# Or install with uv
uv pip install graphlox

# Optional FastAPI + official MCP Python SDK extras
pip install "graphlox[product]"
```

From a local source checkout:
```bash
uv sync --frozen --extra dev
# or
pip install -e .
```

> **Supported Platforms:** Verified natively on **macOS** (Python 3.12). Cross-platform path handling and POSIX (`fcntl`) / Windows (`msvcrt`) lock fallbacks are implemented; native **Linux** and **Windows** runtime verification should be run on target CI/host environments before claiming full OS certification. The `packages/npm-graphlox` launcher is currently a private (`"private": true`) preparation package and requires Node.js `>= 18` plus Python `>= 3.12`.

---

## Quick Start

```bash
# 1. Verify installation
graphlox --version
python -m graphlox --version

# 2. Initialize and index your repository
graphlox init --root /path/to/your/repo
graphlox index --product --root /path/to/your/repo

# 3. Inspect repository status and health diagnostics
graphlox status --root /path/to/your/repo
graphlox doctor --root /path/to/your/repo

# 4. Launch GraphLox Studio locally (http://127.0.0.1:8765)
graphlox open --root /path/to/your/repo

# 5. Start the STDIO MCP server (recommended adaptive profile)
graphlox mcp --root /path/to/your/repo --tool-profile adaptive
```

---

## MCP Integration (4 Tool Profiles)

GraphLox ships a zero-dependency STDIO JSON-RPC 2.0 MCP server (`protocolVersion`: `2025-06-18`, `2025-03-26`, `2024-11-05`). Protocol frames go strictly to `stdout`; diagnostic logs go strictly to `stderr`.

| Profile | Tools Advertised | Schema Tokens / Turn (`tiktoken`) | Recommended Use |
|---|---:|---:|---|
| `adaptive` | `1` (tiny/small) or `5` (medium/large) | `80` or `422` | **Recommended default for AI coding agents** |
| `minimal` | `1` (`get_task_context`) | `80` | Tiny/small repos & single-pass workflows (`-81.0%` vs `compact`) |
| `compact` | `5` core retrieval & dependency tools | `422` | Medium/large repos needing multi-hop symbol/dependency queries |
| `full` | `10` tools (CLI default for backward compatibility) | `725` | Full administrative + Studio inspection workflows |

Configure via CLI flag (`--tool-profile adaptive`) or environment variable (`GRAPHLOX_MCP_TOOL_PROFILE=adaptive`).

### Example MCP Client Configuration (Claude Code, Cursor, VS Code, Windsurf)

```json
{
  "mcpServers": {
    "graphlox": {
      "command": "graphlox",
      "args": ["mcp", "--root", "/absolute/path/to/your/repo", "--tool-profile", "adaptive"]
    }
  }
}
```

See [MCP Integration Guide](docs/product/MCP_INTEGRATION_GUIDE.md) for per-IDE configuration templates and troubleshooting.

---

## Cost Optimization: Offline Estimates vs Actual Provider Usage

GraphLox separates context optimization metrics into distinct, non-conflated categories:
- **Estimated Token Reduction (Offline):** Measured using exact `tiktoken` (`cl100k_base`) on retrieved context and deterministic multi-turn agent simulations.
- **Local Cache Reuse:** Sub-12 ms warm retrieval hits tracked in local SQLite telemetry (`measurement_source: graphlox_telemetry`), automatically invalidated on file modify, delete, rename, dependency change, or graph rebuild (WAL-aware).
- **Provider Prompt Caching:** Stable repository prefixes and Anthropic `cache_control` breakpoint helpers (`1,024`-token minimum threshold) prepare requests for provider caching.
- **Actual Provider Usage & Financial Savings:** Reported **only** when real provider usage telemetry (`input_tokens`, `output_tokens`, `cache_creation_input_tokens`, `cache_read_input_tokens`, billed USD) is recorded via `POST /api/cost-optimization/usage`. When absent, GraphLox Studio displays **`Unavailable`** and never presents offline token estimates as verified financial savings.

---

## Documentation Index

- [Installation & Quick Start](docs/product/INSTALLATION_AND_QUICKSTART.md)
- [Developer CLI Reference](docs/product/CLI.md)
- [MCP Setup Guide](docs/product/MCP_SETUP.md)
- [MCP IDE Integration Guide](docs/product/MCP_INTEGRATION_GUIDE.md)
- [GraphLox Studio User Guide](docs/product/STUDIO_USER_GUIDE.md)
- [Architecture Overview](docs/product/ARCHITECTURE.md)
- [Security Model](docs/product/SECURITY.md)
- [Configuration Reference, Troubleshooting & FAQ](docs/product/CONFIGURATION_AND_TROUBLESHOOTING.md)

---

## License

Apache-2.0 — see [LICENSE](LICENSE) and [THIRD_PARTY_NOTICES](THIRD_PARTY_NOTICES).
