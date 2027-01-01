"""STDIO MCP server for GraphLox Product Layer (10 typed tools).

Logs strictly to ``sys.stderr`` so ``sys.stdout`` carries valid JSON-RPC 2.0
protocol frames only. Works with zero extra dependencies via the built-in
STDIO JSON-RPC loop, and also provides an optional ``build_official_mcp_app``
adapter for the official ``mcp`` Python SDK when ``graphlox[product]`` is installed.
"""

from __future__ import annotations

import json
import logging
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from pathlib import Path
from typing import Any, Callable, TextIO

from graphlox.studio_product.security_util import redact_secrets, validate_repo_relative_path
from graphlox.studio_product.service import PRODUCT_VERSION, GraphLoxProductService

MCP_PROTOCOL_VERSION = "2025-03-26"
SUPPORTED_MCP_VERSIONS: tuple[str, ...] = ("2025-06-18", "2025-03-26", "2024-11-05")
SERVER_NAME = "graphlox-repository-intelligence"

logger = logging.getLogger("graphlox.studio_product.mcp")


def _configure_stderr_logging(level: str = "INFO") -> None:
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(logging.Formatter("[graphlox-mcp] %(levelname)s %(message)s"))
        logger.addHandler(handler)
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    logger.propagate = False


def _validate_rel_path(value: str | None, repo_root: Path) -> str | None:
    if value is None or value == "":
        return None
    try:
        return validate_repo_relative_path(value, repo_root)
    except PermissionError as exc:
        raise ValueError(str(exc)) from exc


def _validate_int(
    value: Any,
    name: str,
    *,
    default: int,
    minimum: int,
    maximum: int,
) -> int:
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"Parameter '{name}' must be an integer.")
    if value < minimum or value > maximum:
        raise ValueError(f"Parameter '{name}' must be between {minimum} and {maximum}, got {value}.")
    return value


def _validate_str(
    value: Any,
    name: str,
    *,
    required: bool = False,
    max_len: int = 16_000,
) -> str | None:
    if value is None:
        if required:
            raise ValueError(f"Required parameter '{name}' is missing.")
        return None
    if not isinstance(value, str):
        raise ValueError(f"Parameter '{name}' must be a string.")
    if len(value) > max_len:
        raise ValueError(f"Parameter '{name}' exceeds maximum length ({max_len}).")
    if required and not value.strip():
        raise ValueError(f"Parameter '{name}' must not be empty.")
    return value


def _scrub_obj(obj: Any) -> Any:
    if isinstance(obj, str):
        return redact_secrets(obj)
    if isinstance(obj, list):
        return [_scrub_obj(x) for x in obj]
    if isinstance(obj, dict):
        return {str(k): _scrub_obj(v) for k, v in obj.items()}
    return obj


COMPACT_TOOL_NAMES: tuple[str, ...] = (
    "get_task_context",
    "search_code_graph",
    "get_dependencies",
    "get_symbol_details",
    "get_related_files",
)

MINIMAL_TOOL_NAMES: tuple[str, ...] = ("get_task_context",)
VALID_TOOL_PROFILES: tuple[str, ...] = ("full", "compact", "minimal", "adaptive")

# Ultra-lean 1-tool definition for tiny/small repos (~105 tiktoken tokens vs ~559 compact / ~1,100 full)
MINIMAL_TOOL_DEFINITIONS: tuple[dict[str, Any], ...] = (
    {
        "name": "get_task_context",
        "description": "Retrieve dependency-aware code context for a task.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_description": {"type": "string"},
                "token_budget": {"type": "integer", "minimum": 100, "maximum": 32768},
                "mode": {"type": "string", "enum": ["adaptive", "minimal", "balanced", "deep"]},
            },
            "required": ["task_description"],
            "additionalProperties": False,
        },
    },
)


def get_tool_definitions_for_profile(profile: str) -> list[dict[str, Any]]:
    """Return the tool schema list for a concrete MCP profile ('full', 'compact', or 'minimal')."""
    if profile == "minimal":
        return [dict(t) for t in MINIMAL_TOOL_DEFINITIONS]
    if profile == "compact":
        return [dict(t) for t in TOOL_DEFINITIONS if t["name"] in COMPACT_TOOL_NAMES]
    if profile == "full":
        return [dict(t) for t in TOOL_DEFINITIONS]
    raise ValueError(f"Unsupported concrete tool profile: {profile!r}")


