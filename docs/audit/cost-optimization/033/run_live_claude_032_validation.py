#!/usr/bin/env python3
"""GraphLox 0.3.2 — Controlled 3-Arm Live Claude API Validation Harness & Preflight Calculator.

FAIL-CLOSED SAFETY GUARANTEES (PHASE 033.1):
- `LIVE_EXECUTION_LOCKED = True`: live execution remains locked until explicit future user approval.
- Default mode is `--preflight-only` (ZERO API calls, ZERO spend, ZERO API key access).
- Live execution requires ALL of: lock lifted, `--execute`, `--i-approve-paid-api-spend`, and explicit `--budget-cap <USD>`.
- Thread-safe `ThreadSafeBudgetLedger` with pre-call worst-case reservation, idempotent `request_id` deduplication,
  persistent JSONL recovery across restarts, charged-error accounting, and strict malformed-usage rejection.
- Three strictly controlled arms:
    * A_baseline: standard repo tools only, cache_control OFF
    * B_graphlox_032: standard repo tools + GraphLox 0.3.2 compact MCP (5 tools), cache_control OFF
    * C_graphlox_032_cached: identical to B + Anthropic ephemeral `cache_control` breakpoints
- Zero automatic retries; full transcript capture; explicit incomplete-task & zero-MCP attribution flags.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import requests

GRAPHLX_ROOT = Path("/Users/asifrec/Desktop/graphlox")
if str(GRAPHLX_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(GRAPHLX_ROOT / "src"))

from graphlox.optimization.tokenizer import TiktokenTokenizer
from graphlox.studio_product.mcp_server import GraphLoxProductMCPServer
from graphlox.studio_product.service import GraphLoxProductService

# MANDATORY LIVE EXECUTION LOCK — must remain True during Phase 033.1 no-spend audit!
LIVE_EXECUTION_LOCKED = True

SNAPSHOT_DIR = Path(
    "/Users/asifrec/.gemini/antigravity/brain/de7bc49b-7855-47d9-81cb-bae5dd927150/scratch/django_snapshot_ab"
)
PREFLIGHT_DIR = GRAPHLX_ROOT / "docs/audit/cost-optimization/033"
PRICING_CONFIG_PATH = PREFLIGHT_DIR / "pricing_config.json"
TASK_MANIFEST_PATH = PREFLIGHT_DIR / "task_manifest.json"
EXPERIMENT_CONFIG_PATH = PREFLIGHT_DIR / "experiment_config.json"

ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_VERSION = "2023-06-01"

VALID_ARMS = ("A_baseline", "B_graphlox_032", "C_graphlox_032_cached")

SYSTEM_PROMPT_BASE = (
    "You are a senior software engineer analyzing an isolated Django repository snapshot. "
    "You are strictly read-only: do NOT modify any files. "
    "Use your tools efficiently to gather exact source evidence (file paths, classes, "
    "functions/methods, cross-module call chains, and relevant tests). "
    "Once you have grounded evidence, stop calling tools and provide a concise, structured "
    "technical answer citing exact repository-relative file paths and symbol names. "
    "Do not make unsupported claims."
)

SYSTEM_PROMPT_GRAPHLOX_ADDON = (
    " You have GraphLox 0.3.2 MCP tools (`graphlox_get_task_context`, `graphlox_search_code_graph`, "
    "`graphlox_get_dependencies`, `graphlox_get_symbol_details`, `graphlox_get_related_files`). "
    "Start with `graphlox_get_task_context` (mode='adaptive') to get compact, dependency-aware "
    "context before issuing extra file reads."
)

BASELINE_TOOLS: list[dict[str, Any]] = [
    {
        "name": "list_directory",
        "description": "List files and subdirectories at a relative path.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "max_entries": {"type": "integer"},
            },
            "required": ["path"],
        },
    },
    {
        "name": "search_files",
        "description": "Search repository source files for a literal or regex pattern.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "path_prefix": {"type": "string"},
                "max_results": {"type": "integer"},
            },
            "required": ["query"],
        },
    },
    {
        "name": "read_file",
        "description": "Read a bounded line range of a repository file (max 200 lines).",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "start_line": {"type": "integer"},
                "end_line": {"type": "integer"},
            },
            "required": ["path"],
        },
    },
]

GRAPHLOX_MCP_TOOL_MAP = {
    "graphlox_get_task_context": "get_task_context",
    "graphlox_search_code_graph": "search_code_graph",
    "graphlox_get_dependencies": "get_dependencies",
    "graphlox_get_symbol_details": "get_symbol_details",
    "graphlox_get_related_files": "get_related_files",
}


class BudgetExceededError(RuntimeError):
    """Raised before sending a request when projected cost could exceed the operating or hard cap."""


class MalformedUsageError(RuntimeError):
    """Raised when provider response omits or corrupts mandatory usage telemetry fields."""


class ProviderHTTPError(RuntimeError):
    """Raised on non-200 provider responses (no automatic retries)."""


def build_compact_mcp_tools(mcp: GraphLoxProductMCPServer) -> list[dict[str, Any]]:
    """Build Anthropic tool schemas directly from the live GraphLox 0.3.2 compact MCP server."""
    reverse_map = {v: k for k, v in GRAPHLOX_MCP_TOOL_MAP.items()}
    out: list[dict[str, Any]] = []
    for t in mcp.list_tools():
        prefixed = reverse_map.get(t["name"])
        if prefixed:
            out.append(
                {
                    "name": prefixed,
                    "description": t["description"],
                    "input_schema": t["inputSchema"],
                }
            )
    return out


def calculate_exact_cost_usd(usage: dict[str, Any], model_pricing: dict[str, Any]) -> float:
    """Compute exact USD cost from provider-reported usage fields (never fabricates missing fields)."""
    if not isinstance(usage, dict):
        raise MalformedUsageError("Provider usage payload is not a JSON object.")
    for req_key in ("input_tokens", "output_tokens"):
        val = usage.get(req_key)
        if val is None or isinstance(val, bool) or not isinstance(val, int) or val < 0:
            raise MalformedUsageError(f"Missing or malformed mandatory usage field: {req_key!r}={val!r}")
    cw = usage.get("cache_creation_input_tokens", 0)
    cr = usage.get("cache_read_input_tokens", 0)
    for k, v in (("cache_creation_input_tokens", cw), ("cache_read_input_tokens", cr)):
        if isinstance(v, bool) or not isinstance(v, int) or v < 0:
            raise MalformedUsageError(f"Malformed cache usage field: {k!r}={v!r}")

    cost = (
        (usage["input_tokens"] / 1_000_000.0) * float(model_pricing["input_per_1m"])
        + (usage["output_tokens"] / 1_000_000.0) * float(model_pricing["output_per_1m"])
        + (cw / 1_000_000.0) * float(model_pricing["cache_creation_per_1m"])
        + (cr / 1_000_000.0) * float(model_pricing["cache_read_per_1m"])
    )
    return round(cost, 8)


class ThreadSafeBudgetLedger:
    """Persistent, crash-recoverable, thread-safe spending guard with idempotent request_id dedup."""

    def __init__(
        self,
        ledger_path: Path,
        *,
        hard_cap_usd: float,
        operating_cap_usd: float | None = None,
    ) -> None:
        if hard_cap_usd <= 0:
            raise ValueError("hard_cap_usd must be > 0.")
        self._path = ledger_path
        self._hard_cap = float(hard_cap_usd)
        reserve = round(min(0.30, self._hard_cap * 0.15), 2)
        self._op_cap = float(operating_cap_usd) if operating_cap_usd is not None else round(self._hard_cap - reserve, 4)
        if self._op_cap <= 0 or self._op_cap > self._hard_cap:
            raise ValueError(f"Invalid operating_cap_usd={self._op_cap} for hard_cap_usd={self._hard_cap}")
        self._lock = threading.RLock()
        self._spent_usd = 0.0
        self._reserved_usd = 0.0
        self._seen_request_ids: set[str] = set()
        self._load_existing()

    def _load_existing(self) -> None:
        if not self._path.is_file():
            return
        for raw in self._path.read_text(encoding="utf-8").splitlines():
            if not raw.strip():
                continue
            rec = json.loads(raw)
            rid = rec.get("request_id")
            if rid:
                if rid in self._seen_request_ids:
                    continue
                self._seen_request_ids.add(str(rid))
            self._spent_usd = round(self._spent_usd + float(rec.get("actual_cost_usd") or 0.0), 8)

    @property
    def spent_usd(self) -> float:
        with self._lock:
            return round(self._spent_usd, 8)

    @property
    def reserved_usd(self) -> float:
        with self._lock:
            return round(self._reserved_usd, 8)

    @property
    def operating_cap_usd(self) -> float:
        return self._op_cap

    @property
    def hard_cap_usd(self) -> float:
        return self._hard_cap

    def reserve(self, projected_worst_case_usd: float) -> float:
        """Atomically reserve worst-case projected spend; raises BudgetExceededError if unsafe."""
        proj = max(0.0, float(projected_worst_case_usd))
        with self._lock:
            if self._spent_usd + self._reserved_usd + proj > self._op_cap:
                raise BudgetExceededError(
                    f"BUDGET_GUARD_STOP: spent=${self._spent_usd:.6f} + reserved=${self._reserved_usd:.6f} "
                    f"+ projected=${proj:.6f} exceeds operating_cap=${self._op_cap:.2f} (hard=${self._hard_cap:.2f})"
                )
            if self._spent_usd + self._reserved_usd + proj > self._hard_cap:
                raise BudgetExceededError(
                    f"HARD_CAP_STOP: projected total exceeds hard_cap=${self._hard_cap:.2f}"
                )
            self._reserved_usd = round(self._reserved_usd + proj, 8)
            return proj

    def settle(self, reserved_amount: float, record: dict[str, Any]) -> dict[str, Any]:
        """Release reservation, deduplicate request_id, persist JSONL record, and update cumulative spend."""
        with self._lock:
            self._reserved_usd = round(max(0.0, self._reserved_usd - float(reserved_amount)), 8)
            rid = record.get("request_id")
            if rid and str(rid) in self._seen_request_ids:
                out = dict(record)
                out["duplicate_request_id_ignored"] = True
                out["cumulative_spend_usd"] = round(self._spent_usd, 8)
                return out
            if rid:
                self._seen_request_ids.add(str(rid))
            cost = float(record.get("actual_cost_usd") or 0.0)
            self._spent_usd = round(self._spent_usd + cost, 8)
            out = dict(record)
            out["cumulative_spend_usd"] = self._spent_usd
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with self._path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(out, sort_keys=True) + "\n")
                fh.flush()
            return out


def _safe_resolve_in_snapshot(snapshot_dir: Path, rel: str) -> Path:
    clean = (rel or "").strip().lstrip("/")
    p = (snapshot_dir / clean).resolve()
    if not str(p).startswith(str(snapshot_dir.resolve())):
        raise ValueError("Path escapes repository snapshot")
    return p


def exec_baseline_tool(snapshot_dir: Path, name: str, args: dict[str, Any]) -> str:
    if name == "list_directory":
        p = _safe_resolve_in_snapshot(snapshot_dir, str(args.get("path", "")))
        if not p.is_dir():
            return json.dumps({"error": f"Not a directory: {args.get('path')}"})
        limit = min(max(int(args.get("max_entries") or 80), 1), 150)
        entries = sorted(x.name + ("/" if x.is_dir() else "") for x in p.iterdir() if not x.name.startswith("."))
        return json.dumps({"path": args.get("path", ""), "total": len(entries), "entries": entries[:limit]})
    if name == "search_files":
        q = str(args.get("query") or "").strip()
        if not q:
            return json.dumps({"error": "Empty query"})
        prefix = str(args.get("path_prefix") or "").strip()
        base = _safe_resolve_in_snapshot(snapshot_dir, prefix) if prefix else snapshot_dir
        limit = min(max(int(args.get("max_results") or 25), 1), 40)
        try:
            rx = re.compile(q, re.IGNORECASE)
        except re.error:
            rx = re.compile(re.escape(q), re.IGNORECASE)
        matches = []
        root_res = snapshot_dir.resolve()
        for f in sorted(base.rglob("*")):
            if not f.is_file() or f.suffix.lower() not in (".py", ".js", ".html", ".txt", ".rst", ".md"):
                continue
            try:
                lines = f.read_text(encoding="utf-8", errors="ignore").splitlines()
            except OSError:
                continue
            for idx, ln in enumerate(lines, 1):
                if rx.search(ln):
                    matches.append(f"{f.resolve().relative_to(root_res).as_posix()}:{idx}: {ln.strip()[:140]}")
                    if len(matches) >= limit:
                        break
            if len(matches) >= limit:
                break
        return json.dumps({"query": q, "count": len(matches), "matches": matches})
    if name == "read_file":
        p = _safe_resolve_in_snapshot(snapshot_dir, str(args.get("path") or ""))
        if not p.is_file():
            return json.dumps({"error": f"File not found: {args.get('path')}"})
        start = max(1, int(args.get("start_line") or 1))
        end = min(start + 199, max(start, int(args.get("end_line") or (start + 149))))
        lines = p.read_text(encoding="utf-8", errors="ignore").splitlines()
        chunk = [f"{i}: {lines[i-1]}" for i in range(start, min(end, len(lines)) + 1)]
        return json.dumps(
            {
                "path": args.get("path"),
                "total_lines": len(lines),
                "shown": f"{start}-{min(end, len(lines))}",
                "content": "\n".join(chunk),
            }
        )
    return json.dumps({"error": f"Unknown tool: {name}"})


def exec_mcp_tool(
    mcp: GraphLoxProductMCPServer,
    req_id: int,
    tool_name: str,
    args: dict[str, Any],
) -> tuple[str, dict[str, Any]]:
    real_name = GRAPHLOX_MCP_TOOL_MAP[tool_name]
    call_args = dict(args)
    if real_name == "get_task_context" and "mode" not in call_args:
        call_args["mode"] = "adaptive"
    t0 = time.perf_counter()
    resp = mcp.handle_request(
        {
            "jsonrpc": "2.0",
            "id": req_id,
            "method": "tools/call",
            "params": {"name": real_name, "arguments": call_args},
        }
    )
    dt_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    result = (resp or {}).get("result") or {}
    is_err = bool(result.get("isError"))
    text_blocks = result.get("content") or []
    raw_text = text_blocks[0].get("text", "") if text_blocks else json.dumps(result)
    trace = {
        "mcp_tool": real_name,
        "arguments": call_args,
        "is_error": is_err,
        "latency_ms": dt_ms,
        "response_chars": len(raw_text),
    }
    return raw_text, trace


def _build_arm_request_payload(
    *,
    arm: str,
    model: str,
    messages: list[dict[str, Any]],
    mcp: GraphLoxProductMCPServer | None,
    max_tokens: int,
) -> dict[str, Any]:
    """Build Anthropic Messages API payload with strict B vs C parity (only `cache_control` differs)."""
    if arm not in VALID_ARMS:
        raise ValueError(f"Unsupported arm: {arm!r}")

    caching = arm == "C_graphlox_032_cached"
    uses_mcp = arm in ("B_graphlox_032", "C_graphlox_032_cached")
    sys_text = SYSTEM_PROMPT_BASE + (SYSTEM_PROMPT_GRAPHLOX_ADDON if uses_mcp else "")

    tools: list[dict[str, Any]] = [dict(t) for t in BASELINE_TOOLS]
    if uses_mcp:
        if mcp is None:
            raise RuntimeError(f"MCP server required for arm {arm}")
        tools.extend(build_compact_mcp_tools(mcp))

    if caching:
        system_payload: Any = [{"type": "text", "text": sys_text, "cache_control": {"type": "ephemeral"}}]
        if tools:
            tools[-1] = {**tools[-1], "cache_control": {"type": "ephemeral"}}
    else:
        system_payload = sys_text

    return {
        "model": model,
        "max_tokens": max_tokens,
        "system": system_payload,
        "messages": messages,
        "tools": tools,
    }


def call_provider_guarded(
    *,
    api_key: str,
    ledger: ThreadSafeBudgetLedger,
    model_pricing: dict[str, Any],
    payload: dict[str, Any],
    task_id: str,
    arm: str,
    turn: int,
    http_post: Callable[..., Any] = requests.post,
) -> dict[str, Any]:
    """Execute one guarded API call with atomic worst-case reservation, zero retries, and ledger settlement."""
    tok = TiktokenTokenizer()
    est_in = max(64, tok.count_tokens(json.dumps(payload, ensure_ascii=False)))
    max_out = int(payload["max_tokens"])
    worst_case_usd = (
        (est_in / 1_000_000.0) * float(model_pricing["cache_creation_per_1m"])
        + (max_out / 1_000_000.0) * float(model_pricing["output_per_1m"])
    )
    reserved = ledger.reserve(worst_case_usd)

    headers = {
        "x-api-key": api_key,
        "anthropic-version": ANTHROPIC_VERSION,
        "content-type": "application/json",
    }
    t0 = time.perf_counter()
    try:
        resp = http_post(ANTHROPIC_URL, headers=headers, json=payload, timeout=120)
    except Exception as exc:
        ledger.settle(
            reserved,
            {
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "task_id": task_id,
                "arm": arm,
                "turn": turn,
                "http_status": None,
                "error": f"NETWORK_ERROR: {exc}",
                "actual_cost_usd": 0.0,
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            },
        )
        raise

    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    now_iso = datetime.now(timezone.utc).isoformat()

    if resp.status_code != 200:
        # Check whether the error payload still reported billable usage
        err_cost = 0.0
        err_usage = None
        try:
            body_json = resp.json()
            if isinstance(body_json, dict) and isinstance(body_json.get("usage"), dict):
                err_usage = body_json["usage"]
                err_cost = calculate_exact_cost_usd(err_usage, model_pricing)
        except Exception:
            err_usage = None
        ledger.settle(
            reserved,
            {
                "timestamp_utc": now_iso,
                "task_id": task_id,
                "arm": arm,
                "turn": turn,
                "http_status": resp.status_code,
                "error": str(getattr(resp, "text", ""))[:500],
                "billed_error_usage": err_usage,
                "actual_cost_usd": err_cost,
                "latency_ms": latency_ms,
            },
        )
        raise ProviderHTTPError(f"ANTHROPIC_HTTP_{resp.status_code}: {str(getattr(resp, 'text', ''))[:300]}")

    data = resp.json()
    usage = data.get("usage")
    try:
        cost = calculate_exact_cost_usd(usage, model_pricing)
    except MalformedUsageError as exc:
        ledger.settle(
            reserved,
            {
                "timestamp_utc": now_iso,
                "task_id": task_id,
                "arm": arm,
                "turn": turn,
                "http_status": 200,
                "request_id": data.get("id"),
                "error": f"MALFORMED_USAGE: {exc}",
                "actual_cost_usd": 0.0,
                "usage_malformed": True,
                "latency_ms": latency_ms,
            },
        )
        raise

    rec = ledger.settle(
        reserved,
        {
            "timestamp_utc": now_iso,
            "task_id": task_id,
            "arm": arm,
            "turn": turn,
            "http_status": 200,
            "request_id": data.get("id"),
            "returned_model": data.get("model"),
            "stop_reason": data.get("stop_reason"),
            "input_tokens": int(usage["input_tokens"]),
            "output_tokens": int(usage["output_tokens"]),
            "cache_creation_input_tokens": int(usage.get("cache_creation_input_tokens") or 0),
            "cache_read_input_tokens": int(usage.get("cache_read_input_tokens") or 0),
            "actual_cost_usd": cost,
            "latency_ms": latency_ms,
        },
    )
    return {"response": data, "ledger_record": rec}


def run_three_arm_task(
    *,
    api_key: str,
    snapshot_dir: Path,
    task: dict[str, Any],
    arm: str,
    model: str,
    model_pricing: dict[str, Any],
    ledger: ThreadSafeBudgetLedger,
    mcp: GraphLoxProductMCPServer | None,
    max_turns: int = 7,
    tool_turn_max_tokens: int = 1200,
    final_turn_max_tokens: int = 3000,
    http_post: Callable[..., Any] = requests.post,
) -> dict[str, Any]:
    """Execute one clean single-arm agent run with full transcript capture and strict attribution."""
    messages: list[dict[str, Any]] = [{"role": "user", "content": task["prompt"]}]
    turns_log: list[dict[str, Any]] = []
    tool_calls_log: list[dict[str, Any]] = []
    mcp_calls_log: list[dict[str, Any]] = []
    final_answer = ""
    final_stop_reason = None
    status = "completed"
    error_msg = None
    mcp_req_id = 100
    caching = arm == "C_graphlox_032_cached"
    cache_breakpoint_placed = False

    for turn in range(1, max_turns + 1):
        max_out = final_turn_max_tokens if turn == max_turns else tool_turn_max_tokens
        payload = _build_arm_request_payload(
            arm=arm,
            model=model,
            messages=messages,
            mcp=mcp,
            max_tokens=max_out,
        )
        try:
            res = call_provider_guarded(
                api_key=api_key,
                ledger=ledger,
                model_pricing=model_pricing,
                payload=payload,
                task_id=task["id"],
                arm=arm,
                turn=turn,
                http_post=http_post,
            )
        except Exception as exc:
            status = "stopped_budget_or_error"
            error_msg = str(exc)
            break

        data = res["response"]
        rec = res["ledger_record"]
        turns_log.append(rec)
        final_stop_reason = data.get("stop_reason")
        content_blocks = data.get("content") or []
        messages.append({"role": "assistant", "content": content_blocks})

        tool_uses = [b for b in content_blocks if b.get("type") == "tool_use"]
        text_parts = [b.get("text", "") for b in content_blocks if b.get("type") == "text"]

        if final_stop_reason == "max_tokens":
            final_answer = "\n".join(text_parts).strip()
            status = "incomplete_max_tokens"
            break

        if not tool_uses or final_stop_reason == "end_turn":
            final_answer = "\n".join(text_parts).strip()
            status = "completed" if final_answer else "incomplete_empty_answer"
            break

        tool_results: list[dict[str, Any]] = []
        for tu in tool_uses:
            tname = tu["name"]
            targs = tu.get("input") or {}
            if tname.startswith("graphlox_") and arm in ("B_graphlox_032", "C_graphlox_032_cached") and mcp is not None:
                mcp_req_id += 1
                out_str, mtrace = exec_mcp_tool(mcp, mcp_req_id, tname, targs)
                mcp_calls_log.append({"turn": turn, **mtrace})
                tool_calls_log.append({"turn": turn, "tool": tname, "kind": "mcp", "args": targs, "chars": len(out_str)})
                tr_block: dict[str, Any] = {
                    "type": "tool_result",
                    "tool_use_id": tu["id"],
                    "content": out_str,
                }
                # Arm C: place ephemeral cache breakpoint on the first GraphLox MCP context block
                if caching and not cache_breakpoint_placed:
                    tr_block["cache_control"] = {"type": "ephemeral"}
                    cache_breakpoint_placed = True
                tool_results.append(tr_block)
            else:
                out_str = exec_baseline_tool(snapshot_dir, tname, targs)
                tool_calls_log.append({"turn": turn, "tool": tname, "kind": "baseline", "args": targs, "chars": len(out_str)})
                tool_results.append({"type": "tool_result", "tool_use_id": tu["id"], "content": out_str})

        if turn == max_turns - 1:
            tool_results.append(
                {
                    "type": "text",
                    "text": "Final turn: stop calling tools and provide your complete, concise final answer now.",
                }
            )
        messages.append({"role": "user", "content": tool_results})

    if status == "completed" and not final_answer:
        status = "incomplete_empty_answer"

    cache_read_total = sum(r["cache_read_input_tokens"] for r in turns_log)
    cache_write_total = sum(r["cache_creation_input_tokens"] for r in turns_log)
    mcp_count = len(mcp_calls_log)

    return {
        "task_id": task["id"],
        "arm": arm,
        "status": status,
        "final_stop_reason": final_stop_reason,
        "error": error_msg,
        "graphlox_attributed": bool(arm in ("B_graphlox_032", "C_graphlox_032_cached") and mcp_count > 0),
        "provider_caching_verified": bool(caching and cache_read_total > 0),
        "totals": {
            "requests": len(turns_log),
            "input_tokens": sum(r["input_tokens"] for r in turns_log),
            "output_tokens": sum(r["output_tokens"] for r in turns_log),
            "cache_creation_input_tokens": cache_write_total,
            "cache_read_input_tokens": cache_read_total,
            "total_tokens": sum(r["input_tokens"] + r["output_tokens"] for r in turns_log),
            "actual_cost_usd": round(sum(r["actual_cost_usd"] for r in turns_log), 8),
            "total_tool_calls": len(tool_calls_log),
            "mcp_tool_calls": mcp_count,
            "baseline_tool_calls": len(tool_calls_log) - mcp_count,
        },
        "turns": turns_log,
        "tool_calls": tool_calls_log,
        "mcp_calls": mcp_calls_log,
        "final_answer": final_answer,
        "transcript": messages,
    }


def compute_budget_estimates(pricing: dict[str, Any], model: str, n_tasks: int, max_turns: int) -> dict[str, Any]:
    """Compute expected and worst-case costs across all 3 arms and multiple spending limits."""
    p = pricing["models"][model]
    in_r = p["input_per_1m"] / 1_000_000.0
    out_r = p["output_per_1m"] / 1_000_000.0
    cw_r = p["cache_creation_per_1m"] / 1_000_000.0
    cr_r = p["cache_read_per_1m"] / 1_000_000.0

    arm_a_exp = (85_000 * in_r) + (4_200 * out_r)
    arm_b_exp = (32_000 * in_r) + (3_400 * out_r)
    arm_c_exp = (21_500 * in_r) + (3_000 * cw_r) + (7_500 * cr_r) + (3_400 * out_r)

    arm_a_worst = (180_000 * in_r) + (10_200 * out_r)
    arm_b_worst = (150_000 * in_r) + (10_200 * out_r)
    arm_c_worst = (130_000 * in_r) + (5_000 * cw_r) + (25_000 * cr_r) + (10_200 * out_r)

    per_task_all3_exp = arm_a_exp + arm_b_exp + arm_c_exp
    per_task_all3_worst = arm_a_worst + arm_b_worst + arm_c_worst

    scenarios = []
    for cap in (1.00, 1.50, 2.00, 3.00, 5.00):
        reserve = round(min(0.30, cap * 0.15), 2)
        op_cap = round(cap - reserve, 2)
        max_exp_tasks = int(op_cap // per_task_all3_exp)
        safe_worst_tasks = int(op_cap // per_task_all3_worst)
        scenarios.append(
            {
                "hard_budget_cap_usd": cap,
                "protected_reserve_usd": reserve,
                "operating_cap_usd": op_cap,
                "recommended_tasks_3arm_expected": min(n_tasks, max_exp_tasks),
                "guaranteed_tasks_3arm_worst_case": min(n_tasks, safe_worst_tasks),
                "projected_cost_for_recommended_tasks_usd": round(min(n_tasks, max_exp_tasks) * per_task_all3_exp, 4),
            }
        )

    return {
        "model": model,
        "pricing_snapshot_date": p["snapshot_date"],
        "n_configured_tasks": n_tasks,
        "max_turns": max_turns,
        "per_task_expected_usd": {
            "A_baseline": round(arm_a_exp, 6),
            "B_graphlox_032": round(arm_b_exp, 6),
            "C_graphlox_032_cached": round(arm_c_exp, 6),
            "combined_3_arms": round(per_task_all3_exp, 6),
        },
        "per_task_worst_case_usd": {
            "A_baseline": round(arm_a_worst, 6),
            "B_graphlox_032": round(arm_b_worst, 6),
            "C_graphlox_032_cached": round(arm_c_worst, 6),
            "combined_3_arms": round(per_task_all3_worst, 6),
        },
        "total_configured_tasks_expected_usd": round(n_tasks * per_task_all3_exp, 4),
        "total_configured_tasks_worst_case_usd": round(n_tasks * per_task_all3_worst, 4),
        "spending_limit_scenarios": scenarios,
        "note": "Estimates ONLY. Actual spend depends on live Claude tool behavior and must be bounded by the persistent spend ledger.",
    }


def run_preflight() -> None:
    """Verify snapshot, GraphLox 0.3.2 MCP, pricing config, and print budget projections (0 API calls)."""
    if not SNAPSHOT_DIR.is_dir():
        raise SystemExit(f"PREFLIGHT_FAIL: Snapshot directory missing: {SNAPSHOT_DIR}")
    pricing = json.loads(PRICING_CONFIG_PATH.read_text(encoding="utf-8"))
    cfg = json.loads(EXPERIMENT_CONFIG_PATH.read_text(encoding="utf-8"))
    tasks = json.loads(TASK_MANIFEST_PATH.read_text(encoding="utf-8"))["tasks"]

    missing = [f for t in tasks for f in t["expected_files"] if not (SNAPSHOT_DIR / f).is_file()]
    if missing:
        raise SystemExit(f"PREFLIGHT_FAIL: Missing expected files in snapshot: {missing}")

    svc = GraphLoxProductService(SNAPSHOT_DIR)
    mcp = GraphLoxProductMCPServer(svc, tool_profile="compact")
    init_resp = mcp.handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26"}})
    if "result" not in (init_resp or {}):
        raise SystemExit("PREFLIGHT_FAIL: GraphLox MCP initialize failed.")

    tok = TiktokenTokenizer()
    compact_schema_tokens = tok.count_tokens(json.dumps(mcp.list_tools(), separators=(",", ":"), sort_keys=True))
    estimates = compute_budget_estimates(pricing, cfg["model"], len(tasks), cfg["max_turns"])
    (PREFLIGHT_DIR / "budget_estimates.json").write_text(json.dumps(estimates, indent=2) + "\n", encoding="utf-8")

    print("PREFLIGHT_OK (0 paid API calls executed)")
    print(f"  Live Execution Lock: {LIVE_EXECUTION_LOCKED}")
    print(f"  Snapshot: {SNAPSHOT_DIR} (verified)")
    print(f"  Model: {cfg['model']} (pricing snapshot: {pricing['models'][cfg['model']]['snapshot_date']})")
    print(f"  MCP Compact Tools: {len(mcp.list_tools())} tools ({compact_schema_tokens} tiktoken tokens)")
    print(f"  Configured Tasks: {len(tasks)} ({sum(1 for t in tasks if t['split']=='dev')} dev, {sum(1 for t in tasks if t['split']=='held_out')} held-out)")
    print(f"  Expected 3-Arm Cost ({len(tasks)} tasks): ${estimates['total_configured_tasks_expected_usd']:.4f} (worst-case: ${estimates['total_configured_tasks_worst_case_usd']:.4f})")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="GraphLox 0.3.2 Live Claude Validation Runner")
    ap.add_argument("--preflight-only", action="store_true", default=False, help="Run offline preflight checks (0 API calls).")
    ap.add_argument("--execute", action="store_true", default=False, help="Execute live paid experiment (locked during preflight).")
    ap.add_argument("--i-approve-paid-api-spend", action="store_true", default=False, help="Explicit user approval flag.")
    ap.add_argument("--budget-cap", type=float, default=None, help="Mandatory explicit hard USD budget cap when executing.")
    args = ap.parse_args(argv)

    if args.preflight_only or not args.execute:
        run_preflight()
        return

    if not args.i_approve_paid_api_spend:
        raise SystemExit("ABORT: Live execution requires explicit --i-approve-paid-api-spend flag.")
    if args.budget_cap is None or args.budget_cap <= 0:
        raise SystemExit("ABORT: Live execution requires an explicit positive --budget-cap <USD>.")
    if LIVE_EXECUTION_LOCKED:
        raise SystemExit("ABORT: LIVE_EXECUTION_LOCKED is True. Unlock only after explicit user approval.")
    raise SystemExit("ABORT: Unreachable guard.")


if __name__ == "__main__":
    main()
