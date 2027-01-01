"""Unit and integration tests for GraphLox Studio Product Layer."""

from __future__ import annotations

import io
import json
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from graphlox.cli import main as cli_main
from graphlox.studio_product.config import ProductConfig, load_product_config, save_product_config
from graphlox.studio_product.local_api import GraphLoxLocalAPIRouter, create_local_http_server
from graphlox.studio_product.mcp_server import GraphLoxProductMCPServer
from graphlox.studio_product.service import GraphLoxProductService
from graphlox.studio_product.telemetry import TelemetryStore


def _make_sample_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "mini_repo"
    (repo / "src" / "app").mkdir(parents=True)
    (repo / "src" / "app" / "__init__.py").write_text("", encoding="utf-8")
    (repo / "src" / "app" / "math_ops.py").write_text(
        '"""Arithmetic helpers."""\n\ndef add_numbers(a: int, b: int) -> int:\n    return a + b\n\ndef multiply_numbers(a: int, b: int) -> int:\n    return a * b\n',
        encoding="utf-8",
    )
    (repo / "src" / "app" / "service.py").write_text(
        '"""Calculator service."""\nfrom .math_ops import add_numbers\n\nclass Calculator:\n    def compute_total(self, x: int, y: int) -> int:\n        return add_numbers(x, y)\n',
        encoding="utf-8",
    )
    (repo / ".env").write_text("OPENAI_API_KEY=sk-testsecretvalue123456789012345\n", encoding="utf-8")
    return repo


def test_config_validation_and_no_overwrite(tmp_path: Path) -> None:
    repo = _make_sample_repo(tmp_path)
    with pytest.raises(ValueError, match="non-localhost"):
        ProductConfig(api_host="0.0.0.0").validate()

    cfg = ProductConfig(repository_name="mini", default_context_budget=2048)
    path = save_product_config(repo, cfg, overwrite=True)
    assert path.is_file()

    # Overwrite=False preserves existing file
    cfg2 = ProductConfig(repository_name="changed", default_context_budget=8192)
    save_product_config(repo, cfg2, overwrite=False)
    loaded = load_product_config(repo)
    assert loaded.default_context_budget == 2048
    assert loaded.repository_name == "mini"


def test_telemetry_schema_privacy_metrics_and_retention(tmp_path: Path) -> None:
    db = tmp_path / "telemetry.sqlite"
    store = TelemetryStore(db)
    assert store.schema_version() == 2
    store.upsert_repository(repo_id="r1", name="mini", root_path=str(tmp_path), default_engine="repo_intel")

    # No events -> metrics honestly report None / Not measured
    m0 = store.compute_metrics("r1")
    assert m0["retrieval"]["retrieval_count"] == 0
    assert m0["ground_truth_quality"]["measured"] is False
    assert m0["ground_truth_quality"]["file_recall"] is None
    assert m0["task_outcomes"]["measured"] is False

    # Record event with secret in description and summary_only privacy mode
    tid, eid = store.record_retrieval_event(
        repo_id="r1",
        task_description="Fix key sk-12345678901234567890123456789012\nsecond line secret",
        source="mcp",
        engine="repo_intel",
        status="success",
        token_budget=2000,
        tokens_used=450,
        selected_files=["src/app/service.py"],
        selected_entities=[{"node_id": "n1", "qualified_name": "Calculator", "kind": "class", "file_path": "src/app/service.py", "start_line": 4, "end_line": 6, "score": 0.9, "reason": "direct match"}],
        relationships=[],
        duration_ms=12.5,
        rendered_context="secret context",
        privacy_mode="summary_only",
        store_snapshot=True,
    )
    assert tid.startswith("task_") and eid.startswith("evt_")
    det = store.get_task_detail(tid)
    assert det is not None
    assert "second line secret" not in det["description_safe"]
    assert "sk-12345678901234567890123456789012" not in det["description_safe"]
    ctx = store.get_task_context(tid)
    assert ctx is not None and ctx["rendered_context"] is None  # summary_only skips snapshot

    m1 = store.compute_metrics("r1")
    assert m1["retrieval"]["retrieval_count"] == 1
    assert m1["retrieval"]["avg_tokens_used"] == 450.0
    assert m1["ground_truth_quality"]["measured"] is False

    # Record many events then prune
    for i in range(15):
        store.record_retrieval_event(
            repo_id="r1",
            task_description=f"Task {i}",
            source="studio",
            engine="repo_intel",
            status="success",
            token_budget=1000,
            tokens_used=100,
            selected_files=[],
            selected_entities=[],
            relationships=[],
            duration_ms=1.0,
        )
    removed = store.prune_old_events(retention_days=30, max_events=10)
    assert removed >= 6
    items, total = store.list_tasks("r1", limit=50)
    assert total == 10 and len(items) == 10


