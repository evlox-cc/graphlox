# GraphLox MCP IDE Integration Guide

**Product:** GraphLox by EVLOX (`https://evlox.cc`) | **Version:** `0.2.0`  
**Transport:** STDIO JSON-RPC 2.0 (`2025-06-18`, `2025-03-26`, `2024-11-05`; `stdout` = JSON-RPC frames only, `stderr` = logs)

Replace `/path/to/.venv/bin/graphlox` with `"graphlox"` if GraphLox is installed globally on your `PATH`, and replace `/absolute/path/to/your/repo` with your repository path.

---

## 1. Claude Code (`.mcp.json` or `~/.claude.json`)

```json
{
  "mcpServers": {
    "graphlox": {
      "command": "/path/to/.venv/bin/graphlox",
      "args": ["mcp", "--root", "/absolute/path/to/your/repo", "--tool-profile", "adaptive"]
    }
  }
}
```

## 2. Cursor (`.cursor/mcp.json`)

```json
{
  "mcpServers": {
    "graphlox": {
      "command": "/path/to/.venv/bin/graphlox",
      "args": ["mcp", "--root", "/absolute/path/to/your/repo", "--tool-profile", "adaptive"]
    }
  }
}
```

## 3. VS Code (`.vscode/mcp.json`)

```json
{
  "servers": {
    "graphlox": {
      "type": "stdio",
      "command": "/path/to/.venv/bin/graphlox",
      "args": ["mcp", "--root", "/absolute/path/to/your/repo", "--tool-profile", "compact"]
    }
  }
}
```

## 4. Windsurf (`~/.codeium/windsurf/mcp_config.json`)

```json
{
  "mcpServers": {
    "graphlox": {
      "command": "/path/to/.venv/bin/graphlox",
      "args": ["mcp", "--root", "/absolute/path/to/your/repo"],
      "env": {
        "GRAPHLOX_MCP_TOOL_PROFILE": "minimal"
      }
    }
  }
}
```

---

## 5. Multi-Repository Isolation

Each MCP server process is strictly scoped to the single repository passed via `--root`. To work on multiple repositories simultaneously, register separate server entries (e.g., `"graphlox-api"` and `"graphlox-web"`) with distinct `--root` paths.

---

## 6. Verification Scope (Honest Disclosure)

- **Verified End-to-End via Real Subprocess STDIO Execution:** All 4 exact command/argument/env configurations above were executed directly via subprocess pipes from a clean isolated wheel install, verifying `initialize` (`2025-06-18`), silent `notifications/initialized`, `tools/list` profile counts (`1`/`5`/`10`), multi-turn `get_task_context` cache consistency, error codes (`-32700`, `-32600`, `-32601`, `isError=true`), path-traversal blocking, repository isolation, pure `stdout` JSON-RPC, and exit code `0` on EOF.
- **Desktop GUI Click-Throughs:** Live GUI click-through testing inside Claude Desktop, Cursor, VS Code, and Windsurf desktop applications should be performed on target developer workstations.
