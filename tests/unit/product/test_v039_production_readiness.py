"""GraphLox 0.3.9 production-readiness regression tests:
real subprocess STDIO MCP profiles (--tool-profile), corrupt DB recovery,
interrupted indexing, renamed-file cache invalidation, concurrent indexing & retrieval,
permission errors, and large-response secret scrubbing."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from graphlox.optimization.tokenizer import TiktokenTokenizer
from graphlox.studio_product.mcp_server import GraphLoxProductMCPServer
from graphlox.studio_product.service import GraphLoxProductService


def _make_sample_repo(root: Path) -> Path:
    (root / "backend").mkdir(parents=True, exist_ok=True)
    (root / "backend/__init__.py").write_text("", encoding="utf-8")
    (root / "backend/phone_utils.py").write_text(
        "import re\n\n"
        "def normalize_phone(raw: str) -> str:\n"
        "    return '+' + re.sub(r'\\D+', '', raw or '')\n",
        encoding="utf-8",
    )
    (root / "backend/router.py").write_text(
        "from backend.phone_utils import normalize_phone\n\n"
        "def route_message(phone: str) -> str:\n"
        "    return normalize_phone(phone)\n",
        encoding="utf-8",
    )
    return root


def test_cli_mcp_subprocess_profiles_protocol_and_stdio_cleanliness(tmp_path: Path) -> None:
    repo = _make_sample_repo(tmp_path / "mcp_repo")
    GraphLoxProductService(repo).index_repository(force_full=True)

    # Verify all 4 profiles via real `python -m graphlox.cli mcp --tool-profile <p>`
    expected_counts = {"full": 10, "compact": 5, "minimal": 1, "adaptive": 1}
    for prof, exp_cnt in expected_counts.items():
        frames = [
            json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}}),
            json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
            json.dumps({"jsonrpc": "2.0", "id": 2, "method": "ping"}),
            json.dumps({"jsonrpc": "2.0", "id": 3, "method": "tools/list"}),
            json.dumps({
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {
                    "name": "get_task_context",
                    "arguments": {"task_description": "Trace route_message calling normalize_phone", "mode": "adaptive"},
                },
            }),
            "{malformed-json",
        ]
        cp = subprocess.run(
            [sys.executable, "-m", "graphlox.cli", "mcp", "--root", str(repo), "--tool-profile", prof],
            input="\n".join(frames) + "\n",
            capture_output=True,
            text=True,
            timeout=25,
        )
        assert cp.returncode == 0
        # Logs go strictly to stderr, never stdout
        assert "[graphlox-mcp]" in cp.stderr
        assert "[graphlox-mcp]" not in cp.stdout
        lines = [ln for ln in cp.stdout.splitlines() if ln.strip()]
        parsed = [json.loads(ln) for ln in lines]
        # 6 inputs minus 1 notification = 5 responses
        assert len(parsed) == 5
        by_id = {m.get("id"): m for m in parsed if m.get("id") is not None}
        assert by_id[1]["result"]["protocolVersion"] == "2025-06-18"
        assert by_id[2]["result"] == {}
        assert len(by_id[3]["result"]["tools"]) == exp_cnt
        assert by_id[4]["result"]["isError"] is False
        assert "normalize_phone" in by_id[4]["result"]["content"][0]["text"]
        assert any(m.get("error", {}).get("code") == -32700 for m in parsed)

    # Env var fallback GRAPHLOX_MCP_TOOL_PROFILE works cleanly
    cp_env = subprocess.run(
        [sys.executable, "-m", "graphlox.cli", "mcp", "--root", str(repo)],
        input=json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}) + "\n",
        capture_output=True,
        text=True,
        timeout=20,
        env={**os.environ, "GRAPHLOX_MCP_TOOL_PROFILE": "minimal"},
    )
    assert cp_env.returncode == 0
    assert len(json.loads(cp_env.stdout.strip())["result"]["tools"]) == 1


def test_corrupt_graph_db_and_interrupted_indexing_recover_cleanly(tmp_path: Path) -> None:
    repo = _make_sample_repo(tmp_path / "corrupt_repo")
    svc = GraphLoxProductService(repo)
    svc.index_repository(force_full=True)
    gdb = svc.config.graph_db_file(repo)

    # 1. Corrupt DB bytes
    gdb.write_bytes(b"CORRUPT_HEADER_BYTES_NOT_SQLITE" * 20)
    svc_after = GraphLoxProductService(repo)
    st = svc_after.get_repository_summary()
    assert st["corrupted"] is True
    assert svc_after.doctor()["healthy"] is False

    # Full rebuild recovers cleanly without silent corruption
    rec = svc_after.index_repository(force_full=True)
    assert rec["status"] == "success"
    st_ok = svc_after.get_repository_summary()
    assert st_ok["corrupted"] is False
    assert st_ok["indexed"] is True

    # 2. Interrupted indexing (0-byte file + stale journal)
    gdb.write_bytes(b"")
    (gdb.parent / (gdb.name + "-journal")).write_bytes(b"PARTIAL")
    rec2 = GraphLoxProductService(repo).index_repository(force_full=True)
    assert rec2["status"] == "success"
    assert rec2["files_indexed"] >= 2


def test_renamed_file_reported_and_invalidates_adaptive_cache(tmp_path: Path) -> None:
    repo = _make_sample_repo(tmp_path / "rename_repo")
    svc = GraphLoxProductService(repo)
    svc.index_repository(force_full=True)
    q = "Trace normalize_phone in backend/phone_utils.py"
    _ = svc.get_adaptive_task_context(q, mode="adaptive", token_budget=1200)
    assert svc.get_adaptive_task_context(q, mode="adaptive", token_budget=1200)["optimization"]["cache_reused"] is True

    (repo / "backend/phone_utils.py").rename(repo / "backend/phone_norm.py")
    sync_res = svc.index_repository(force_full=False)
    assert ["backend/phone_utils.py", "backend/phone_norm.py"] in sync_res["renamed_files"]

    r_post = svc.get_adaptive_task_context("Trace normalize_phone in backend/phone_norm.py", mode="adaptive", token_budget=1200)
    assert r_post["optimization"]["cache_reused"] is False
    assert "backend/phone_norm.py" in r_post["selected_files"]


def test_concurrent_indexing_and_retrieval_preserve_integrity(tmp_path: Path) -> None:
    repo = _make_sample_repo(tmp_path / "conc_repo")
    svc = GraphLoxProductService(repo)
    svc.index_repository(force_full=True)

    def _idx(i: int) -> str:
        s = svc if i % 2 == 0 else GraphLoxProductService(repo)
        return s.index_repository(force_full=False)["status"]

    with ThreadPoolExecutor(max_workers=4) as ex:
        idx_statuses = list(ex.map(_idx, range(6)))
    assert all(st == "success" for st in idx_statuses)

    def _ret(i: int) -> str:
        return svc.get_adaptive_task_context(
            f"Trace route_message and normalize_phone #{i % 3}",
            mode="adaptive",
            token_budget=1200,
        )["status"]

    with ThreadPoolExecutor(max_workers=6) as ex:
        ret_statuses = list(ex.map(_ret, range(18)))
    assert all(st == "success" for st in ret_statuses)
    assert GraphLoxProductService(repo).get_repository_summary()["corrupted"] is False


def test_permission_error_and_large_response_secret_redaction(tmp_path: Path) -> None:
    repo = _make_sample_repo(tmp_path / "perm_repo")
    locked = repo / "backend/unreadable.py"
    locked.write_text("def locked_fn(): return 1\n", encoding="utf-8")
    os.chmod(locked, 0o000)
    try:
        svc = GraphLoxProductService(repo)
        idx = svc.index_repository(force_full=True)
        assert idx["status"] in ("success", "warning")
        r = svc.get_adaptive_task_context("Trace normalize_phone in backend/phone_utils.py", mode="adaptive", token_budget=1200)
        assert r["status"] == "success"
    finally:
        os.chmod(locked, 0o644)

    # Large 5,000-line file with embedded secret -> bounded output & redacted secret
    big = repo / "backend/huge.py"
    lines = ["def huge_entry():", "    api_key = 'sk-ant-api03-abcdefghijklmnop123456'"] + [
        f"    v_{i} = {i}" for i in range(5_000)
    ] + ["    return api_key"]
    big.write_text("\n".join(lines) + "\n", encoding="utf-8")
    svc2 = GraphLoxProductService(repo)
    svc2.index_repository(force_full=True)
    mcp = GraphLoxProductMCPServer(svc2, tool_profile="minimal")
    res = mcp.call_tool("get_task_context", {"task_description": "Explain huge_entry in backend/huge.py", "mode": "adaptive", "token_budget": 1000})
    txt = res["content"][0]["text"]
    assert res["isError"] is False
    assert "sk-ant-api03" not in txt
    assert TiktokenTokenizer().count_tokens(txt) <= 1200