def test_service_lifecycle_unindexed_then_indexed(tmp_path: Path) -> None:
    repo = _make_sample_repo(tmp_path)
    svc = GraphLoxProductService(repo)

    # Unindexed summary & context fail gracefully
    s0 = svc.get_repository_summary()
    assert s0["indexed"] is False
    c0 = svc.get_task_context("fix Calculator compute_total", token_budget=1000)
    assert c0["status"] == "failed"
    assert c0["warnings"]

    # Init + full index + incremental index
    init_res = svc.init_repository()
    assert init_res["status"] == "initialized"
    assert Path(init_res["config_path"]).is_file()
    assert Path(init_res["gitignore_path"]).is_file()

    idx1 = svc.index_repository(force_full=True)
    assert idx1["status"] == "success"
    assert idx1["mode"] == "full_rebuild"
    assert idx1["files_indexed"] >= 3
    assert idx1["symbols_count"] >= 3

    idx2 = svc.index_repository(force_full=False)
    assert idx2["mode"] == "incremental"

    # Search, symbols, details, dependencies, related files, graph aggregation
    hits = svc.search_code_graph("add_numbers")
    assert hits["total"] >= 1
    assert all(".env" not in (h.get("file_path") or "") for h in hits["results"])

    syms = svc.list_symbols(query="Calculator")
    assert syms["total"] >= 1
    calc_id = syms["items"][0]["node_id"]

    det = svc.get_symbol_details(calc_id)
    assert det["found"] is True
    assert det["source"] is not None

    dep = svc.get_dependencies(calc_id)
    assert dep["found"] is True

    rel = svc.get_related_files("src/app/service.py")
    assert rel["found"] is True

    g_mod = svc.get_graph_data(level="module")
    assert g_mod["level"] == "module"
    assert g_mod["total_nodes"] >= 1

    # Context retrieval persists telemetry
    ctx = svc.get_task_context("Fix Calculator compute_total calling add_numbers", token_budget=1500, source="mcp")
    assert ctx["status"] == "success"
    assert ctx["tokens_used"] <= 1500
    assert ctx["selected_files"]
    hist = svc.get_task_history()
    assert hist["total"] >= 2  # failed unindexed attempt + successful retrieval

    doc = svc.doctor()
    assert doc["healthy"] is True


