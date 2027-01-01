"""Mocked HTTP unit & safety tests for the GraphLox 0.3.2 3-arm live validation harness.

ZERO real network requests, ZERO paid API calls, ZERO API key reads.
"""

from __future__ import annotations

import importlib.util
import json
import sys
import threading
from pathlib import Path
from typing import Any

import pytest

from graphlox.studio_product.mcp_server import GraphLoxProductMCPServer
from graphlox.studio_product.service import GraphLoxProductService

RUNNER_PATH = Path(__file__).resolve().parents[3] / "docs/audit/cost-optimization/033/run_live_claude_032_validation.py"


def _load_runner():
    spec = importlib.util.spec_from_file_location("run_live_claude_032_validation", RUNNER_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["run_live_claude_032_validation"] = mod
    spec.loader.exec_module(mod)
    return mod


class _FakeResponse:
    def __init__(self, status_code: int, body: dict[str, Any] | str) -> None:
        self.status_code = status_code
        self._body = body
        self.text = json.dumps(body) if isinstance(body, dict) else body

    def json(self) -> Any:
        if isinstance(self._body, dict):
            return self._body
        return json.loads(self._body)


def _make_mini_repo(tmp_path: Path) -> tuple[Path, GraphLoxProductMCPServer]:
    repo = tmp_path / "mini_repo"
    (repo / "app").mkdir(parents=True)
    (repo / "tests").mkdir(parents=True)
    (repo / "app" / "core.py").write_text("def compute(x: int) -> int:\n    return x * 2\n", encoding="utf-8")
    (repo / "tests" / "test_core.py").write_text("from app.core import compute\ndef test_c(): assert compute(2) == 4\n", encoding="utf-8")
    svc = GraphLoxProductService(repo)
    svc.init_repository()
    svc.index_repository(force_full=True)
    mcp = GraphLoxProductMCPServer(svc, tool_profile="compact")
    return repo, mcp


SONNET_PRICING = {
    "input_per_1m": 2.0,
    "output_per_1m": 10.0,
    "cache_creation_per_1m": 2.5,
    "cache_read_per_1m": 0.1,
}


def test_01_all_three_arms_completion_and_bc_parity(tmp_path: Path) -> None:
    mod = _load_runner()
    repo, mcp = _make_mini_repo(tmp_path)
    task = {"id": "T_MOCK_1", "prompt": "Explain compute in app/core.py and tests/test_core.py"}

    seen_payloads: dict[str, list[dict[str, Any]]] = {"A_baseline": [], "B_graphlox_032": [], "C_graphlox_032_cached": []}

    for arm in mod.VALID_ARMS:
        turn_counter = {"n": 0}
        ledger = mod.ThreadSafeBudgetLedger(tmp_path / f"ledger_{arm}.jsonl", hard_cap_usd=2.00)

        def fake_post(url: str, headers: dict, json: dict, timeout: int) -> _FakeResponse:
            seen_payloads[arm].append(json)
            turn_counter["n"] += 1
            n = turn_counter["n"]
            if n == 1:
                if arm == "A_baseline":
                    tool_block = {"type": "tool_use", "id": "tu_1", "name": "read_file", "input": {"path": "app/core.py"}}
                else:
                    tool_block = {
                        "type": "tool_use", "id": "tu_1",
                        "name": "graphlox_get_task_context",
                        "input": {"task_description": task["prompt"], "mode": "adaptive"},
                    }
                usage = {
                    "input_tokens": 1500, "output_tokens": 120,
                    "cache_creation_input_tokens": 1400 if arm == "C_graphlox_032_cached" else 0,
                    "cache_read_input_tokens": 0,
                }
                return _FakeResponse(200, {"id": f"msg_{arm}_1", "model": "claude-sonnet-5-6", "stop_reason": "tool_use", "content": [tool_block], "usage": usage})
            usage = {
                "input_tokens": 600 if arm == "C_graphlox_032_cached" else 2000,
                "output_tokens": 250,
                "cache_creation_input_tokens": 0,
                "cache_read_input_tokens": 1400 if arm == "C_graphlox_032_cached" else 0,
            }
            return _FakeResponse(200, {
                "id": f"msg_{arm}_2", "model": "claude-sonnet-5-6", "stop_reason": "end_turn",
                "content": [{"type": "text", "text": "Grounded answer citing app/core.py and tests/test_core.py."}],
                "usage": usage,
            })

        res = mod.run_three_arm_task(
            api_key="mock-never-sent",
            snapshot_dir=repo,
            task=task,
            arm=arm,
            model="claude-sonnet-5-6",
            model_pricing=SONNET_PRICING,
            ledger=ledger,
            mcp=mcp if arm != "A_baseline" else None,
            http_post=fake_post,
        )
        assert res["status"] == "completed"
        assert res["final_answer"].startswith("Grounded answer")
        assert len(res["transcript"]) == 4  # user, assistant(tool), user(result), assistant(final)
        if arm == "A_baseline":
            assert res["graphlox_attributed"] is False
            assert res["totals"]["mcp_tool_calls"] == 0
        else:
            assert res["graphlox_attributed"] is True
            assert res["totals"]["mcp_tool_calls"] == 1
        if arm == "C_graphlox_032_cached":
            assert res["provider_caching_verified"] is True
            assert res["totals"]["cache_creation_input_tokens"] == 1400
            assert res["totals"]["cache_read_input_tokens"] == 1400
        else:
            assert res["provider_caching_verified"] is False

    # Verify strict B vs C parity: identical tool names and model; ONLY cache_control differs!
    b_p1, c_p1 = seen_payloads["B_graphlox_032"][0], seen_payloads["C_graphlox_032_cached"][0]
    assert [t["name"] for t in b_p1["tools"]] == [t["name"] for t in c_p1["tools"]]
    assert len(b_p1["tools"]) == 8  # 3 baseline + 5 compact MCP
    assert isinstance(b_p1["system"], str)
    assert isinstance(c_p1["system"], list) and c_p1["system"][0]["cache_control"] == {"type": "ephemeral"}
    assert "cache_control" not in b_p1["tools"][-1]
    assert c_p1["tools"][-1]["cache_control"] == {"type": "ephemeral"}
    # Turn 2 in Arm C carries cache_control on the MCP tool_result block
    c_p2_tr = seen_payloads["C_graphlox_032_cached"][1]["messages"][2]["content"][0]
    assert c_p2_tr["cache_control"] == {"type": "ephemeral"}


def test_02_provider_http_error_zero_retries_and_charged_error_accounting(tmp_path: Path) -> None:
    mod = _load_runner()
    repo, mcp = _make_mini_repo(tmp_path)
    ledger = mod.ThreadSafeBudgetLedger(tmp_path / "err.jsonl", hard_cap_usd=2.00)
    calls = {"n": 0}

    def err_post(*args, **kwargs) -> _FakeResponse:
        calls["n"] += 1
        return _FakeResponse(500, {"error": {"message": "upstream"}, "usage": {"input_tokens": 1000, "output_tokens": 0}})

    res = mod.run_three_arm_task(
        api_key="mock", snapshot_dir=repo, task={"id": "T_ERR", "prompt": "Test"},
        arm="B_graphlox_032", model="claude-sonnet-5-6", model_pricing=SONNET_PRICING,
        ledger=ledger, mcp=mcp, http_post=err_post,
    )
    assert calls["n"] == 1  # ZERO automatic retries!
    assert res["status"] == "stopped_budget_or_error"
    assert ledger.spent_usd == 0.002  # charged failed request included in spend ledger!
    assert ledger.reserved_usd == 0.0


def test_03_malformed_and_missing_usage_rejected_safely(tmp_path: Path) -> None:
    mod = _load_runner()
    repo, mcp = _make_mini_repo(tmp_path)
    ledger = mod.ThreadSafeBudgetLedger(tmp_path / "mal.jsonl", hard_cap_usd=2.00)

    def bad_usage_post(*args, **kwargs) -> _FakeResponse:
        return _FakeResponse(200, {"id": "msg_bad_1", "model": "claude-sonnet-5-6", "stop_reason": "end_turn", "content": [{"type": "text", "text": "hi"}], "usage": {"input_tokens": 100}})

    res = mod.run_three_arm_task(
        api_key="mock", snapshot_dir=repo, task={"id": "T_MAL", "prompt": "Test"},
        arm="A_baseline", model="claude-sonnet-5-6", model_pricing=SONNET_PRICING,
        ledger=ledger, mcp=None, http_post=bad_usage_post,
    )
    assert res["status"] == "stopped_budget_or_error"
    assert "output_tokens" in (res["error"] or "")
    lines = (tmp_path / "mal.jsonl").read_text().splitlines()
    assert json.loads(lines[0])["usage_malformed"] is True


def test_04_budget_exhaustion_concurrent_protection_dedup_and_recovery(tmp_path: Path) -> None:
    mod = _load_runner()
    lpath = tmp_path / "concurrent.jsonl"
    # Tight operating cap: $0.05
    ledger = mod.ThreadSafeBudgetLedger(lpath, hard_cap_usd=0.06, operating_cap_usd=0.05)

    # 1. Concurrent budget reservation race: two threads each try to reserve $0.04 against $0.05 cap
    results: list[str] = []
    barrier = threading.Barrier(2)

    def worker() -> None:
        barrier.wait()
        try:
            r = ledger.reserve(0.04)
            results.append(f"OK:{r}")
        except mod.BudgetExceededError:
            results.append("BLOCKED")

    t1, t2 = threading.Thread(target=worker), threading.Thread(target=worker)
    t1.start(); t2.start(); t1.join(); t2.join()
    assert sorted(results) == ["BLOCKED", "OK:0.04"]

    # 2. Settle + duplicate request_id ignored (idempotent!)
    ledger.settle(0.04, {"request_id": "msg_dup_1", "actual_cost_usd": 0.03})
    dup = ledger.settle(0.0, {"request_id": "msg_dup_1", "actual_cost_usd": 0.03})
    assert dup.get("duplicate_request_id_ignored") is True
    assert ledger.spent_usd == 0.03

    # 3. Interrupted execution recovery: new ledger instance reloads exact prior spend ($0.03)
    recovered = mod.ThreadSafeBudgetLedger(lpath, hard_cap_usd=0.06, operating_cap_usd=0.05)
    assert recovered.spent_usd == 0.03
    with pytest.raises(mod.BudgetExceededError):
        recovered.reserve(0.025)  # $0.03 + $0.025 > $0.05 cap -> rejected BEFORE sending!


def test_05_incomplete_max_tokens_zero_mcp_attribution_and_live_lock(tmp_path: Path) -> None:
    mod = _load_runner()
    repo, mcp = _make_mini_repo(tmp_path)
    ledger = mod.ThreadSafeBudgetLedger(tmp_path / "inc.jsonl", hard_cap_usd=2.00)

    # Simulate Arm B where Claude ignores MCP (0 MCP calls) and hits max_tokens
    def trunc_post(*args, **kwargs) -> _FakeResponse:
        return _FakeResponse(200, {
            "id": "msg_trunc_1", "model": "claude-sonnet-5-6", "stop_reason": "max_tokens",
            "content": [{"type": "text", "text": "Partial answer..."}],
            "usage": {"input_tokens": 1000, "output_tokens": 1200, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0},
        })

    res = mod.run_three_arm_task(
        api_key="mock", snapshot_dir=repo, task={"id": "T_INC", "prompt": "Test"},
        arm="B_graphlox_032", model="claude-sonnet-5-6", model_pricing=SONNET_PRICING,
        ledger=ledger, mcp=mcp, http_post=trunc_post,
    )
    assert res["status"] == "incomplete_max_tokens"
    assert res["graphlox_attributed"] is False  # 0 MCP calls -> NEVER credited to GraphLox!

    # Live execution lock & mandatory flags MUST remain active!
    assert mod.LIVE_EXECUTION_LOCKED is True
    with pytest.raises(SystemExit, match="i-approve-paid-api-spend"):
        mod.main(["--execute", "--budget-cap", "2.0"])
    with pytest.raises(SystemExit, match="budget-cap"):
        mod.main(["--execute", "--i-approve-paid-api-spend"])
    with pytest.raises(SystemExit, match="LIVE_EXECUTION_LOCKED"):
        mod.main(["--execute", "--i-approve-paid-api-spend", "--budget-cap", "2.0"])
