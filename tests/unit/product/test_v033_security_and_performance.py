"""Security, concurrency, precision-pruning, and reliability regression tests for GraphLox 0.3.3."""

from __future__ import annotations

import threading
from pathlib import Path

import pytest

from graphlox.studio_product.mcp_server import GraphLoxProductMCPServer
from graphlox.studio_product.security_util import redact_secrets, validate_repo_relative_path
from graphlox.studio_product.service import GraphLoxProductService


def test_v033_symlink_escape_rejected_in_security_util_and_mcp(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    outside = tmp_path / "outside_secret.txt"
    outside.write_text("TOP_SECRET_VALUE=supersecret123456\n", encoding="utf-8")

    (repo / "app.py").write_text("def hello():\n    return 'world'\n", encoding="utf-8")
    evil_link = repo / "evil_link.py"
    evil_link.symlink_to(outside)

    # Direct security_util check must reject relative symlink escaping repo_root
    with pytest.raises(PermissionError):
        validate_repo_relative_path("evil_link.py", repo)
    with pytest.raises(PermissionError):
        validate_repo_relative_path("../outside_secret.txt", repo)
    with pytest.raises(PermissionError):
        validate_repo_relative_path("app.py\x00.txt", repo)

    # Valid internal file passes
    assert validate_repo_relative_path("app.py", repo) == "app.py"

    # MCP search_code_graph with symlink file_path must return isError=True
    svc = GraphLoxProductService(repo)
    svc.init_repository()
    svc.index_repository(force_full=True)
    mcp = GraphLoxProductMCPServer(svc, tool_profile="compact")
    resp = mcp.handle_request({
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": "search_code_graph", "arguments": {"query": "hello", "file_path": "evil_link.py"}},
    })
    assert resp is not None and resp["result"]["isError"] is True


def test_v033_llm_api_keys_and_bearer_tokens_redacted() -> None:
    sample = (
        "ANTHROPIC_API_KEY=sk-ant-api03-abcdefghijklmnop1234567890\n"
        "OPENROUTER_API_KEY=sk-or-v1-1234567890abcdef1234567890abcdef\n"
        "GH=github_pat_11ABCDEFGH0123456789_xyz9876543210\n"
        "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.payload.sig\n"
        "DB=postgres://admin:supersecretpass@db.internal:5432/prod\n"
    )
    redacted = redact_secrets(sample)
    assert "sk-ant-api03" not in redacted
    assert "sk-or-v1-" not in redacted
    assert "github_pat_" not in redacted
    assert "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9" not in redacted
    assert "supersecretpass" not in redacted
    assert "[REDACTED_SECRET]" in redacted


def test_v033_concurrent_retrieval_and_telemetry_sqlite_safety(tmp_path: Path) -> None:
    repo = tmp_path / "conc_repo"
    repo.mkdir()
    for i in range(6):
        (repo / f"mod_{i}.py").write_text(f"def func_{i}(x):\n    return x + {i}\n", encoding="utf-8")
    svc = GraphLoxProductService(repo)
    svc.init_repository()
    svc.index_repository(force_full=True)

    errors: list[Exception] = []

    def worker(idx: int) -> None:
        try:
            r = svc.get_adaptive_task_context(f"Explain func_{idx} in mod_{idx}.py", mode="adaptive")
            assert f"mod_{idx}.py" in r["selected_files"]
            svc.record_provider_usage(
                provider="anthropic",
                model="claude-sonnet-5-6",
                input_tokens=1000,
                output_tokens=100,
                request_id=f"conc_req_{idx}",
            )
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert errors == []
    summ = svc.get_cost_optimization_summary()
    assert summ["overview"]["provider_input_tokens"] == 6000


def test_v034_intent_driven_test_exclusion_and_vendored_attenuation(tmp_path: Path) -> None:
    repo = tmp_path / "prec_repo"
    (repo / "app").mkdir(parents=True)
    (repo / "app" / "vendor" / "third").mkdir(parents=True)
    (repo / "tests").mkdir(parents=True)

    (repo / "app" / "router.py").write_text("def route_webhook(msg):\n    return msg\n", encoding="utf-8")
    (repo / "app" / "vendor" / "third" / "router.py").write_text("def route_webhook(msg):\n    return None\n", encoding="utf-8")
    (repo / "tests" / "test_router.py").write_text(
        "from app.router import route_webhook\ndef test_rw(): assert route_webhook('x') == 'x'\n",
        encoding="utf-8",
    )

    svc = GraphLoxProductService(repo)
    svc.init_repository()
    svc.index_repository(force_full=True)

    # Non-test query must NOT inject tests/test_router.py or vendored copy!
    r_prod = svc.get_adaptive_task_context("Trace route_webhook in app/router.py", mode="adaptive")
    assert "app/router.py" in r_prod["selected_files"]
    assert "tests/test_router.py" not in r_prod["selected_files"]
    assert "app/vendor/third/router.py" not in r_prod["selected_files"]

    # Explicit test query MUST include tests/test_router.py
    r_test = svc.get_adaptive_task_context("Find tests for route_webhook in app/router.py and test_router", mode="adaptive")
    assert "app/router.py" in r_test["selected_files"]
    assert "tests/test_router.py" in r_test["selected_files"]


def test_v035_test_fixture_attenuation_and_exact_path_basename_isolation(tmp_path: Path) -> None:
    repo = tmp_path / "v035_repo"
    (repo / "core" / "sql").mkdir(parents=True)
    (repo / "other").mkdir(parents=True)
    (repo / "tests" / "sql_tests").mkdir(parents=True)
    (repo / "tests" / "fixtures").mkdir(parents=True)

    (repo / "core" / "sql" / "compiler.py").write_text("class SQLCompiler:\n    pass\n", encoding="utf-8")
    (repo / "other" / "compiler.py").write_text("class OtherCompiler:\n    pass\n", encoding="utf-8")
    (repo / "tests" / "sql_tests" / "tests.py").write_text("from core.sql.compiler import SQLCompiler\n", encoding="utf-8")
    # Non-test fixture helper inside tests/ must NOT masquerade as production or test suite!
    (repo / "tests" / "fixtures" / "compiler.py").write_text("class DummyFixture:\n    pass\n", encoding="utf-8")

    svc = GraphLoxProductService(repo)
    svc.init_repository()
    svc.index_repository(force_full=True)

    r = svc.get_adaptive_task_context("Investigate SQLCompiler in core/sql/compiler.py and sql_tests", mode="adaptive")
    assert "core/sql/compiler.py" in r["selected_files"]
    assert "tests/sql_tests/tests.py" in r["selected_files"]
    assert "other/compiler.py" not in r["selected_files"]
    assert "tests/fixtures/compiler.py" not in r["selected_files"]


