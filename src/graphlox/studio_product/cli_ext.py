"""Developer CLI command handlers for GraphLox Product Layer.

Implements: ``status``, ``mcp``, ``open``, ``doctor``, plus product-mode helpers
for ``init``, ``index``, and ``inspect`` without breaking existing ADCO CLI contracts.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from graphlox.studio_product.config import DEFAULT_API_HOST, DEFAULT_API_PORT
from graphlox.studio_product.local_api import serve_local_api
from graphlox.studio_product.mcp_server import VALID_TOOL_PROFILES, GraphLoxProductMCPServer
from graphlox.studio_product.service import GraphLoxProductService


def register_product_subcommands(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register ``status``, ``mcp``, ``open``, and ``doctor`` subcommands."""
    p_status = sub.add_parser("status", help="Show repository indexing, graph, and telemetry status")
    p_status.add_argument("--root", default=".", help="Repository root directory (default: .)")
    p_status.add_argument("--format", choices=("markdown", "json"), default="markdown")

    p_mcp = sub.add_parser("mcp", help="Start the GraphLox STDIO MCP server (supports full, compact, minimal, adaptive profiles)")
    p_mcp.add_argument("--root", default=".", help="Repository root directory (default: .)")
    p_mcp.add_argument("--timeout", type=float, default=None, help="Per-tool timeout in seconds")
    p_mcp.add_argument(
        "--tool-profile",
        choices=VALID_TOOL_PROFILES,
        default=None,
        help="MCP tool profile to advertise (default: full, or GRAPHLOX_MCP_TOOL_PROFILE env var)",
    )

    p_open = sub.add_parser("open", help="Start the localhost-only Local API and GraphLox Studio UI")
    p_open.add_argument("--root", default=".", help="Repository root directory (default: .)")
    p_open.add_argument("--host", default=DEFAULT_API_HOST, help="Localhost bind address (default: 127.0.0.1)")
    p_open.add_argument("--port", type=int, default=DEFAULT_API_PORT, help=f"Port (default: {DEFAULT_API_PORT})")
    p_open.add_argument("--no-browser", action="store_true", help="Do not open a browser window automatically")
    p_open.add_argument("--auto-index", action="store_true", help="Automatically index the repository if unindexed")

    p_doc = sub.add_parser("doctor", help="Check Python, dependencies, config, databases, MCP, and API readiness")
    p_doc.add_argument("--root", default=".", help="Repository root directory (default: .)")
    p_doc.add_argument("--format", choices=("markdown", "json"), default="markdown")


def handle_product_command(args: argparse.Namespace) -> int:
    """Dispatch ``status``, ``mcp``, ``open``, or ``doctor``."""
    cmd = str(args.command)
    svc = GraphLoxProductService(Path(args.root))

    if cmd == "status":
        summary = svc.get_repository_summary()
        metrics = svc.get_context_metrics()
        payload = {"repository": summary, "metrics": metrics}
        if args.format == "json":
            print(json.dumps(payload, indent=2, sort_keys=True))
        else:
            print(f"# GraphLox Status — `{summary['name']}`")
            print(f"- Root: `{summary['root_path']}`")
            print(f"- Indexed: `{summary['status']}`")
            print(f"- Files: {summary['files_indexed']} | Symbols: {summary['symbols_count']} | Edges: {summary['relationships_count']}")
            print(f"- Last indexed: {summary['last_indexed_at_utc'] or 'Never'}")
            print(f"- Retrieval engine: `{summary['retrieval_engine']}` (budget={summary['default_context_budget']})")
            ret = metrics["retrieval"]
            print(f"- Telemetry retrievals: {ret['retrieval_count']} (avg latency: {ret['avg_latency_ms']} ms)")
            print(f"- Ground-truth quality: Not measured")
        return 0

    if cmd == "mcp":
        profile = getattr(args, "tool_profile", None) or os.environ.get("GRAPHLOX_MCP_TOOL_PROFILE") or "full"
        if profile not in VALID_TOOL_PROFILES:
            print(
                f"Error: invalid tool profile {profile!r}; expected one of {', '.join(VALID_TOOL_PROFILES)}.",
                file=sys.stderr,
            )
            return 2
        srv = GraphLoxProductMCPServer(svc, timeout_seconds=args.timeout, tool_profile=profile)
        srv.serve_stdio()
        return 0

    if cmd == "open":
        serve_local_api(
            svc,
            host=str(args.host),
            port=int(args.port),
            open_browser=not bool(args.no_browser),
            auto_index=bool(getattr(args, "auto_index", False)),
        )
        return 0

    if cmd == "doctor":
        rep = svc.doctor()
        if args.format == "json":
            print(json.dumps(rep, indent=2, sort_keys=True))
        else:
            status_word = "HEALTHY" if rep["healthy"] else "ISSUES FOUND"
            print(f"# GraphLox Doctor — {status_word} (v{rep['version']})")
            print(f"- Repository: `{rep['repository_root']}`")
            for chk in rep["checks"]:
                print(f"- [{chk['status'].upper()}] {chk['name']}: {chk['detail']}")
                if chk.get("remediation"):
                    print(f"    -> Remediation: {chk['remediation']}")
        return 0 if rep["healthy"] else 1

    print(f"Error: unknown product command {cmd!r}", file=sys.stderr)
    return 2
