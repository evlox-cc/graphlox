"""Comprehensive tests for Polyglot Discovery, 14-Language Parsers, Cross-File Resolution,
Incremental Sync, Graph Integrity, CLI, and 11-Tool MCP Server (v2.2.0)."""

from __future__ import annotations

import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from graphlox.cli import main as cli_main
from graphlox.product import (
    PRODUCT_MCP_TOOLS,
    EdgeKind,
    EvidenceType,
    IncrementalSyncEngine,
    NodeKind,
    ProductMCPServer,
    RepoDiscovery,
    RepoGraphStore,
    RepoIntelligenceEngine,
    build_default_adapter_registry,
    make_node_id,
)


# =====================================================================
# 1. All 14 Priority Languages Fixture Tests + Malformed / Unsupported
# =====================================================================


@pytest.mark.parametrize(
    ("rel_path", "lang", "src", "expected_symbol"),
    [
        ("app.py", "python", "class Svc:\n    def run(self):\n        return 1\n", "Svc"),
        ("app.js", "javascript", "import { x } from './x';\nexport function runJs() { return x(); }\n", "runJs"),
        ("app.ts", "typescript", "export interface Pay { charge(): void; }\nexport class Stripe implements Pay { charge() {} }\n", "Stripe"),
        ("comp.tsx", "tsx", "export function RefundModal() { return null; }\n", "RefundModal"),
        ("main.go", "go", 'package main\nimport "fmt"\ntype Server struct{}\nfunc (s *Server) Handle() { fmt.Println() }\n', "Handle"),
        ("lib.rs", "rust", "use crate::pay::Charge;\npub trait Gateway {}\npub struct Stripe;\nimpl Gateway for Stripe {}\npub fn process() {}\n", "process"),
        ("App.java", "java", "import com.acme.Pay;\npublic class Billing extends BaseBilling {\n    public void charge() { helper(); }\n}\n", "Billing"),
        ("App.cs", "csharp", "using System;\npublic class OrderService : IOrderService {\n    public void Create() { Save(); }\n}\n", "OrderService"),
        ("util.c", "c", '#include "util.h"\nint compute_sum(int a, int b) { return a + b; }\n', "compute_sum"),
        ("engine.cpp", "cpp", '#include <vector>\nclass Engine : public BaseEngine {\n    void run() { step(); }\n};\n', "Engine"),
        ("Service.php", "php", "<?php\nuse App\\Pay;\nclass RefundService extends BaseService {\n    public function refund() { charge(); }\n}\n", "RefundService"),
        ("service.rb", "ruby", "require_relative 'base'\nclass Payment < Base\n  def process\n    charge()\n  end\nend\n", "Payment"),
        ("Service.kt", "kotlin", "import com.acme.Pay\nclass OrderSvc : BaseSvc {\n    fun createOrder() { save() }\n}\n", "OrderSvc"),
        ("Service.swift", "swift", "import Foundation\nprotocol Payable {}\nstruct Invoice: Payable {\n    func settle() { log() }\n}\n", "Invoice"),
    ],
)
def test_all_14_language_adapters_extract_declarations_and_spans(
    rel_path: str, lang: str, src: str, expected_symbol: str
) -> None:
    reg = build_default_adapter_registry()
    adapter = reg.get(lang)
    assert adapter is not None
    res = adapter.parse_file(
        relative_path=rel_path, language=lang, source_text=src, file_sha256="a" * 64
    )
    assert not res.parse_errors
    names = {d.name for d in res.declarations}
    assert expected_symbol in names
    for d in res.declarations:
        assert d.start_line >= 1 and d.end_line >= d.start_line


def test_malformed_python_and_unsupported_files_handled_safely(tmp_path: Path) -> None:
    (tmp_path / "broken.py").write_text("def bad(:\n    pass\n", encoding="utf-8")
    (tmp_path / "notes.unknownext").write_text("hello", encoding="utf-8")
    sync_res = IncrementalSyncEngine(tmp_path).sync(force_full=True)
    assert sync_res.integrity_errors == ()
    assert "broken.py" in sync_res.graph.file_hashes
    assert "notes.unknownext" not in sync_res.graph.file_hashes


# =====================================================================
# 2. Repository Discovery (.gitignore, symlinks, size cap, manifests)
# =====================================================================


