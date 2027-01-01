"""Offline E2E coding-agent, tool-efficiency, and provider cache accounting tests (0.3.7)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Any

import pytest

from graphlox.optimization.tokenizer import TiktokenTokenizer
from graphlox.studio_product.adaptive_context import build_anthropic_cached_payload, calculate_provider_cost
from graphlox.studio_product.mcp_server import GraphLoxProductMCPServer
from graphlox.studio_product.service import GraphLoxProductService

_REPO_ROOT = Path(__file__).resolve().parents[3]
_RUNNER_PATH = _REPO_ROOT / "docs/audit/cost-optimization/033/run_live_claude_032_validation.py"


def _load_runner() -> Any:
    spec = importlib.util.spec_from_file_location("live_runner_037_test", _RUNNER_PATH)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_live_runner_stays_strictly_locked_against_paid_calls() -> None:
    runner = _load_runner()
    assert runner.LIVE_EXECUTION_LOCKED is True
    with pytest.raises(SystemExit):
        runner.main(["--execute", "--budget-cap", "1.00"])
    with pytest.raises(SystemExit):
        runner.main(["--execute", "--i-approve-paid-api-spend", "--budget-cap", "1.00"])


def test_provider_cost_accounting_exactness_for_cache_write_and_read() -> None:
    runner = _load_runner()
    pricing = json.loads((_REPO_ROOT / "docs/audit/cost-optimization/033/pricing_config.json").read_text())
    p = pricing["models"]["claude-sonnet-5-6"]

    # 1,000 uncached input ($2/1M = $0.002), 2,000 cache write ($2.50/1M = $0.005),
    # 4,000 cache read ($0.10/1M = $0.0004), 500 output ($10/1M = $0.005) => $0.0124
    usage = {
        "input_tokens": 1000,
        "output_tokens": 500,
        "cache_creation_input_tokens": 2000,
        "cache_read_input_tokens": 4000,
    }
    cost_runner = runner.calculate_exact_cost_usd(usage, p)
    cost_opt = calculate_provider_cost(
        model="claude-sonnet-5-6",
        input_tokens=1000,
        output_tokens=500,
        cache_creation_tokens=2000,
        cache_read_tokens=4000,
    )
    assert cost_runner == pytest.approx(0.0124, abs=1e-8)
    assert cost_opt["priced"] is True
    assert cost_opt["total_cost_usd"] == pytest.approx(0.0124, abs=1e-8)

    with pytest.raises(runner.MalformedUsageError):
        runner.calculate_exact_cost_usd({"input_tokens": -1, "output_tokens": 10}, p)


def test_three_arm_offline_mock_verifies_cache_breakpoints_and_tool_reduction(tmp_path: Path) -> None:
    runner = _load_runner()
    pricing = json.loads((_REPO_ROOT / "docs/audit/cost-optimization/033/pricing_config.json").read_text())
    model_pricing = pricing["models"]["claude-sonnet-5-6"]

    repo = tmp_path / "mini_repo"
    (repo / "app").mkdir(parents=True)
    (repo / "app/router.py").write_text(
        "from app.auth import verify_token\n"
        "def dispatch_request(tok: str) -> bool:\n"
        "    return verify_token(tok)\n",
        encoding="utf-8",
    )
    (repo / "app/auth.py").write_text(
        "def verify_token(tok: str) -> bool:\n"
        "    return bool(tok and tok.startswith('ok_'))\n",
        encoding="utf-8",
    )

    svc = GraphLoxProductService(repo)
    svc.index_repository(force_full=True)
    mcp = GraphLoxProductMCPServer(svc, tool_profile="compact")

    seen_payloads: list[dict[str, Any]] = []

    class _Resp:
        status_code = 200
        text = "{}"

        def __init__(self, data: dict[str, Any]) -> None:
            self._data = data

        def json(self) -> dict[str, Any]:
            return self._data

    turn = {"n": 0}

    def fake_post(_url: str, *, headers: dict[str, str], json: dict[str, Any], timeout: int = 120) -> _Resp:
        import copy

        turn["n"] += 1
        seen_payloads.append(copy.deepcopy(json))
        if turn["n"] == 1:
            return _Resp(
                {
                    "id": "msg_t1",
                    "model": "claude-sonnet-5-6",
                    "stop_reason": "tool_use",
                    "content": [
                        {
                            "type": "tool_use",
                            "id": "tu_1",
                            "name": "graphlox_get_task_context",
                            "input": {
                                "task_description": "Trace dispatch_request in app/router.py calling verify_token in app/auth.py",
                                "mode": "adaptive",
                                "token_budget": 1600,
                            },
                        }
                    ],
                    "usage": {
                        "input_tokens": 900,
                        "output_tokens": 60,
                        "cache_creation_input_tokens": 0,
                        "cache_read_input_tokens": 0,
                    },
                }
            )
        return _Resp(
            {
                "id": "msg_t2",
                "model": "claude-sonnet-5-6",
                "stop_reason": "end_turn",
                "content": [{"type": "text", "text": "Verified app/router.py -> app/auth.py."}],
                "usage": {
                    "input_tokens": 200,
                    "output_tokens": 40,
                    "cache_creation_input_tokens": 0,
                    "cache_read_input_tokens": 1200,
                },
            }
        )

    ledger = runner.ThreadSafeBudgetLedger(tmp_path / "ledger.jsonl", hard_cap_usd=2.00)
    res = runner.run_three_arm_task(
        api_key="MOCK_ONLY",
        snapshot_dir=repo,
        task={"id": "T1", "prompt": "Trace dispatch_request in app/router.py calling verify_token in app/auth.py"},
        arm="C_graphlox_032_cached",
        model="claude-sonnet-5-6",
        model_pricing=model_pricing,
        ledger=ledger,
        mcp=mcp,
        http_post=fake_post,
    )

    assert res["status"] == "completed"
    assert res["graphlox_attributed"] is True
    assert res["provider_caching_verified"] is True
    assert res["totals"]["mcp_tool_calls"] == 1
    assert res["totals"]["cache_read_input_tokens"] == 1200
    # Verify Arm C placed cache_control on system, last tool, and first MCP tool_result
    assert isinstance(seen_payloads[0]["system"], list)
    assert seen_payloads[0]["system"][0]["cache_control"] == {"type": "ephemeral"}
    assert seen_payloads[0]["tools"][-1]["cache_control"] == {"type": "ephemeral"}
    t2_user_blocks = seen_payloads[1]["messages"][-1]["content"]
    assert any(b.get("cache_control") == {"type": "ephemeral"} for b in t2_user_blocks)


def test_build_anthropic_cached_payload_reports_honest_eligibility() -> None:
    small = build_anthropic_cached_payload(
        model="claude-sonnet-5-6",
        system_prompt="Short system prompt.",
        stable_repo_prefix="Short prefix.",
        dynamic_task_prompt="Task.",
    )
    assert small["cache_metadata"]["cache_eligible"] is False
    assert small["cache_metadata"]["provider_verified"] is False

    tok = TiktokenTokenizer()
    large_prefix = ("# Stable module summary line for prompt cache verification.\n" * 120)
    large = build_anthropic_cached_payload(
        model="claude-sonnet-5-6",
        system_prompt="Senior engineer read-only repository analysis.",
        stable_repo_prefix=large_prefix,
        dynamic_task_prompt="Trace auth flow.",
    )
    assert tok.count_tokens(large_prefix) >= 1024
    assert large["cache_metadata"]["cache_eligible"] is True
    assert large["cache_metadata"]["provider_verified"] is False
