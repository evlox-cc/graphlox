"""v2.6 AI Agent Interoperability, Context Contract & 8 Deterministic Workflow Tests.

Verifies:
1. MCP JSON-RPC 2.0 lifecycle (`initialize`, `notifications/initialized`, `ping`, `tools/list`, `tools/call`).
2. End-to-end stdio MCP subprocess (`graphlox repo mcp --root <repo>`).
3. Model-Agnostic Context Contract v2.6.0 fields & strict token-budget compliance.
4. All 8 deterministic real coding-agent workflows (no live LLM calls).
5. CLI workflow (`init`, `index`, `sync`, `status`, `query`, `affected`, `context`).
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from graphlox.cli import main as cli_main
from graphlox.product.mcp_server import ProductMCPServer
from graphlox.product.repo_intel import CONTEXT_CONTRACT_VERSION


def _build_realistic_service_repo(root: Path) -> None:
    (root / "app").mkdir(parents=True, exist_ok=True)
    (root / "tests").mkdir(parents=True, exist_ok=True)
    (root / "app" / "__init__.py").write_text("", encoding="utf-8")
    (root / "app" / "config.py").write_text(
        "MAX_REFUND_DAYS = 30\n"
        "DEFAULT_CURRENCY = 'USD'\n",
        encoding="utf-8",
    )
    (root / "app" / "errors.py").write_text(
        "class RefundPolicyError(ValueError):\n"
        "    pass\n",
        encoding="utf-8",
    )
    (root / "app" / "ledger.py").write_text(
        "from app.config import MAX_REFUND_DAYS\n"
        "from app.errors import RefundPolicyError\n\n"
        "def record_refund(order_id: str, days_elapsed: int) -> bool:\n"
        "    if days_elapsed > MAX_REFUND_DAYS:\n"
        "        raise RefundPolicyError('window expired')\n"
        "    return True\n",
        encoding="utf-8",
    )
    (root / "app" / "service.py").write_text(
        "from app.ledger import record_refund\n\n"
        "def issue_refund(order_id: str, days_elapsed: int) -> bool:\n"
        "    return record_refund(order_id, days_elapsed)\n",
        encoding="utf-8",
    )
    (root / "app" / "api.py").write_text(
        "from app.service import issue_refund\n\n"
        "def post_refund_endpoint(order_id: str, days_elapsed: int) -> dict:\n"
        "    ok = issue_refund(order_id, days_elapsed)\n"
        "    return {'refunded': ok}\n",
        encoding="utf-8",
    )
    (root / "tests" / "test_refund.py").write_text(
        "from app.service import issue_refund\n\n"
        "def test_issue_refund_success():\n"
        "    assert issue_refund('ord_1', 5) is True\n",
        encoding="utf-8",
    )


def test_mcp_protocol_stdio_and_8_agent_workflows(tmp_path: Path) -> None:
    _build_realistic_service_repo(tmp_path)
    srv = ProductMCPServer(tmp_path)

    # Protocol lifecycle
    init_resp = json.loads(srv.handle_jsonrpc(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize"})))
    assert init_resp["result"]["protocolVersion"] == "2024-11-05"
    assert srv.handle_jsonrpc(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"})) == ""
    ping_resp = json.loads(srv.handle_jsonrpc(json.dumps({"jsonrpc": "2.0", "id": 2, "method": "ping"})))
    assert ping_resp["result"] == {}

    tools = srv.list_tools()
    tool_names = {t["name"] for t in tools}
    assert len(tools) == 12
    assert "graphlox_sync" in tool_names

    # Initial sync via MCP
    sync_out = srv.call_tool("graphlox_sync", {"force_full": True})
    assert sync_out["integrity_errors"] == []

    # Workflow 1: Find where a feature is implemented
    w1 = srv.call_tool("graphlox_query", {"query": "issue_refund"})
    assert any(r["file_path"] == "app/service.py" for r in w1["results"])

    # Workflow 2: Trace a function across multiple modules
    w2_callees = srv.call_tool("graphlox_callees", {"node": "post_refund_endpoint"})
    assert any(c["name"] == "issue_refund" for c in w2_callees["callees"])
    w2_path = srv.call_tool("graphlox_path", {"source": "post_refund_endpoint", "target": "record_refund"})
    assert w2_path["found"] is True and len(w2_path["path"]) >= 3

    # Workflow 3: Identify files affected by an API change
    w3 = srv.call_tool("graphlox_affected", {"node": "record_refund", "max_depth": 4})
    aff_files = {a["file_path"] for a in w3["affected"] if a["file_path"]}
    assert "app/service.py" in aff_files
    assert "app/api.py" in aff_files

    # Workflow 4: Find tests related to a function
    w4 = srv.call_tool("graphlox_tests", {"node": "issue_refund"})
    assert any(t["file_path"] == "tests/test_refund.py" for t in w4["tests"])

    # Workflow 5: Understand a configuration setting
    w5 = srv.call_tool("graphlox_query", {"query": "MAX_REFUND_DAYS"})
    assert any(r["file_path"] == "app/config.py" for r in w5["results"])

    # Workflow 6: Trace an error from its origin to its callers
    w6 = srv.call_tool("graphlox_callers", {"node": "RefundPolicyError"})
    assert any(c["name"] == "record_refund" for c in w6["callers"])

    # Workflow 7: Locate dependencies before editing a module
    w7 = srv.call_tool("graphlox_get_neighbors", {"node": "issue_refund", "policy": "refactor"})
    assert w7["found"] is True and len(w7["neighbors"]) >= 2

    # Workflow 8: Build context for a multi-file coding task & verify Context Contract v2.6.0
    w8 = srv.call_tool(
        "graphlox_context",
        {"task": "fix RefundPolicyError handling in issue_refund and record_refund", "token_budget": 2000},
    )
    assert w8["contract_version"] == CONTEXT_CONTRACT_VERSION
    assert w8["tokens_used"] <= 2000
    assert "app/service.py" in w8["selected_files"]
    assert "app/ledger.py" in w8["selected_files"]
    assert isinstance(w8["relationships"], list)
    assert "freshness" in w8 and w8["freshness"]["all_fresh"] is True
    assert "uncertainties" in w8

    # Live stdio subprocess MCP transport check
    stdin_payload = (
        json.dumps({"jsonrpc": "2.0", "id": 10, "method": "initialize"}) + "\n"
        + json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n"
        + json.dumps({"jsonrpc": "2.0", "id": 11, "method": "tools/call", "params": {"name": "graphlox_status", "arguments": {}}}) + "\n"
    )
    proc = subprocess.run(
        [sys.executable, "-m", "graphlox.cli", "repo", "mcp", "--root", str(tmp_path)],
        input=stdin_payload,
        capture_output=True,
        text=True,
        timeout=15,
        check=True,
    )
    out_lines = [json.loads(line) for line in proc.stdout.strip().splitlines() if line.strip()]
    assert len(out_lines) == 2  # notification produced no response line
    assert out_lines[0]["id"] == 10
    assert out_lines[1]["id"] == 11
    assert out_lines[1]["result"]["structuredContent"]["integrity_ok"] is True


def test_cli_full_repo_workflow(tmp_path: Path) -> None:
    _build_realistic_service_repo(tmp_path)
    assert cli_main(["repo", "init", "--root", str(tmp_path)]) == 0
    assert cli_main(["repo", "index", "--root", str(tmp_path)]) == 0
    assert cli_main(["repo", "status", "--root", str(tmp_path)]) == 0
    assert cli_main(["repo", "query", "issue_refund", "--root", str(tmp_path)]) == 0
    assert cli_main(["repo", "affected", "record_refund", "--root", str(tmp_path)]) == 0
    assert cli_main(["repo", "context", "fix refund policy", "--root", str(tmp_path), "--budget", "1500"]) == 0
    assert cli_main(["repo", "sync", "--root", str(tmp_path)]) == 0