def test_repo_discovery_gitignore_symlink_escape_and_manifests(tmp_path: Path) -> None:
    outside = tmp_path / "outside_secret.py"
    outside.write_text("SECRET = 1\n", encoding="utf-8")
    repo = tmp_path / "monorepo"
    (repo / "pkg_a").mkdir(parents=True)
    (repo / "ignored_dir").mkdir(parents=True)
    (repo / ".gitignore").write_text("ignored_dir/\n*.gen.py\n", encoding="utf-8")
    (repo / "pyproject.toml").write_text('[project]\nname = "mono-root"\n', encoding="utf-8")
    (repo / "pkg_a" / "package.json").write_text('{"name": "@mono/pkg-a", "dependencies": {"zod": "^3"}}', encoding="utf-8")
    (repo / "pkg_a" / "index.ts").write_text("export function ok() { return 1; }\n", encoding="utf-8")
    (repo / "ignored_dir" / "skip.py").write_text("def skip(): pass\n", encoding="utf-8")
    (repo / "auto.gen.py").write_text("X = 1\n", encoding="utf-8")
    os.symlink(outside, repo / "escape_link.py")

    disc = RepoDiscovery(max_file_size_bytes=5000).discover(repo)
    paths = {f.relative_path for f in disc.files}
    assert "pkg_a/index.ts" in paths
    assert "ignored_dir/skip.py" not in paths
    assert "auto.gen.py" not in paths
    assert "escape_link.py" not in paths  # symlink escaping repo root rejected!
    assert {m.kind for m in disc.manifests} >= {"python_pyproject", "js_package"}


# =====================================================================
# 3. Cross-File Resolution (Python + TypeScript tsconfig/barrels + Overrides)
# =====================================================================


def test_cross_file_resolution_imports_calls_overrides_routes_and_tsconfig(tmp_path: Path) -> None:
    repo = tmp_path / "poly_repo"
    (repo / "src" / "payments").mkdir(parents=True)
    (repo / "tests").mkdir(parents=True)

    # Python: base class, override, route, relative import, external dep, test link
    (repo / "src" / "payments" / "__init__.py").write_text("", encoding="utf-8")
    (repo / "src" / "payments" / "base.py").write_text(
        "class BaseGateway:\n"
        "    def charge(self, amount: int) -> bool:\n"
        "        return amount > 0\n",
        encoding="utf-8",
    )
    (repo / "src" / "payments" / "stripe_gw.py").write_text(
        "import requests\n"
        "from .base import BaseGateway\n\n"
        "class StripeGateway(BaseGateway):\n"
        "    def charge(self, amount: int) -> bool:\n"
        "        return amount > 0\n\n"
        '@app.post("/api/refund")\n'
        "def refund_endpoint(amount: int) -> bool:\n"
        "    gw = StripeGateway()\n"
        "    return gw.charge(amount)\n",
        encoding="utf-8",
    )
    (repo / "tests" / "test_stripe.py").write_text(
        "from src.payments.stripe_gw import refund_endpoint\n\n"
        "def test_refund():\n"
        "    assert refund_endpoint(10)\n",
        encoding="utf-8",
    )

    # TypeScript: tsconfig alias + barrel re-export + interface implements
    (repo / "tsconfig.json").write_text(
        '{"compilerOptions": {"baseUrl": ".", "paths": {"@pay/*": ["src/payments/*"]}}}\n',
        encoding="utf-8",
    )
    (repo / "src" / "payments" / "types.ts").write_text(
        "export interface Refunder { refund(): boolean; }\n", encoding="utf-8"
    )
    (repo / "src" / "payments" / "index.ts").write_text(
        "export * from './types';\n", encoding="utf-8"
    )
    (repo / "src" / "payments" / "client.ts").write_text(
        "import { Refunder } from '@pay/types';\n"
        "export class PayClient implements Refunder {\n"
        "    refund() { return true; }\n"
        "}\n",
        encoding="utf-8",
    )

    res = IncrementalSyncEngine(repo).sync(force_full=True)
    g = res.graph
    assert res.integrity_errors == ()

    edge_kinds = {e.kind for e in g.edges()}
    assert EdgeKind.IMPORTS in edge_kinds
    assert EdgeKind.IMPORTS_FROM in edge_kinds
    assert EdgeKind.INHERITS in edge_kinds
    assert EdgeKind.OVERRIDES in edge_kinds
    assert EdgeKind.IMPLEMENTS in edge_kinds
    assert EdgeKind.RE_EXPORTS in edge_kinds
    assert EdgeKind.DECLARES_ROUTE in edge_kinds
    assert EdgeKind.TESTS in edge_kinds
    assert EdgeKind.DEPENDS_ON in edge_kinds  # external 'requests'

    ext_names = {n.name for n in g.nodes() if n.kind == NodeKind.EXTERNAL_DEPENDENCY}
    assert "requests" in ext_names
    assert all(e.evidence_type in tuple(EvidenceType) for e in g.edges())


# =====================================================================
# 4. Incremental Sync Equivalence, Stable IDs & Dependency Widening
# =====================================================================


