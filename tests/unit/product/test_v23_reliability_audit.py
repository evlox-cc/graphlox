"""Independent v2.3 Reliability, Security, 18-Scenario Incremental Sync & Integrity Tests."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from graphlox.product import (
    EdgeKind,
    EvidenceType,
    GraphEdge,
    GraphNode,
    IncrementalSyncEngine,
    NodeKind,
    ProductMCPServer,
    RepoDiscovery,
    RepoGraph,
    RepoGraphStore,
    RepoIntelligenceEngine,
    make_node_id,
)


def _assert_graphs_equivalent(g1: RepoGraph, g2: RepoGraph, label: str) -> None:
    assert g1.validate_integrity() == [], f"{label}: g1 integrity errors"
    assert g2.validate_integrity() == [], f"{label}: g2 integrity errors"
    n1 = {(n.node_id, n.kind, n.qualified_name, n.file_path, n.start_line, n.end_line) for n in g1.nodes()}
    n2 = {(n.node_id, n.kind, n.qualified_name, n.file_path, n.start_line, n.end_line) for n in g2.nodes()}
    assert n1 == n2, f"{label}: node mismatch diff={n1 ^ n2}"
    e1 = {(e.source_id, e.target_id, e.kind, e.evidence_type) for e in g1.edges()}
    e2 = {(e.source_id, e.target_id, e.kind, e.evidence_type) for e in g2.edges()}
    assert e1 == e2, f"{label}: edge mismatch diff={e1 ^ e2}"


# =====================================================================
# Phase 3: Cross-File Resolution (Circular Imports, Ambiguity, Barrels)
# =====================================================================


def test_cross_file_circular_imports_and_ambiguous_calls_never_fabricated(tmp_path: Path) -> None:
    repo = tmp_path / "circ_repo"
    repo.mkdir()
    (repo / "a.py").write_text(
        "import b\ndef fn_a():\n    return b.fn_b()\n", encoding="utf-8"
    )
    (repo / "b.py").write_text(
        "import a\ndef fn_b():\n    return a.fn_a()\n", encoding="utf-8"
    )
    # Two unrelated modules define identically named `dup_op` -> caller does NOT import either
    (repo / "m1.py").write_text("def dup_op():\n    return 1\n", encoding="utf-8")
    (repo / "m2.py").write_text("def dup_op():\n    return 2\n", encoding="utf-8")
    (repo / "caller.py").write_text("def run():\n    return dup_op()\n", encoding="utf-8")

    res = IncrementalSyncEngine(repo).sync(force_full=True, persist=False)
    g = res.graph
    assert res.integrity_errors == ()
    # Circular IMPORTS edges both resolved cleanly
    imp_pairs = {
        (g.get_node(e.source_id).file_path, g.get_node(e.target_id).file_path)
        for e in g.edges()
        if e.kind == EdgeKind.IMPORTS
    }
    assert ("a.py", "b.py") in imp_pairs
    assert ("b.py", "a.py") in imp_pairs
    # Ambiguous dup_op call MUST NOT be arbitrarily resolved!
    caller_id = make_node_id("caller.py", NodeKind.FUNCTION, "caller.run")
    assert g.outgoing(caller_id, kinds={EdgeKind.CALLS}) == ()
    assert g.build_metadata.get("ambiguous_calls_skipped", 0) >= 1


# =====================================================================
# Phase 4: Storage Integrity, Multi-Evidence Folding & Corrupted Index
# =====================================================================


def test_storage_multi_evidence_folding_schema_check_and_corrupt_recovery(tmp_path: Path) -> None:
    g = RepoGraph(repo_root=str(tmp_path))
    n1 = GraphNode(make_node_id("a.py", NodeKind.FUNCTION, "a.f"), NodeKind.FUNCTION, "f", "a.f", "python", "a.py", 1, 3)
    n2 = GraphNode(make_node_id("b.py", NodeKind.FUNCTION, "b.g"), NodeKind.FUNCTION, "g", "b.g", "python", "b.py", 1, 3)
    g.add_node(n1)
    g.add_node(n2)
    g.add_edge(GraphEdge(n1.node_id, n2.node_id, EdgeKind.CALLS, EvidenceType.INFERRED, 0.7, "a.py", 2))
    g.add_edge(GraphEdge(n1.node_id, n2.node_id, EdgeKind.CALLS, EvidenceType.RESOLVED, 1.0, "a.py", 3))
    edges = g.outgoing(n1.node_id)
    assert len(edges) == 1
    assert edges[0].evidence_type == EvidenceType.RESOLVED
    assert len(edges[0].evidence_records) == 2

    # Atomic save + reload + corrupted JSON recovery in status() & sync()
    (tmp_path / "a.py").write_text("def f():\n    return 1\n", encoding="utf-8")
    eng = RepoIntelligenceEngine(tmp_path)
    eng.index(force_full=True)
    # Simulate interrupted write leaving a .tmp file -> original repo_graph.json remains valid!
    tmp_leftover = tmp_path / ".graphlox" / ".repo_graph.json.interrupted.tmp"
    tmp_leftover.write_text("{PARTIAL", encoding="utf-8")
    assert RepoGraphStore(tmp_path).load().validate_integrity() == []

    # Corrupt repo_graph.json -> status() must NOT crash; sync() must recover cleanly
    (tmp_path / ".graphlox" / "repo_graph.json").write_text("{BROKEN", encoding="utf-8")
    eng2 = RepoIntelligenceEngine(tmp_path)
    st = eng2.status()
    assert st["corrupted"] is True
    assert st["integrity_ok"] is False
    rec = eng2.sync()
    assert rec.full_rebuild is True
    assert rec.integrity_errors == ()


# =====================================================================
# Phase 5: 18 Incremental Sync Scenarios == Clean Full Rebuild
# =====================================================================


def test_18_incremental_sync_scenarios_match_clean_rebuild(tmp_path: Path) -> None:
    repo = tmp_path / "sync18"
    (repo / "pkg").mkdir(parents=True)
    (repo / "sub").mkdir(parents=True)
    (repo / "tests").mkdir(parents=True)

    subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.email", "t@e.com"], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "T"], check=True)

    (repo / "pyproject.toml").write_text('[project]\nname = "sync18"\n', encoding="utf-8")
    (repo / "tsconfig.json").write_text('{"compilerOptions":{"baseUrl":".","paths":{"@p/*":["pkg/*"]}}}\n', encoding="utf-8")
    (repo / "pkg" / "base.py").write_text("class Base:\n    def run(self): return 1\n", encoding="utf-8")
    (repo / "pkg" / "core.py").write_text("from pkg.base import Base\nclass Impl(Base):\n    def run(self): return 2\n", encoding="utf-8")
    (repo / "pkg" / "a.ts").write_text("export function alpha() { return 1; }\n", encoding="utf-8")
    (repo / "pkg" / "index.ts").write_text("export * from './a';\n", encoding="utf-8")
    (repo / "sub" / "extra.py").write_text("def extra(): return 0\n", encoding="utf-8")
    (repo / "tests" / "test_core.py").write_text("from pkg.core import Impl\ndef test_impl(): assert Impl().run() == 2\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "init"], check=True)

    sync_eng = IncrementalSyncEngine(repo)
    sync_eng.sync(force_full=True)

    def _verify(step_name: str) -> None:
        inc = sync_eng.sync(force_full=False)
        clean = IncrementalSyncEngine(repo).sync(force_full=True, persist=False)
        _assert_graphs_equivalent(inc.graph, clean.graph, step_name)

    # 1. Modify function + 2. Add function
    (repo / "pkg" / "base.py").write_text("class Base:\n    def run(self): return 10\n    def helper(self): return 20\n", encoding="utf-8")
    _verify("1_2_modify_and_add_fn")

    # 3. Delete function + 4. Rename function
    (repo / "pkg" / "base.py").write_text("class Base:\n    def run_v2(self): return 10\n", encoding="utf-8")
    _verify("3_4_delete_and_rename_fn")

    # 5. Rename file + 6. Move file
    (repo / "sub" / "extra.py").rename(repo / "pkg" / "extra_moved.py")
    _verify("5_6_rename_and_move_file")

    # 7. Change imports + 8. Change re-exports + 9. Change inheritance
    (repo / "pkg" / "core.py").write_text("import json\nclass Impl:\n    def run_v2(self): return 3\n", encoding="utf-8")
    (repo / "pkg" / "index.ts").write_text("export { alpha } from './a';\n", encoding="utf-8")
    _verify("7_8_9_imports_reexports_inheritance")

    # 10. Change tests + 11. Add dependency + 12. Remove dependency
    (repo / "tests" / "test_core.py").write_text("import math\nfrom pkg.core import Impl\ndef test_v2(): assert Impl().run_v2() == 3\n", encoding="utf-8")
    _verify("10_11_12_tests_and_deps")

    # 13. Change package manifest + 14. Change tsconfig aliases
    (repo / "pyproject.toml").write_text('[project]\nname = "sync18-renamed"\n', encoding="utf-8")
    (repo / "tsconfig.json").write_text('{"compilerOptions":{"baseUrl":".","paths":{"@lib/*":["pkg/*"]}}}\n', encoding="utf-8")
    _verify("13_14_manifests_and_tsconfig")

    # 15. Delete directory + 16. Change .gitignore
    (repo / "sub").rmdir()
    (repo / ".gitignore").write_text("pkg/extra_moved.py\n", encoding="utf-8")
    _verify("15_16_delete_dir_and_gitignore")

    # 17. Switch Git branches
    subprocess.run(["git", "-C", str(repo), "checkout", "-q", "-b", "feat"], check=True)
    (repo / "pkg" / "feat_mod.py").write_text("def feat_fn(): return 99\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", "pkg/feat_mod.py"], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "feat"], check=True)
    _verify("17_branch_feat")
    subprocess.run(["git", "-C", str(repo), "checkout", "-q", "-"], check=True)
    _verify("17_branch_back")


# =====================================================================
# Phase 8 & 10: Security Audit (No Code Exec, Redaction, Traversal, MCP Bounds)
# =====================================================================


def test_security_no_code_execution_secret_redaction_and_mcp_bounds(tmp_path: Path) -> None:
    repo = tmp_path / "sec_audit"
    repo.mkdir()
    pwn_marker = tmp_path / "PWNED.txt"
    # Malicious module-level side effect MUST NEVER be executed during indexing!
    (repo / "malicious.py").write_text(
        f'open({str(pwn_marker)!r}, "w").write("executed")\n'
        'SECRET_KEY = "sk-ant-api03-supersecretkey1234567890"\n'
        "def get_secret():\n"
        "    return SECRET_KEY\n",
        encoding="utf-8",
    )
    (repo / ".env").write_text("OPENAI_API_KEY=sk-proj-envsecret1234567890\n", encoding="utf-8")
    (repo / "cert.pem").write_text("-----BEGIN PRIVATE KEY-----\nABC\n-----END PRIVATE KEY-----\n", encoding="utf-8")
    (repo / "binary.py").write_bytes(b"\x00\x01\x02\x03def bad(): pass")

    disc = RepoDiscovery().discover(repo)
    discovered_paths = {f.relative_path for f in disc.files}
    assert ".env" not in discovered_paths
    assert "cert.pem" not in discovered_paths
    assert "binary.py" not in discovered_paths
    assert not pwn_marker.exists()

    eng = RepoIntelligenceEngine(repo)
    eng.index(force_full=True)
    assert not pwn_marker.exists()

    # Embedded secrets inside source code must be redacted in context output
    ctx = eng.context("get_secret SECRET_KEY", token_budget=2000)
    assert "sk-ant-api03" not in ctx["rendered_context"]
    assert "[REDACTED_SECRET]" in ctx["rendered_context"]

    # Tampered graph node with path traversal outside repo_root MUST be rejected
    evil_node = GraphNode(
        node_id="file_evil",
        kind=NodeKind.FILE,
        name="passwd",
        qualified_name="passwd",
        language="python",
        file_path="../../etc/passwd",
        start_line=1,
        end_line=5,
    )
    assert eng._extract_verified_snippet(evil_node, surrounding_lines=0, reason="test", score=1.0) is None

    # MCP argument bounds enforcement
    srv = ProductMCPServer(repo)
    with pytest.raises(ValueError, match="between 100 and 128000"):
        srv.call_tool("graphlox_context", {"task": "hello", "token_budget": -100})
    with pytest.raises(ValueError, match="between 100 and 128000"):
        srv.call_tool("graphlox_context", {"task": "hello", "token_budget": 99999999})
    with pytest.raises(ValueError, match="between 1 and 200"):
        srv.call_tool("graphlox_query", {"query": "hello", "top_k": -5})
    with pytest.raises(ValueError, match="between 1 and 10"):
        srv.call_tool("graphlox_affected", {"node": "get_secret", "max_depth": 999})
    with pytest.raises(ValueError, match="between 1 and 12"):
        srv.call_tool("graphlox_path", {"source": "get_secret", "target": "get_secret", "max_depth": 500})