def test_mcp_stdio_protocol_and_all_ten_tools(tmp_path: Path) -> None:
    repo = _make_sample_repo(tmp_path)
    svc = GraphLoxProductService(repo)
    svc.init_repository()
    server = GraphLoxProductMCPServer(svc)

    # Handshake + list + notification
    messages = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "ping"},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/list"},
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "index_repository", "arguments": {"force_full": True}}},
        {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "get_repository_summary", "arguments": {}}},
        {"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "search_code_graph", "arguments": {"query": "add_numbers"}}},
        {"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "get_graph_data", "arguments": {"level": "module"}}},
        {"jsonrpc": "2.0", "id": 8, "method": "tools/call", "params": {"name": "get_task_context", "arguments": {"task_description": "Fix add_numbers", "token_budget": 1000}}},
        {"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": {"name": "get_context_metrics", "arguments": {}}},
        {"jsonrpc": "2.0", "id": 10, "method": "tools/call", "params": {"name": "get_task_history", "arguments": {"limit": 10}}},
        {"jsonrpc": "2.0", "id": 11, "method": "tools/call", "params": {"name": "get_dependencies", "arguments": {"symbol_or_file": "../etc/passwd"}}},
        {"jsonrpc": "2.0", "id": 12, "method": "tools/call", "params": {"name": "nonexistent_tool", "arguments": {}}},
    ]
    in_buf = io.StringIO("\n".join(json.dumps(m) for m in messages) + "\n")
    out_buf = io.StringIO()
    server.serve_stdio(stdin=in_buf, stdout=out_buf)

    responses = [json.loads(line) for line in out_buf.getvalue().splitlines() if line.strip()]
    by_id = {r["id"]: r for r in responses}
    assert len(responses) == 12  # notification emits no response

    tool_names = {t["name"] for t in by_id[3]["result"]["tools"]}
    expected = {
        "index_repository", "get_repository_summary", "search_code_graph",
        "get_symbol_details", "get_dependencies", "get_task_context",
        "get_related_files", "get_graph_data", "get_context_metrics", "get_task_history",
    }
    assert tool_names == expected
    assert by_id[4]["result"]["isError"] is False
    assert by_id[5]["result"]["isError"] is False
    assert by_id[6]["result"]["structuredContent"]["total"] >= 1
    assert by_id[8]["result"]["structuredContent"]["status"] == "success"
    assert by_id[9]["result"]["structuredContent"]["ground_truth_quality"]["measured"] is False
    assert by_id[11]["result"]["isError"] is True  # traversal rejected!
    assert by_id[12]["result"]["isError"] is True  # unknown tool!


def test_local_api_routes_and_live_http_server(tmp_path: Path) -> None:
    repo = _make_sample_repo(tmp_path)
    svc = GraphLoxProductService(repo)
    svc.init_repository()
    router = GraphLoxLocalAPIRouter(svc)

    # Refuse non-localhost binding
    with pytest.raises(ValueError, match="non-localhost"):
        create_local_http_server(svc, host="0.0.0.0", port=0)

    # Router checks across all 16 endpoints + config
    st, health = router.dispatch("GET", "/api/health")
    assert st == 200 and health["status"] == "ok"

    st, idx_res = router.dispatch("POST", "/api/index", body={"force_full": True})
    assert st == 200 and idx_res["status"] == "success"

    assert router.dispatch("GET", "/api/repository")[0] == 200
    assert router.dispatch("GET", "/api/repository/stats")[0] == 200
    assert router.dispatch("GET", "/api/graph", "level=module")[0] == 200
    assert router.dispatch("GET", "/api/graph", "module=../etc")[0] == 403
    assert router.dispatch("GET", "/api/graph/nodes", "level=file")[0] == 200
    assert router.dispatch("GET", "/api/graph/edges", "level=module")[0] == 200

    st, syms = router.dispatch("GET", "/api/symbols", "q=Calculator")
    assert st == 200 and syms["total"] >= 1
    sid = syms["items"][0]["node_id"]
    assert router.dispatch("GET", f"/api/graph/nodes/{sid}")[0] == 200
    assert router.dispatch("GET", f"/api/symbols/{sid}")[0] == 200
    assert router.dispatch("GET", f"/api/dependencies/{sid}")[0] == 200
    assert router.dispatch("GET", "/api/symbols/does-not-exist")[0] == 404

    st, ret = router.dispatch("POST", "/api/tasks/retrieve", body={"task_description": "Fix Calculator", "token_budget": 1000})
    assert st == 200 and ret["status"] == "success"
    tid = ret["task_id"]

    assert router.dispatch("GET", "/api/tasks")[0] == 200
    assert router.dispatch("GET", f"/api/tasks/{tid}")[0] == 200
    assert router.dispatch("GET", f"/api/tasks/{tid}/context")[0] == 200
    assert router.dispatch("GET", "/api/metrics")[0] == 200
    assert router.dispatch("PATCH", "/api/config", body={"default_context_budget": 2048})[0] == 200
    assert router.dispatch("GET", "/api/config")[1]["default_context_budget"] == 2048

    # Live HTTP server serves Studio UI HTML + API JSON
    srv = create_local_http_server(svc, host="127.0.0.1", port=0)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as r:
            html = r.read().decode("utf-8")
            assert r.status == 200 and "GraphLox Studio" in html
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=5) as r:
            data = json.loads(r.read().decode("utf-8"))
            assert r.status == 200 and data["indexed"] is True
        # Traversal over HTTP rejected
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/../pyproject.toml", timeout=5)
        assert exc_info.value.code in (403, 404)
    finally:
        srv.shutdown()
        srv.server_close()