def test_incremental_sync_equivalence_stable_ids_and_widening(tmp_path: Path) -> None:
    repo = tmp_path / "inc_repo"
    repo.mkdir()
    (repo / "a.py").write_text("def helper():\n    return 1\n", encoding="utf-8")
    (repo / "b.py").write_text("from a import helper\n\ndef caller():\n    return helper()\n", encoding="utf-8")

    sync_eng = IncrementalSyncEngine(repo)
    r1 = sync_eng.sync(force_full=True)
    id_before = make_node_id("a.py", NodeKind.FUNCTION, "a.helper")
    assert r1.graph.get_node(id_before) is not None

    # Shift line numbers in a.py (add leading comments) -> node_id MUST stay identical!
    (repo / "a.py").write_text("# comment 1\n# comment 2\ndef helper():\n    return 2\n", encoding="utf-8")
    r2 = sync_eng.sync(force_full=False)
    assert r2.full_rebuild is False
    assert r2.files_reparsed == 1
    assert r2.files_reused_from_cache == 1
    assert "b.py" in r2.widened_dependents
    assert r2.graph.get_node(id_before) is not None
    assert r2.graph.get_node(id_before).start_line == 3

    # Compare incremental graph against clean full rebuild -> identical node & edge sets!
    r_full = IncrementalSyncEngine(repo).sync(force_full=True, persist=False)
    assert {n.node_id for n in r2.graph.nodes()} == {n.node_id for n in r_full.graph.nodes()}
    assert {e.edge_key for e in r2.graph.edges()} == {e.edge_key for e in r_full.graph.edges()}

    # Reload from atomic store succeeds
    loaded = RepoGraphStore(repo).load()
    assert loaded.validate_integrity() == []


# =====================================================================
# 5. CLI (`graphlox repo`) & All 11 MCP Tools + Concurrent Safety
# =====================================================================


def test_cli_repo_and_11_mcp_tools_concurrent(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = tmp_path / "mcp_repo"
    repo.mkdir()
    (repo / "math_ops.py").write_text("def add_tax(x: int) -> int:\n    return x + 5\n", encoding="utf-8")
    (repo / "billing.py").write_text(
        "from math_ops import add_tax\n\ndef compute_bill(x: int) -> int:\n    return add_tax(x)\n",
        encoding="utf-8",
    )
    (repo / "test_billing.py").write_text(
        "from billing import compute_bill\n\ndef test_bill():\n    assert compute_bill(10) == 15\n",
        encoding="utf-8",
    )

    # CLI init, index, status, context
    assert cli_main(["repo", "init", "--root", str(repo)]) == 0
    capsys.readouterr()
    assert cli_main(["repo", "index", "--root", str(repo)]) == 0
    idx_out = json.loads(capsys.readouterr().out)
    assert idx_out["integrity_errors"] == []
    assert cli_main(["repo", "context", "Fix compute_bill tax calculation", "--root", str(repo), "--budget", "2000"]) == 0
    ctx_out = json.loads(capsys.readouterr().out)
    assert ctx_out["tokens_used"] <= 2000
    assert "billing.py" in ctx_out["selected_files"]

    # MCP JSON-RPC 2.0 protocol + all 11 tools
    server = ProductMCPServer(repo)
    init_resp = json.loads(server.handle_jsonrpc(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize"})))
    assert init_resp["result"]["serverInfo"]["name"] == "graphlox-repo-intel"

    list_resp = json.loads(server.handle_jsonrpc(json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})))
    tool_names = {t["name"] for t in list_resp["result"]["tools"]}
    assert len(PRODUCT_MCP_TOOLS) == 12
    assert tool_names == {
        "graphlox_query",
        "graphlox_context",
        "graphlox_get_node",
        "graphlox_get_neighbors",
        "graphlox_callers",
        "graphlox_callees",
        "graphlox_importers",
        "graphlox_tests",
        "graphlox_path",
        "graphlox_affected",
        "graphlox_status",
        "graphlox_sync",
    }

    assert server.call_tool("graphlox_status")["integrity_ok"] is True
    assert len(server.call_tool("graphlox_query", {"query": "compute_bill"})["results"]) >= 1
    assert server.call_tool("graphlox_get_node", {"node": "add_tax"})["found"] is True
    assert server.call_tool("graphlox_get_neighbors", {"node": "compute_bill"})["found"] is True
    assert len(server.call_tool("graphlox_callers", {"node": "add_tax"})["callers"]) >= 1
    assert len(server.call_tool("graphlox_callees", {"node": "compute_bill"})["callees"]) >= 1
    assert len(server.call_tool("graphlox_importers", {"node": "math_ops.py"})["importers"]) >= 1
    assert len(server.call_tool("graphlox_tests", {"node": "billing.py"})["tests"]) >= 1
    assert server.call_tool("graphlox_path", {"source": "test_billing.py", "target": "add_tax"})["found"] is True
    assert server.call_tool("graphlox_affected", {"node": "add_tax"})["affected_count"] >= 1

    # Concurrent MCP calls
    with ThreadPoolExecutor(max_workers=4) as pool:
        futs = [
            pool.submit(server.call_tool, "graphlox_context", {"task": "Fix add_tax", "token_budget": 1500})
            for _ in range(8)
        ]
        for f in futs:
            r = f.result()
            assert r["tokens_used"] <= 1500
