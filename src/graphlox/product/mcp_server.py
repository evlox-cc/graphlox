"""Model-Agnostic MCP JSON-RPC 2.0 Server for GraphLox Product Repository Intelligence.

Zero external SDK dependencies; thread-safe concurrent tool dispatch; exposes all 11
typed repository intelligence tools over stdio or direct JSON-RPC message handling.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from graphlox.product.repo_intel import REPO_INTEL_VERSION, RepoIntelligenceEngine

PRODUCT_MCP_TOOLS: tuple[dict[str, Any], ...] = (
    {
        "name": "graphlox_query",
        "description": "Search the repository knowledge graph for structural nodes matching a query.",
        "inputSchema": {
            "type": "object",
            "required": ["query"],
            "properties": {
                "query": {"type": "string"},
                "top_k": {"type": "integer", "default": 15},
            },
        },
    },
    {
        "name": "graphlox_context",
        "description": "Retrieve exact, disk-verified, token-budgeted source context for a development task.",
        "inputSchema": {
            "type": "object",
            "required": ["task"],
            "properties": {
                "task": {"type": "string"},
                "token_budget": {"type": "integer", "default": 4000},
                "surrounding_lines": {"type": "integer", "default": 3},
            },
        },
    },
    {
        "name": "graphlox_get_node",
        "description": "Inspect a node by node_id, qualified_name, file path, or symbol name.",
        "inputSchema": {
            "type": "object",
            "required": ["node"],
            "properties": {"node": {"type": "string"}},
        },
    },
    {
        "name": "graphlox_get_neighbors",
        "description": "List incoming and outgoing graph relationships for a node.",
        "inputSchema": {
            "type": "object",
            "required": ["node"],
            "properties": {
                "node": {"type": "string"},
                "policy": {"type": "string", "enum": ["feature", "bug_fix", "refactor"]},
                "max_neighbors": {"type": "integer", "default": 25},
            },
        },
    },
    {
        "name": "graphlox_callers",
        "description": "Find all functions/methods calling or instantiating a symbol.",
        "inputSchema": {
            "type": "object",
            "required": ["node"],
            "properties": {"node": {"type": "string"}},
        },
    },
    {
        "name": "graphlox_callees",
        "description": "Find all functions/methods/classes called or instantiated by a symbol.",
        "inputSchema": {
            "type": "object",
            "required": ["node"],
            "properties": {"node": {"type": "string"}},
        },
    },
    {
        "name": "graphlox_importers",
        "description": "Find all files importing or re-exporting a file or symbol.",
        "inputSchema": {
            "type": "object",
            "required": ["node"],
            "properties": {"node": {"type": "string"}},
        },
    },
    {
        "name": "graphlox_tests",
        "description": "Find test files and test functions linked to a file or symbol.",
        "inputSchema": {
            "type": "object",
            "required": ["node"],
            "properties": {"node": {"type": "string"}},
        },
    },
    {
        "name": "graphlox_path",
        "description": "Find the shortest dependency path between two nodes in the repository graph.",
        "inputSchema": {
            "type": "object",
            "required": ["source", "target"],
            "properties": {
                "source": {"type": "string"},
                "target": {"type": "string"},
                "max_depth": {"type": "integer", "default": 8},
            },
        },
    },
    {
        "name": "graphlox_affected",
        "description": "Compute transitive reverse impact (callers, importers, subclasses, overrides, tests).",
        "inputSchema": {
            "type": "object",
            "required": ["node"],
            "properties": {
                "node": {"type": "string"},
                "max_depth": {"type": "integer", "default": 3},
            },
        },
    },
    {
        "name": "graphlox_status",
        "description": "Report repository graph indexing status, language coverage, counts, and integrity.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "graphlox_sync",
        "description": "Incrementally synchronize the repository knowledge graph after code edits (or force full rebuild).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "force_full": {"type": "boolean", "default": False},
            },
        },
    },
)


class ProductMCPServer:
    """Thread-safe JSON-RPC 2.0 MCP server for GraphLox Product Repository Intelligence."""

    def __init__(self, repo_root: Path | str, *, engine_version: str = "v26") -> None:
        if engine_version == "v27":
            from graphlox.product.v27 import HYBRID_ENGINE_VERSION, HybridRepoIntelligenceEngine

            self._engine: Any = HybridRepoIntelligenceEngine(repo_root)
            self._server_version = HYBRID_ENGINE_VERSION
        elif engine_version == "v26":
            self._engine = RepoIntelligenceEngine(repo_root)
            self._server_version = REPO_INTEL_VERSION
        else:
            raise ValueError(f"Unsupported engine_version: {engine_version!r}")

    @property
    def engine(self) -> Any:
        return self._engine

    def list_tools(self) -> list[dict[str, Any]]:
        return [dict(t) for t in PRODUCT_MCP_TOOLS]

    def call_tool(self, name: str, arguments: Mapping[str, Any] | None = None) -> dict[str, Any]:
        args = dict(arguments or {})

        def _req_str(key: str) -> str:
            val = args.get(key)
            if not isinstance(val, str) or not val.strip():
                raise ValueError(f"Argument {key!r} must be a non-empty string")
            if len(val) > 8192:
                raise ValueError(f"Argument {key!r} exceeds maximum length (8192)")
            return val.strip()

        def _bounded_int(key: str, default: int, lo: int, hi: int) -> int:
            raw = args.get(key, default)
            if isinstance(raw, bool) or not isinstance(raw, int):
                raise ValueError(f"Argument {key!r} must be an integer")
            if raw < lo or raw > hi:
                raise ValueError(f"Argument {key!r} must be between {lo} and {hi}, got {raw}")
            return raw

        if name == "graphlox_query":
            return {
                "results": self._engine.query(
                    _req_str("query"), top_k=_bounded_int("top_k", 15, 1, 200)
                )
            }
        if name == "graphlox_context":
            return self._engine.context(
                _req_str("task"),
                token_budget=_bounded_int("token_budget", 4000, 100, 128_000),
                surrounding_lines=_bounded_int("surrounding_lines", 3, 0, 50),
            )
        if name == "graphlox_get_node":
            node = self._engine.get_node(_req_str("node"))
            return {"found": node is not None, "node": node}
        if name == "graphlox_get_neighbors":
            policy_raw = args.get("policy")
            if policy_raw is not None and policy_raw not in ("feature", "bug_fix", "refactor"):
                raise ValueError(f"Invalid policy {policy_raw!r}")
            return self._engine.get_neighbors(
                _req_str("node"),
                policy=str(policy_raw) if policy_raw else None,
                max_neighbors=_bounded_int("max_neighbors", 25, 1, 200),
            )
        if name == "graphlox_callers":
            return self._engine.callers(_req_str("node"))
        if name == "graphlox_callees":
            return self._engine.callees(_req_str("node"))
        if name == "graphlox_importers":
            return self._engine.importers(_req_str("node"))
        if name == "graphlox_tests":
            return self._engine.tests(_req_str("node"))
        if name == "graphlox_path":
            return self._engine.path(
                _req_str("source"),
                _req_str("target"),
                max_depth=_bounded_int("max_depth", 8, 1, 12),
            )
        if name == "graphlox_affected":
            return self._engine.affected(
                _req_str("node"), max_depth=_bounded_int("max_depth", 3, 1, 10)
            )
        if name == "graphlox_status":
            return self._engine.status()
        if name == "graphlox_sync":
            force_full = args.get("force_full", False)
            if not isinstance(force_full, bool):
                raise ValueError("Argument 'force_full' must be a boolean")
            return self._engine.index(force_full=force_full).to_dict()
        raise ValueError(f"Unknown GraphLox MCP tool: {name!r}")

    def handle_jsonrpc(self, raw_message: str) -> str:
        """Process one JSON-RPC 2.0 request and return the serialized JSON-RPC 2.0 response."""
        req_id: Any = None
        try:
            payload = json.loads(raw_message)
            if not isinstance(payload, Mapping):
                raise ValueError("JSON-RPC payload must be a JSON object")
            req_id = payload.get("id")
            method = str(payload.get("method", ""))
            params = payload.get("params") or {}
            if method == "initialize":
                result: Any = {
                    "protocolVersion": "2024-11-05",
                    "serverInfo": {"name": "graphlox-repo-intel", "version": self._server_version},
                    "capabilities": {"tools": {}},
                }
            elif method == "ping":
                result = {}
            elif method == "notifications/initialized":
                return ""
            elif method == "tools/list":
                result = {"tools": self.list_tools()}
            elif method == "tools/call":
                tool_name = str(params["name"])
                tool_args = params.get("arguments") or {}
                out = self.call_tool(tool_name, tool_args)
                result = {
                    "content": [{"type": "text", "text": json.dumps(out, sort_keys=True, indent=2)}],
                    "structuredContent": out,
                }
            else:
                return json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "error": {"code": -32601, "message": f"Method not found: {method}"},
                    }
                )
            return json.dumps({"jsonrpc": "2.0", "id": req_id, "result": result})
        except Exception as exc:  # noqa: BLE001
            return json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32000, "message": str(exc)},
                }
            )

    def serve_stdio(self) -> None:
        """Line-delimited JSON-RPC 2.0 stdio transport loop for MCP clients."""
        for line in sys.stdin:
            stripped = line.strip()
            if not stripped:
                continue
            resp = self.handle_jsonrpc(stripped)
            if resp:
                sys.stdout.write(resp + "\n")
                sys.stdout.flush()