def _format_compact_mcp_text(tool_name: str, scrubbed: Any) -> str:
    """Render compact, deduplicated wire text for LLM consumption (no pretty-print JSON bloat)."""
    if not isinstance(scrubbed, dict):
        return json.dumps(scrubbed, separators=(",", ":"), sort_keys=True)

    if tool_name == "get_task_context" and isinstance(scrubbed.get("context"), str) and scrubbed["context"].strip():
        opt = scrubbed.get("optimization") or {}
        files = scrubbed.get("selected_files") or []
        deps = scrubbed.get("dependencies") or []
        meta_parts = [
            f"engine={scrubbed.get('engine', 'adaptive')}",
            f"tokens={scrubbed.get('tokens_used', 0)}/{scrubbed.get('token_budget', 0)}",
            f"files={len(files)}",
            f"deps={len(deps)}",
        ]
        if opt.get("task_category"):
            meta_parts.append(f"cat={opt['task_category']}")
        if opt.get("confidence"):
            meta_parts.append(f"conf={opt['confidence']}")
        if "sufficient_to_proceed" in opt:
            meta_parts.append(f"sufficient={str(bool(opt['sufficient_to_proceed'])).lower()}")
        if opt.get("complete_source_included"):
            meta_parts.append("complete=true")
        if opt.get("cache_reused"):
            meta_parts.append("cache_reused=true")
        header = "[graphlox " + " ".join(meta_parts) + "]"
        return f"{header}\n{scrubbed['context']}"

    if tool_name == "search_code_graph" and isinstance(scrubbed.get("results"), list):
        rows = scrubbed["results"]
        if not rows:
            return f"[search_code_graph total=0 query={scrubbed.get('query', '')}]"
        lines = [f"[search_code_graph total={len(rows)}]"]
        for r in rows[:25]:
            lines.append(
                f"{r.get('file_path', '')}:{r.get('start_line', '')} "
                f"{r.get('kind', '')} {r.get('qualified_name', '')} "
                f"(in={r.get('incoming_count', 0)},out={r.get('outgoing_count', 0)})"
            )
        return "\n".join(lines)

    if tool_name == "get_related_files" and scrubbed.get("found") and isinstance(scrubbed.get("related_files"), list):
        rfs = scrubbed["related_files"]
        lines = [f"[related_files target={scrubbed.get('target', '')} count={len(rfs)}]"]
        for rf in rfs[:25]:
            if isinstance(rf, dict):
                lines.append(f"{rf.get('file_path', '')} ({rf.get('relationship', rf.get('kind', 'related'))})")
            else:
                lines.append(str(rf))
        return "\n".join(lines)

    return json.dumps(scrubbed, separators=(",", ":"), sort_keys=True)


TOOL_DEFINITIONS: tuple[dict[str, Any], ...] = (
    {
        "name": "index_repository",
        "description": "Index or incrementally re-index the repository.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "force_full": {"type": "boolean", "default": False},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "get_repository_summary",
        "description": "Return repository index status, languages, counts, and top modules.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "search_code_graph",
        "description": "Search indexed code symbols by name, qualified name, or query.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "file_path": {"type": "string"},
                "entity_type": {"type": "string"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 100, "default": 20},
            },
            "required": ["query"],
            "additionalProperties": False,
        },
    },
    {
        "name": "get_symbol_details",
        "description": "Return symbol metadata, bounded source snippet, and graph relationships.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "symbol_id": {"type": "string"},
                "include_source": {"type": "boolean", "default": True},
                "max_source_lines": {"type": "integer", "minimum": 10, "maximum": 400, "default": 120},
            },
            "required": ["symbol_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "get_dependencies",
        "description": "Return callers, callees, importers, and transitive impact for a symbol or file.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "symbol_or_file": {"type": "string"},
                "max_depth": {"type": "integer", "minimum": 1, "maximum": 4, "default": 2},
            },
            "required": ["symbol_or_file"],
            "additionalProperties": False,
        },
    },
    {
        "name": "get_task_context",
        "description": "Retrieve compact, deduplicated, dependency-aware code context for a task.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_description": {"type": "string"},
                "token_budget": {"type": "integer", "minimum": 100, "maximum": 32768},
                "engine": {"type": "string", "enum": ["repo_intel", "hybrid_v27", "adco_v1_1", "adco_v1_2_1"]},
                "mode": {"type": "string", "enum": ["adaptive", "minimal", "balanced", "deep"]},
            },
            "required": ["task_description"],
            "additionalProperties": False,
        },
    },
    {
        "name": "get_related_files",
        "description": "Return files directly connected to a file or symbol in the dependency graph.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file_or_symbol": {"type": "string"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 100, "default": 25},
            },
            "required": ["file_or_symbol"],
            "additionalProperties": False,
        },
    },
    {
        "name": "get_graph_data",
        "description": "Return bounded graph nodes and edges at module, file, or symbol level.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "level": {"type": "string", "enum": ["module", "file", "symbol"], "default": "module"},
                "module": {"type": "string"},
                "entity_type": {"type": "string"},
                "relationship_type": {"type": "string"},
                "search": {"type": "string"},
                "limit": {"type": "integer", "minimum": 1, "maximum": 500, "default": 120},
                "offset": {"type": "integer", "minimum": 0, "maximum": 100000, "default": 0},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "get_context_metrics",
        "description": "Return indexing and retrieval telemetry metrics.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "get_task_history",
        "description": "List recent task retrieval records from local telemetry.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "minimum": 1, "maximum": 200, "default": 20},
                "offset": {"type": "integer", "minimum": 0, "maximum": 100000, "default": 0},
            },
            "additionalProperties": False,
        },
    },
)