def test_cli_product_commands_end_to_end(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    repo = _make_sample_repo(tmp_path)
    assert cli_main(["init", "--root", str(repo), "--format", "json"]) == 0
    init_out = json.loads(capsys.readouterr().out)
    assert init_out["status"] == "initialized"
    assert Path(init_out["config_path"]).is_file()

    assert cli_main(["index", "--product", "--full", "--root", str(repo), "--format", "json"]) == 0
    idx_out = json.loads(capsys.readouterr().out)
    assert idx_out["status"] == "success"

    assert cli_main(["status", "--root", str(repo), "--format", "json"]) == 0
    st_out = json.loads(capsys.readouterr().out)
    assert st_out["repository"]["indexed"] is True
    assert st_out["metrics"]["ground_truth_quality"]["measured"] is False

    assert cli_main(["inspect", "--product", "--root", str(repo), "--format", "json"]) == 0
    ins_out = json.loads(capsys.readouterr().out)
    assert ins_out["files_indexed"] >= 3

    assert cli_main(["doctor", "--root", str(repo), "--format", "json"]) == 0
    doc_out = json.loads(capsys.readouterr().out)
    assert doc_out["healthy"] is True


def test_stabilization_regressions_mcp_security_privacy_and_hybrid(tmp_path: Path) -> None:
    from graphlox.studio_product.security_util import redact_secrets

    # Enhanced secret scrubbing covers DB URLs, env assignments, and additional token prefixes
    raw = (
        "postgres://admin:supersecretpw123@db.local:5432/app "
        "AWS_SECRET_ACCESS_KEY=wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY "
        "github_pat_11ABCDEF1234567890abcdef123456 "
        "xoxb-1234567890-abcdef "
        "hf_1234567890abcdefghijklmnop"
    )
    scrubbed = redact_secrets(raw)
    for leak in ("supersecretpw123", "wJalrXUtnFEMI", "github_pat_11ABCDEF", "xoxb-1234567890", "hf_1234567890"):
        assert leak not in scrubbed

    repo = _make_sample_repo(tmp_path)
    (repo / "src" / "app" / "db.py").write_text(
        'DB_URL = "postgres://app:ultra_secret_db_pw@db.internal/main"\ndef get_db_url():\n    return DB_URL\n',
        encoding="utf-8",
    )
    svc = GraphLoxProductService(repo)
    svc.init_repository()
    server = GraphLoxProductMCPServer(svc)

    # 1. Protocol version negotiation rejects unsupported versions and returns a supported one
    neg = server.handle_request(
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "1999-01-01"}}
    )
    assert neg is not None and neg["result"]["protocolVersion"] == "2025-03-26"

    # 2. Pre-index get_task_context marks isError=True
    unidx = server.call_tool("get_task_context", {"task_description": "find db"})
    assert unidx["isError"] is True
    assert unidx["structuredContent"]["status"] == "failed"

    # 3. Unknown args (additionalProperties: false) & float int args rejected
    assert server.call_tool("search_code_graph", {"query": "add", "unknown_arg": 1})["isError"] is True
    assert server.call_tool("search_code_graph", {"query": "add", "limit": 2.9})["isError"] is True

    # 4. Index + verify DB password scrubbed in service, MCP, and telemetry snapshot
    svc.index_repository(force_full=True)
    ctx = svc.get_task_context("inspect get_db_url DB_URL", token_budget=1500, source="api")
    assert ctx["status"] == "success"
    assert "ultra_secret_db_pw" not in ctx["context"]
    snap = svc.telemetry.get_task_context(ctx["task_id"])
    assert snap is not None and snap["rendered_context"] is not None
    assert "ultra_secret_db_pw" not in snap["rendered_context"]

    # 5. hybrid_v27 routing actually executes HybridRepoIntelligenceEngine
    hctx = svc.get_task_context("Calculator compute_total", token_budget=1200, engine_override="hybrid_v27")
    assert hctx["engine"] == "hybrid_v27"
    assert hctx["status"] == "success"

    # 6. Local API rejects absolute paths outside repo & spoofed Host header (DNS rebinding guard)
    router = GraphLoxLocalAPIRouter(svc)
    assert router.dispatch("GET", "/api/graph", "module=/etc")[0] == 403
    assert router.dispatch("GET", "/api/graph/nodes", "module=/etc")[0] == 403

    srv = create_local_http_server(svc, host="127.0.0.1", port=0)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{port}/api/health", headers={"Host": "evil.attacker.com"})
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(req, timeout=5)
        assert exc_info.value.code == 403
    finally:
        srv.shutdown()
        srv.server_close()

    # 7. Privacy modes with a real matching query
    for mode, expect_snap in (("redacted", True), ("summary_only", False), ("full", True)):
        svc.update_config({"telemetry_privacy_mode": mode})
        r = svc.get_task_context("Calculator compute_total\nsecond line", token_budget=1000, source="api")
        sn = svc.telemetry.get_task_context(r["task_id"])
        assert bool(sn and sn["rendered_context"]) is expect_snap
        td = svc.telemetry.get_task_detail(r["task_id"])
        assert td is not None
        if mode == "summary_only":
            assert "second line" not in td["description_safe"]
        else:
            assert "second line" in td["description_safe"]


