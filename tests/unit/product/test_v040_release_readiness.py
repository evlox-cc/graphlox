"""GraphLox 0.3.10 release-readiness regression tests:
python -m graphlox entrypoint, malformed config.json handling, Studio SPA nested routes,
spaces & Unicode repository paths, bounded cache eviction, and oversized MCP input guards."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from graphlox.studio_product.config import load_product_config
from graphlox.studio_product.local_api import create_local_http_server
from graphlox.studio_product.mcp_server import GraphLoxProductMCPServer
from graphlox.studio_product.service import GraphLoxProductService


def test_python_m_graphlox_entrypoint_help_and_version() -> None:
    c_ver = subprocess.run([sys.executable, "-m", "graphlox", "--version"], capture_output=True, text=True, timeout=15)
    c_hlp = subprocess.run([sys.executable, "-m", "graphlox", "--help"], capture_output=True, text=True, timeout=15)
    assert c_ver.returncode == 0
    assert c_ver.stdout.strip() == "graphlox 0.2.0"
    assert c_hlp.returncode == 0
    assert "mcp" in c_hlp.stdout and "open" in c_hlp.stdout


def test_malformed_config_json_raises_actionable_value_error(tmp_path: Path) -> None:
    repo = tmp_path / "bad_cfg_repo"
    (repo / ".graphlox").mkdir(parents=True)
    (repo / ".graphlox/config.json").write_text("{not valid json!!", encoding="utf-8")
    with pytest.raises(ValueError, match="graphlox init --force"):
        load_product_config(repo)


def test_studio_spa_routes_nested_refresh_and_host_guard(tmp_path: Path) -> None:
    repo = tmp_path / "spa_repo"
    repo.mkdir()
    (repo / "demo.py").write_text("def greet(n: str) -> str:\n    return f'hi {n}'\n", encoding="utf-8")
    svc = GraphLoxProductService(repo)
    svc.index_repository(force_full=True)
    srv = create_local_http_server(svc, host="127.0.0.1", port=0)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        base = f"http://127.0.0.1:{port}"
        for route in ("/", "/overview", "/graph", "/symbols", "/dependencies", "/context", "/metrics", "/cost", "/cost-optimization", "/tasks", "/settings"):
            with urllib.request.urlopen(f"{base}{route}", timeout=3) as resp:
                body = resp.read().decode("utf-8")
                assert resp.status == 200
                assert "viewFromLocation" in body and "popstate" in body

        # Missing static asset returns 404
        with pytest.raises(urllib.error.HTTPError) as exc_404:
            urllib.request.urlopen(f"{base}/missing.js", timeout=3)
        assert exc_404.value.code == 404

        # Non-localhost Host header rejected with 403
        req = urllib.request.Request(f"{base}/api/health", headers={"Host": "evil.example.com"})
        with pytest.raises(urllib.error.HTTPError) as exc_403:
            urllib.request.urlopen(req, timeout=3)
        assert exc_403.value.code == 403
    finally:
        srv.shutdown()
        srv.server_close()


def test_spaces_and_unicode_paths_and_env_profile(tmp_path: Path) -> None:
    repo = tmp_path / "My Repo café_日本語"
    (repo / "sub dir").mkdir(parents=True)
    (repo / "sub dir/módulo_α.py").write_text(
        "def compute_café(x: int) -> int:\n    return x * 3\n",
        encoding="utf-8",
    )
    svc = GraphLoxProductService(repo)
    idx = svc.index_repository(force_full=True)
    assert idx["status"] == "success"
    ctx = svc.get_adaptive_task_context("Explain compute_café in sub dir/módulo_α.py", mode="adaptive", token_budget=1200)
    assert ctx["status"] == "success"
    assert "compute_café" in ctx["context"]

    cp = subprocess.run(
        [sys.executable, "-m", "graphlox", "mcp", "--root", str(repo)],
        input=json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}) + "\n",
        capture_output=True,
        text=True,
        timeout=20,
        env={**os.environ, "GRAPHLOX_MCP_TOOL_PROFILE": "minimal"},
    )
    assert cp.returncode == 0
    assert len(json.loads(cp.stdout.strip())["result"]["tools"]) == 1


def test_bounded_retrieval_cache_and_oversized_mcp_input(tmp_path: Path) -> None:
    repo = tmp_path / "bound_repo"
    repo.mkdir()
    (repo / "calc.py").write_text("def add(a: int, b: int) -> int:\n    return a + b\n", encoding="utf-8")
    svc = GraphLoxProductService(repo)
    svc.index_repository(force_full=True)

    # Run 80 unique queries against max_cache_entries=64 -> cache must stay strictly bounded <= 64
    for i in range(80):
        svc.get_adaptive_task_context(f"Explain add function in calc.py case #{i}", mode="adaptive", token_budget=800)
    assert svc._optimizer.cache_stats()["retrieval_cache_entries"] <= 64

    mcp = GraphLoxProductMCPServer(svc, tool_profile="adaptive")
    r_big_in = mcp.call_tool("get_task_context", {"task_description": "A" * 17_000})
    r_big_bud = mcp.call_tool("get_task_context", {"task_description": "Explain add", "token_budget": 999_999})
    assert r_big_in["isError"] is True
    assert r_big_bud["isError"] is True