class GraphLoxProductMCPServer:
    """Zero-dependency STDIO JSON-RPC 2.0 MCP server backed by ``GraphLoxProductService``."""

    def __init__(
        self,
        service: GraphLoxProductService,
        *,
        timeout_seconds: float | None = None,
        tool_profile: str = "full",
    ) -> None:
        if tool_profile not in VALID_TOOL_PROFILES:
            raise ValueError(
                f"Unsupported tool_profile {tool_profile!r}; expected one of {VALID_TOOL_PROFILES}."
            )
        self._service = service
        self._tool_profile = tool_profile
        self._timeout = float(
            timeout_seconds if timeout_seconds is not None else service.config.mcp_timeout_seconds
        )
        self._write_lock = threading.Lock()
        _configure_stderr_logging(service.config.logging_level)

    def resolved_tool_profile(self) -> str:
        """Resolve ``'adaptive'`` to a concrete profile ('minimal' or 'compact') from repo size."""
        if self._tool_profile != "adaptive":
            return self._tool_profile
        from graphlox.studio_product.adaptive_strategy import AdaptiveRetrievalOverheadEstimator

        repo_prof = self._service.get_repo_profile()
        return AdaptiveRetrievalOverheadEstimator().recommend_default_mcp_profile(repo_prof)

    def get_tool_definitions(self) -> list[dict[str, Any]]:
        return get_tool_definitions_for_profile(self.resolved_tool_profile())

    @property
    def service(self) -> GraphLoxProductService:
        return self._service

    def list_tools(self) -> list[dict[str, Any]]:
        return [dict(t) for t in self.get_tool_definitions()]

    def _dispatch_tool(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(args, dict):
            raise ValueError("Tool arguments must be a JSON object.")
        schema_map = {t["name"]: t["inputSchema"] for t in TOOL_DEFINITIONS}
        if name not in schema_map:
            raise KeyError(f"Unknown tool: {name!r}")
        schema = schema_map[name]
        if schema.get("additionalProperties") is False:
            allowed = set((schema.get("properties") or {}).keys())
            unknown = sorted(set(args.keys()) - allowed)
            if unknown:
                raise ValueError(f"Unexpected argument(s) for tool '{name}': {', '.join(unknown)}")
        root = self._service.repo_root

        if name == "index_repository":
            force_full = args.get("force_full", False)
            if not isinstance(force_full, bool):
                raise ValueError("Parameter 'force_full' must be a boolean.")
            return self._service.index_repository(force_full=force_full)

        if name == "get_repository_summary":
            return self._service.get_repository_summary()

        if name == "search_code_graph":
            query = _validate_str(args.get("query"), "query", required=True, max_len=500)
            fp = _validate_rel_path(_validate_str(args.get("file_path"), "file_path", max_len=400), root)
            et = _validate_str(args.get("entity_type"), "entity_type", max_len=80)
            limit = _validate_int(args.get("limit"), "limit", default=20, minimum=1, maximum=100)
            return self._service.search_code_graph(query or "", file_path=fp, entity_type=et, limit=limit)

        if name == "get_symbol_details":
            sym = _validate_str(args.get("symbol_id"), "symbol_id", required=True, max_len=500)
            inc_src = args.get("include_source", True)
            if not isinstance(inc_src, bool):
                raise ValueError("Parameter 'include_source' must be a boolean.")
            max_lines = _validate_int(args.get("max_source_lines"), "max_source_lines", default=120, minimum=10, maximum=400)
            return self._service.get_symbol_details(sym or "", include_source=inc_src, max_source_lines=max_lines)

        if name == "get_dependencies":
            target = _validate_str(args.get("symbol_or_file"), "symbol_or_file", required=True, max_len=500)
            if target and ("/" in target or "\\" in target):
                _validate_rel_path(target, root)
            depth = _validate_int(args.get("max_depth"), "max_depth", default=2, minimum=1, maximum=4)
            return self._service.get_dependencies(target or "", max_depth=depth)

        if name == "get_task_context":
            task_desc = _validate_str(args.get("task_description"), "task_description", required=True, max_len=16_000)
            budget_raw = args.get("token_budget")
            budget = (
                _validate_int(
                    budget_raw,
                    "token_budget",
                    default=self._service.config.default_context_budget,
                    minimum=100,
                    maximum=self._service.config.max_context_budget,
                )
                if budget_raw is not None
                else None
            )
            eng = _validate_str(args.get("engine"), "engine", max_len=40)
            if eng is not None and eng not in ("repo_intel", "hybrid_v27", "adco_v1_1", "adco_v1_2_1"):
                raise ValueError(f"Unsupported engine override: {eng!r}")
            mode = _validate_str(args.get("mode"), "mode", max_len=20)
            if mode is not None and mode not in ("adaptive", "minimal", "balanced", "deep"):
                raise ValueError(f"Unsupported optimization mode: {mode!r}")
            if mode is not None and eng is None:
                return self._service.get_adaptive_task_context(
                    task_desc or "",
                    mode=mode,
                    token_budget=budget,
                )
            return self._service.get_task_context(
                task_desc or "",
                token_budget=budget,
                engine_override=eng,
                source="mcp",
            )

        if name == "get_related_files":
            target = _validate_str(args.get("file_or_symbol"), "file_or_symbol", required=True, max_len=500)
            if target and ("/" in target or "\\" in target):
                _validate_rel_path(target, root)
            limit = _validate_int(args.get("limit"), "limit", default=25, minimum=1, maximum=100)
            return self._service.get_related_files(target or "", limit=limit)

        if name == "get_graph_data":
            level = _validate_str(args.get("level"), "level", max_len=20) or "module"
            if level not in ("module", "file", "symbol"):
                raise ValueError("Parameter 'level' must be 'module', 'file', or 'symbol'.")
            mod = _validate_rel_path(_validate_str(args.get("module"), "module", max_len=300), root)
            et = _validate_str(args.get("entity_type"), "entity_type", max_len=80)
            rt = _validate_str(args.get("relationship_type"), "relationship_type", max_len=80)
            search = _validate_str(args.get("search"), "search", max_len=200)
            limit = _validate_int(args.get("limit"), "limit", default=120, minimum=1, maximum=500)
            offset = _validate_int(args.get("offset"), "offset", default=0, minimum=0, maximum=100_000)
            return self._service.get_graph_data(
                level=level,
                module=mod,
                entity_type=et,
                relationship_type=rt,
                search=search,
                limit=limit,
                offset=offset,
            )

        if name == "get_context_metrics":
            return self._service.get_context_metrics()

        if name == "get_task_history":
            limit = _validate_int(args.get("limit"), "limit", default=20, minimum=1, maximum=200)
            offset = _validate_int(args.get("offset"), "offset", default=0, minimum=0, maximum=100_000)
            return self._service.get_task_history(limit=limit, offset=offset)

        raise KeyError(f"Unknown tool: {name!r}")

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        """Execute a named MCP tool with timeout enforcement, validation, and secret scrubbing."""
        t0 = time.perf_counter()
        args = arguments if arguments is not None else {}
        ex = ThreadPoolExecutor(max_workers=1)
        try:
            fut = ex.submit(self._dispatch_tool, name, args)
            # Indexing a large repository gets a generous timeout floor.
            eff_timeout = max(self._timeout, 180.0) if name == "index_repository" else self._timeout
            raw_res = fut.result(timeout=eff_timeout)
            ex.shutdown(wait=False)
            scrubbed = _scrub_obj(raw_res)
            # Operational failure status (e.g. unindexed repo on get_task_context) marks isError=True.
            is_err = isinstance(scrubbed, dict) and scrubbed.get("status") == "failed"
            logger.debug("tool=%s is_error=%s duration_ms=%.2f", name, is_err, (time.perf_counter() - t0) * 1000.0)
            return {
                "content": [{"type": "text", "text": _format_compact_mcp_text(name, scrubbed)}],
                "structuredContent": scrubbed,
                "isError": is_err,
            }
        except FuturesTimeoutError:
            ex.shutdown(wait=False, cancel_futures=True)
            msg = f"Tool '{name}' timed out after {self._timeout:.1f}s."
            logger.warning(msg)
            return {
                "content": [{"type": "text", "text": json.dumps({"error": msg, "code": "timeout"})}],
                "isError": True,
            }
        except KeyError as exc:
            ex.shutdown(wait=False)
            msg = str(exc)
            logger.warning("Unknown tool requested: %s", msg)
            return {
                "content": [{"type": "text", "text": json.dumps({"error": msg, "code": "unknown_tool"})}],
                "isError": True,
            }
        except (ValueError, FileNotFoundError) as exc:
            ex.shutdown(wait=False)
            msg = redact_secrets(str(exc))
            logger.warning("Tool '%s' validation error: %s", name, msg)
            return {
                "content": [{"type": "text", "text": json.dumps({"error": msg, "code": "invalid_input"})}],
                "isError": True,
            }
        except Exception as exc:  # noqa: BLE001
            ex.shutdown(wait=False)
            msg = redact_secrets(f"{type(exc).__name__}: {exc}")
            logger.error("Tool '%s' execution error: %s", name, msg)
            return {
                "content": [{"type": "text", "text": json.dumps({"error": msg, "code": "internal_error"})}],
                "isError": True,
            }

    def handle_request(self, message: dict[str, Any]) -> dict[str, Any] | None:
        """Handle a single JSON-RPC 2.0 request object; return ``None`` for notifications."""
        if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
            return {
                "jsonrpc": "2.0",
                "id": message.get("id") if isinstance(message, dict) else None,
                "error": {"code": -32600, "message": "Invalid JSON-RPC 2.0 request."},
            }
        method = message.get("method")
        req_id = message.get("id")
        params = message.get("params") or {}
        if not isinstance(method, str):
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32600, "message": "Missing or invalid method name."},
            }

        # Notifications have no 'id' field and receive no response.
        if req_id is None and method.startswith("notifications/"):
            return None

        if method == "initialize":
            client_proto = params.get("protocolVersion") if isinstance(params, dict) else None
            negotiated = (
                client_proto
                if isinstance(client_proto, str) and client_proto in SUPPORTED_MCP_VERSIONS
                else MCP_PROTOCOL_VERSION
            )
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": negotiated,
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {"name": SERVER_NAME, "version": PRODUCT_VERSION},
                },
            }

        if method == "ping":
            return {"jsonrpc": "2.0", "id": req_id, "result": {}}

        if method == "tools/list":
            return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": self.list_tools()}}

        if method == "tools/call":
            if not isinstance(params, dict) or not isinstance(params.get("name"), str):
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32602, "message": "Invalid tools/call params: expected object with 'name'."},
                }
            res = self.call_tool(params["name"], params.get("arguments"))
            return {"jsonrpc": "2.0", "id": req_id, "result": res}

        if method == "resources/list":
            return {"jsonrpc": "2.0", "id": req_id, "result": {"resources": []}}

        if method == "prompts/list":
            return {"jsonrpc": "2.0", "id": req_id, "result": {"prompts": []}}

        if req_id is None:
            return None

        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }

    def serve_stdio(
        self,
        *,
        stdin: TextIO | None = None,
        stdout: TextIO | None = None,
    ) -> None:
        """Run the newline-delimited JSON-RPC 2.0 STDIO loop until EOF."""
        in_stream = stdin if stdin is not None else sys.stdin
        out_stream = stdout if stdout is not None else sys.stdout
        logger.info("Starting GraphLox MCP STDIO server for repo=%s", self._service.repo_root)
        for line in in_stream:
            stripped = line.strip()
            if not stripped:
                continue
            try:
                msg = json.loads(stripped)
            except json.JSONDecodeError as exc:
                self._emit(
                    out_stream,
                    {
                        "jsonrpc": "2.0",
                        "id": None,
                        "error": {"code": -32700, "message": f"Parse error: {exc}"},
                    },
                )
                continue
            resp = self.handle_request(msg)
            if resp is not None:
                self._emit(out_stream, resp)
        logger.info("GraphLox MCP STDIO server exiting cleanly (EOF).")

    def _emit(self, out_stream: TextIO, payload: dict[str, Any]) -> None:
        with self._write_lock:
            out_stream.write(json.dumps(payload, separators=(",", ":")) + "\n")
            out_stream.flush()