def test_product_version_consistency() -> None:
    import re
    import tomllib

    import graphlox
    from graphlox.studio_product.service import PRODUCT_VERSION

    root = Path(__file__).resolve().parents[3]
    pyproject = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    studio_pkg = json.loads((root / "studio" / "package.json").read_text(encoding="utf-8"))
    npm_pkg = json.loads((root / "packages" / "npm-graphlox" / "package.json").read_text(encoding="utf-8"))

    assert re.fullmatch(r"\d+\.\d+\.\d+", PRODUCT_VERSION)
    assert graphlox.__version__ == PRODUCT_VERSION
    assert pyproject["project"]["version"] == PRODUCT_VERSION
    assert studio_pkg["version"] == PRODUCT_VERSION
    assert npm_pkg["version"] == PRODUCT_VERSION


def test_studio_open_port_selection_reuse_and_new_endpoints(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    import socket
    from graphlox.studio_product.local_api import (
        find_running_studio_url,
        open_browser_safe,
        select_available_port,
        serve_local_api,
    )

    repo = _make_sample_repo(tmp_path)
    svc = GraphLoxProductService(repo)
    svc.init_repository()
    svc.index_repository(force_full=True)
    router = GraphLoxLocalAPIRouter(svc)

    # New endpoints: /api/doctor, /api/related-files/{id}, /api/index/status, stats breakdowns
    st, doc = router.dispatch("GET", "/api/doctor")
    assert st == 200 and doc["healthy"] is True

    st, idx_st = router.dispatch("GET", "/api/index/status")
    assert st == 200 and idx_st["in_progress"] is False

    st, stats = router.dispatch("GET", "/api/repository/stats")
    assert st == 200
    assert isinstance(stats["nodes_by_kind"], dict) and stats["nodes_by_kind"]
    assert isinstance(stats["edges_by_kind"], dict)
    assert stats["last_index_duration_ms"] is not None

    st, rel = router.dispatch("GET", "/api/related-files/src/app/service.py")
    assert st == 200 and rel["found"] is True
    assert router.dispatch("GET", "/api/related-files/../../etc/passwd")[0] == 403
    assert router.dispatch("GET", "/api/related-files/nonexistent_sym_xyz")[0] == 404

    # Port selection avoids occupied port
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as occupied:
        occupied.bind(("127.0.0.1", 0))
        busy_port = occupied.getsockname()[1]
        occupied.listen(1)
        picked = select_available_port("127.0.0.1", busy_port, max_scan=20)
        assert picked != busy_port and picked > 0

    # Duplicate-instance detection & reuse via serve_local_api
    srv = create_local_http_server(svc, host="127.0.0.1", port=0)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        found_same = find_running_studio_url("127.0.0.1", port, repo)
        assert found_same == f"http://127.0.0.1:{port}"
        found_other = find_running_studio_url("127.0.0.1", port, tmp_path)
        assert found_other is None

        # Studio SPA serves all 8 views + EVLOX attribution
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as r:
            html = r.read().decode("utf-8")
            for label in ("Code Graph", "Dependencies", "Task Context", "Context Metrics", "Task History", "EVLOX"):
                assert label in html

        # Calling serve_local_api on same port reuses running instance and returns immediately
        serve_local_api(svc, host="127.0.0.1", port=port, open_browser=False)
        out = capsys.readouterr().out
        assert "already running" in out
    finally:
        srv.shutdown()
        srv.server_close()

    # Browser-open failure is handled safely without raising
    import webbrowser

    monkeypatch.setattr(webbrowser, "open", lambda _u: (_ for _ in ()).throw(RuntimeError("no display")))
    assert open_browser_safe("http://127.0.0.1:8765") is False


def test_adaptive_context_optimizer_and_cost_accounting(tmp_path: Path) -> None:
    from graphlox.studio_product.adaptive_context import (
        calculate_provider_cost,
        deduplicate_relationships,
        deduplicate_snippets,
        estimate_adaptive_budget,
    )

    # 1. Adaptive budget adapts to task complexity
    b_min, _ = estimate_adaptive_budget("explain add_numbers", 4000, mode="adaptive")
    b_deep, _ = estimate_adaptive_budget("refactor cross-module architecture and trace workflow", 4000, mode="adaptive")
    assert b_min < b_deep <= 4000

    # 2. Safe span deduplication preserves wider enclosing span & removes duplicates
    snips = [
        {"node_id": "n1", "file_path": "a.py", "start_line": 1, "end_line": 30},
        {"node_id": "n1", "file_path": "a.py", "start_line": 1, "end_line": 30},
        {"node_id": "n2", "file_path": "a.py", "start_line": 5, "end_line": 15},
    ]
    deduped, removed = deduplicate_snippets(snips)
    assert len(deduped) == 1 and removed == 2

    rels, r_rem = deduplicate_relationships([
        {"source": "a", "relationship": "calls", "target": "b"},
        {"source": "a", "relationship": "calls", "target": "b"},
    ])
    assert len(rels) == 1 and r_rem == 1

    # 3. Provider cost accounting handles cache tokens & unknown models without fabricating
    c_known = calculate_provider_cost(
        model="claude-sonnet-5-6",
        input_tokens=10_000,
        output_tokens=2_000,
        cache_creation_tokens=4_000,
        cache_read_tokens=20_000,
    )
    assert c_known["priced"] is True
    assert c_known["total_cost_usd"] == round(0.02 + 0.02 + 0.01 + 0.002, 8)

    c_unknown = calculate_provider_cost(model="unknown-model-xyz", input_tokens=100, output_tokens=50)
    assert c_unknown["priced"] is False and c_unknown["total_cost_usd"] is None

    # 4. End-to-end adaptive optimization, cache reuse + invalidation, and /api/cost-optimization
    repo = _make_sample_repo(tmp_path)
    svc = GraphLoxProductService(repo)
    svc.init_repository()
    svc.index_repository(force_full=True)
    assert svc.telemetry.schema_version() == 2

    # Before any provider usage -> unavailable (NEVER fabricated as 0!)
    s0 = svc.get_cost_optimization_summary()
    assert s0["overview"]["provider_input_tokens"] is None
    assert s0["overview"]["actual_api_cost_usd"] is None
    assert s0["cost_comparison"]["available"] is False

    # Adaptive retrieval + cache hit + invalidation on file edit
    r1 = svc.get_adaptive_task_context("Explain add_numbers", token_budget=2000, mode="adaptive")
    r2 = svc.get_adaptive_task_context("Explain add_numbers", token_budget=2000, mode="adaptive")
    assert r1["optimization"]["cache_reused"] is False
    assert r2["optimization"]["cache_reused"] is True
    assert r1["optimization"]["stable_prefix_sha256"] == r2["optimization"]["stable_prefix_sha256"]

    (repo / "src" / "app" / "math_ops.py").write_text(
        (repo / "src" / "app" / "math_ops.py").read_text(encoding="utf-8") + "\n# changed\n",
        encoding="utf-8",
    )
    r3 = svc.get_adaptive_task_context("Explain add_numbers", token_budget=2000, mode="adaptive")
    assert r3["optimization"]["cache_reused"] is False  # stale cache strictly invalidated!

    # Record matched baseline + graphlox provider usage via Local API
    router = GraphLoxLocalAPIRouter(svc)
    assert router.dispatch("POST", "/api/cost-optimization/usage", body={
        "provider": "anthropic", "model": "claude-sonnet-5-6", "condition": "baseline",
        "input_tokens": 50000, "output_tokens": 10000, "experiment_id": "exp_1",
        "measurement_source": "imported_usage",
    })[0] == 200
    assert router.dispatch("POST", "/api/cost-optimization/usage", body={
        "provider": "anthropic", "model": "claude-sonnet-5-6", "condition": "graphlox",
        "input_tokens": 30000, "output_tokens": 8000, "cache_read_tokens": 10000, "experiment_id": "exp_1",
        "measurement_source": "imported_usage",
    })[0] == 200
    st, summary = router.dispatch("GET", "/api/cost-optimization")
    assert st == 200
    assert summary["cost_comparison"]["available"] is True
    assert summary["cost_comparison"]["cost_reduction_pct"] > 0
    assert summary["context_optimization"]["available"] is True


def test_v031_compact_mcp_schemas_prompt_caching_and_idempotent_usage(tmp_path: Path) -> None:
    from graphlox.studio_product.adaptive_context import (
        build_anthropic_cached_payload,
        classify_task_category,
    )

    repo = _make_sample_repo(tmp_path)
    svc = GraphLoxProductService(repo)
    svc.init_repository()
    svc.index_repository(force_full=True)

    # 1. Lean MCP tool profiles: full (10) vs compact (5)
    mcp_full = GraphLoxProductMCPServer(svc, tool_profile="full")
    mcp_compact = GraphLoxProductMCPServer(svc, tool_profile="compact")
    assert len(mcp_full.list_tools()) == 10
    assert len(mcp_compact.list_tools()) == 5
    full_sz = len(json.dumps(mcp_full.list_tools(), separators=(",", ":")))
    comp_sz = len(json.dumps(mcp_compact.list_tools(), separators=(",", ":")))
    assert comp_sz < full_sz

    # 2. Compact MCP wire text removes indented JSON bloat while preserving file paths
    resp = mcp_compact.handle_request({
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": "get_task_context", "arguments": {"task_description": "Explain add_numbers in math_ops.py", "mode": "adaptive"}},
    })
    assert resp is not None and resp["result"]["isError"] is False
    wire_txt = resp["result"]["content"][0]["text"]
    pretty_json = json.dumps(resp["result"]["structuredContent"], indent=2, sort_keys=True)
    assert wire_txt.startswith("[graphlox ")
    assert len(wire_txt) < len(pretty_json)
    assert "math_ops.py" in wire_txt

    # 3. Task-category classification
    assert classify_task_category("Trace URL routing and urlpatterns reverse()") == "api_route_tracing"
    assert classify_task_category("Find relevant unit tests for auth") == "test_discovery"
    assert classify_task_category("Analyze change impact of adding a new option") == "change_impact"

    # 4. Anthropic prompt caching payload builder
    built = build_anthropic_cached_payload(
        model="claude-sonnet-5-6",
        system_prompt="You are a coding agent. " * 40,
        stable_repo_prefix=wire_txt * 4,
        dynamic_task_prompt="Explain add_numbers",
        tools=mcp_compact.list_tools(),
    )
    assert built["cache_metadata"]["breakpoints_count"] == 3
    assert built["cache_metadata"]["provider_verified"] is False
    assert built["payload"]["system"][0]["cache_control"] == {"type": "ephemeral"}

    # 5. Idempotent request_id deduplication prevents double-counting API spend
    u1 = svc.record_provider_usage(
        provider="anthropic", model="claude-sonnet-5-6",
        input_tokens=5000, output_tokens=500, request_id="msg_unique_001",
    )
    u2 = svc.record_provider_usage(
        provider="anthropic", model="claude-sonnet-5-6",
        input_tokens=5000, output_tokens=500, request_id="msg_unique_001",
    )
    assert u1["usage_id"] == u2["usage_id"]
    assert svc.get_cost_optimization_summary()["overview"]["provider_input_tokens"] == 5000

    # 6. Cross-task cache isolation
    r_a = svc.get_adaptive_task_context("Explain add_numbers in math_ops.py", mode="adaptive")
    r_b = svc.get_adaptive_task_context("Explain compute_total in service.py", mode="adaptive")
    assert r_b["optimization"]["cache_reused"] is False


def test_v032_acronym_symbols_fast_warm_cache_and_test_anchor_preservation(tmp_path: Path) -> None:
    from graphlox.studio_product.adaptive_context import _extract_query_signals

    # 1. Acronym-prefixed CamelCase symbols must be extracted
    sig = _extract_query_signals("Trace WSGIHandler, URLResolver, SQLCompiler, ASGIHandler, and HttpRequest")
    syms = set(sig["symbols"])
    assert {"WSGIHandler", "URLResolver", "SQLCompiler", "ASGIHandler", "HttpRequest"}.issubset(syms)

    # 2. Fast pre-retrieval warm cache & strict invalidation on file edit
    repo = _make_sample_repo(tmp_path)
    (repo / "tests").mkdir(exist_ok=True)
    (repo / "tests" / "test_math_ops.py").write_text(
        "from app.math_ops import add_numbers\ndef test_add():\n    assert add_numbers(1, 2) == 3\n",
        encoding="utf-8",
    )
    svc = GraphLoxProductService(repo)
    svc.init_repository()
    svc.index_repository(force_full=True)
    r1 = svc.get_adaptive_task_context("Explain add_numbers in math_ops.py and find test_math_ops", mode="adaptive")
    r2 = svc.get_adaptive_task_context("Explain add_numbers in math_ops.py and find test_math_ops", mode="adaptive")
    assert r1["optimization"]["cache_reused"] is False
    assert r2["optimization"]["cache_reused"] is True
    assert r2["duration_ms"] < 50.0  # fast warm cache bypasses _engine.context()!
    assert any("test_math_ops.py" in f for f in r1["selected_files"])