def build_official_mcp_app(service: GraphLoxProductService) -> Any:
    """Optional adapter wrapping ``GraphLoxProductService`` with the official ``mcp`` Python SDK.

    Requires ``pip install "graphlox[product]"``.
    """
    try:
        from mcp.server.fastmcp import FastMCP  # type: ignore[import-not-found]
    except ImportError as exc:
        raise ImportError(
            "Optional package 'mcp' is not installed. Run `pip install \"graphlox[product]\"` "
            "or use the built-in zero-dependency STDIO server via `graphlox mcp`."
        ) from exc

    app = FastMCP(SERVER_NAME)
    adapter = GraphLoxProductMCPServer(service)

    def _register(fn: Callable[..., dict[str, Any]], tool_name: str, desc: str) -> None:
        fn.__name__ = tool_name
        fn.__doc__ = desc
        app.tool(name=tool_name, description=desc)(fn)

    _register(lambda force_full=False: adapter._dispatch_tool("index_repository", {"force_full": force_full}), "index_repository", TOOL_DEFINITIONS[0]["description"])
    _register(lambda: adapter._dispatch_tool("get_repository_summary", {}), "get_repository_summary", TOOL_DEFINITIONS[1]["description"])
    _register(lambda query, file_path=None, entity_type=None, limit=20: adapter._dispatch_tool("search_code_graph", {"query": query, "file_path": file_path, "entity_type": entity_type, "limit": limit}), "search_code_graph", TOOL_DEFINITIONS[2]["description"])
    _register(lambda symbol_id, include_source=True, max_source_lines=120: adapter._dispatch_tool("get_symbol_details", {"symbol_id": symbol_id, "include_source": include_source, "max_source_lines": max_source_lines}), "get_symbol_details", TOOL_DEFINITIONS[3]["description"])
    _register(lambda symbol_or_file, max_depth=2: adapter._dispatch_tool("get_dependencies", {"symbol_or_file": symbol_or_file, "max_depth": max_depth}), "get_dependencies", TOOL_DEFINITIONS[4]["description"])
    _register(lambda task_description, token_budget=None, engine=None: adapter._dispatch_tool("get_task_context", {"task_description": task_description, "token_budget": token_budget, "engine": engine}), "get_task_context", TOOL_DEFINITIONS[5]["description"])
    _register(lambda file_or_symbol, limit=25: adapter._dispatch_tool("get_related_files", {"file_or_symbol": file_or_symbol, "limit": limit}), "get_related_files", TOOL_DEFINITIONS[6]["description"])
    _register(lambda level="module", module=None, entity_type=None, relationship_type=None, search=None, limit=120, offset=0: adapter._dispatch_tool("get_graph_data", {"level": level, "module": module, "entity_type": entity_type, "relationship_type": relationship_type, "search": search, "limit": limit, "offset": offset}), "get_graph_data", TOOL_DEFINITIONS[7]["description"])
    _register(lambda: adapter._dispatch_tool("get_context_metrics", {}), "get_context_metrics", TOOL_DEFINITIONS[8]["description"])
    _register(lambda limit=20, offset=0: adapter._dispatch_tool("get_task_history", {"limit": limit, "offset": offset}), "get_task_history", TOOL_DEFINITIONS[9]["description"])
    return app
