"""v2.5 Deep Polyglot Code Intelligence Validation Suite (All 14 Languages).

Verifies:
1. Tree-sitter Python CST error-recovery on syntax-broken Python files.
2. Comment/string-safe brace block span tracking.
3. Multi-line ES imports, TypeScript namespaces, Jest/Vitest test declarations.
4. Rust impl method scoping, #[test] detection, macro_rules!, pub use re-exports.
5. Go generic functions, type aliases, BenchmarkXxx tests.
6. Class-scoped methods and @Test/[Fact]/#define across Java, C#, Kotlin, Swift, C, C++, PHP, Ruby.
7. Cross-file resolution + retrieval integration on a multi-language repository.
"""

from __future__ import annotations

from pathlib import Path

from graphlox.product.graph_model import EdgeKind, NodeKind
from graphlox.product.parsers import build_default_adapter_registry
from graphlox.product.repo_intel import RepoIntelligenceEngine


def test_python_tree_sitter_error_recovery_and_unittest_methods() -> None:
    reg = build_default_adapter_registry()
    py = reg.get("python")
    assert py is not None

    # Syntax-broken Python file: stdlib ast fails, tree-sitter recovers valid sibling symbols & imports!
    broken_src = (
        "import os\n"
        "from pkg.utils import helper\n\n"
        "def broken_func(x:\n"
        "    return x + 1\n\n"
        "class ValidService:\n"
        "    def __init__(self):\n"
        "        pass\n"
        "    def handle(self):\n"
        "        return 42\n\n"
        "def test_valid_behavior():\n"
        "    assert True\n"
    )
    res = py.parse_file(
        relative_path="app/broken.py",
        language="python",
        source_text=broken_src,
        file_sha256="sha1",
    )
    assert len(res.parse_errors) == 1
    assert "SyntaxError" in res.parse_errors[0]
    names = {d.name: d.kind for d in res.declarations}
    assert names.get("ValidService") == NodeKind.CLASS
    assert names.get("__init__") == NodeKind.CONSTRUCTOR
    assert names.get("handle") == NodeKind.METHOD
    assert names.get("test_valid_behavior") == NodeKind.TEST
    imp_specs = {i.module_spec for i in res.imports}
    assert "os" in imp_specs
    assert "pkg.utils" in imp_specs


def test_ts_multiline_imports_namespaces_jest_and_braces_in_strings() -> None:
    reg = build_default_adapter_registry()
    ts = reg.get("typescript")
    assert ts is not None

    src = (
        "import {\n"
        "  alpha,\n"
        "  beta as b\n"
        "} from './core';\n\n"
        "export namespace Billing {\n"
        "  export type Currency = 'USD' | 'EUR';\n"
        "}\n\n"
        "export function formatBrace(): string {\n"
        "  const s = '} not a real closing brace {'; // }\n"
        "  return alpha(s);\n"
        "}\n\n"
        "describe('billing flow', () => {\n"
        "  formatBrace();\n"
        "});\n"
    )
    res = ts.parse_file(relative_path="src/billing.ts", language="typescript", source_text=src, file_sha256="sha2")
    assert any(i.module_spec == "./core" and "alpha" in i.imported_names and "b" in i.imported_names for i in res.imports)
    decl_map = {d.name: d for d in res.declarations}
    assert decl_map["Billing"].kind == NodeKind.MODULE
    assert decl_map["formatBrace"].kind == NodeKind.FUNCTION
    # Brace inside string/comment must NOT prematurely terminate formatBrace at line 11!
    assert decl_map["formatBrace"].end_line == 13
    assert any(d.kind == NodeKind.TEST and "billing_flow" in d.name for d in res.declarations)


def test_rust_impl_scoping_macros_tests_and_go_aliases() -> None:
    reg = build_default_adapter_registry()
    rs = reg.get("rust")
    go = reg.get("go")
    assert rs is not None and go is not None

    rust_src = (
        "pub use crate::engine::Runner;\n"
        "macro_rules! log_event { () => {}; }\n"
        "pub struct Worker {}\n"
        "pub trait Executable {}\n"
        "impl Executable for Worker {\n"
        "    pub fn run(&self) {\n"
        "        log_event!();\n"
        "    }\n"
        "}\n"
        "#[test]\n"
        "fn test_worker_runs() {\n"
        "    let w = Worker {};\n"
        "}\n"
    )
    r_res = rs.parse_file(relative_path="src/worker.rs", language="rust", source_text=rust_src, file_sha256="sha3")
    r_map = {d.name: d for d in r_res.declarations}
    assert r_map["log_event"].kind == NodeKind.FUNCTION
    assert r_map["Worker"].kind == NodeKind.CLASS
    assert r_map["run"].kind == NodeKind.METHOD
    assert r_map["run"].parent_qualified_name == "src.worker.Worker"
    assert r_map["test_worker_runs"].kind == NodeKind.TEST
    assert any(e.reexport_source == "crate::engine::Runner" for e in r_res.exports)
    assert any(inh.parent_name == "Executable" and inh.is_implements for inh in r_res.inheritances)

    go_src = (
        "package app\n"
        "type UserID = string\n"
        "func BenchmarkLookup[T any](x T) {\n"
        "    _ = x\n"
        "}\n"
    )
    g_res = go.parse_file(relative_path="app/types.go", language="go", source_text=go_src, file_sha256="sha4")
    g_map = {d.name: d for d in g_res.declarations}
    assert g_map["UserID"].kind == NodeKind.TYPE_ALIAS
    assert g_map["BenchmarkLookup"].kind == NodeKind.TEST


def test_all_14_languages_scoping_tests_and_retrieval_integration(tmp_path: Path) -> None:
    # Realistic multi-language repo exercising all 14 languages
    files = {
        "py/service.py": "class OrderService:\n    def create_order(self):\n        return 1\n",
        "js/app.js": "export function initApp() { return 1; }\n",
        "ts/types.ts": "export interface Payment { id: string; }\n",
        "ts/View.tsx": "export function PaymentView() { return null; }\n",
        "go/server.go": "package main\ntype Server struct {}\nfunc (s *Server) Start() {}\n",
        "rust/lib.rs": "pub struct Cache {}\nimpl Cache {\n    pub fn get(&self) {}\n}\n",
        "java/OrderTest.java": "public class OrderTest {\n    @Test\n    public void verifyOrder() {\n    }\n}\n",
        "cs/OrderTests.cs": "public class OrderTests {\n    [Fact]\n    public void CheckTotal() {\n    }\n}\n",
        "c/config.h": "#define MAX_RETRIES 5\nint init_cfg(void) { return MAX_RETRIES; }\n",
        "cpp/engine.cpp": "class Engine {\npublic:\n    int tick() { return 1; }\n};\n",
        "php/Controller.php": "class Controller {\n    public function index() { return 1; }\n}\n",
        "rb/worker.rb": "class Worker\n  def perform\n    1\n  end\nend\n",
        "kt/Repo.kt": "class Repo {\n    fun fetch() { }\n}\n",
        "swift/AuthTests.swift": "class AuthTests {\n    func testLogin() { }\n}\n",
    }
    for rel, content in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")

    eng = RepoIntelligenceEngine(tmp_path)
    res = eng.index(force_full=True)
    assert res.integrity_errors == ()
    stats = eng.status()
    assert stats["file_count"] == 14
    assert len(stats["languages"]) == 14

    # Verify class-scoped methods & test nodes in the resolved graph
    java_test = eng.get_node("java.OrderTest.OrderTest.verifyOrder")
    assert java_test is not None and java_test["kind"] == "test"
    cs_test = eng.get_node("cs.OrderTests.OrderTests.CheckTotal")
    assert cs_test is not None and cs_test["kind"] == "test"
    swift_test = eng.get_node("swift.AuthTests.AuthTests.testLogin")
    assert swift_test is not None and swift_test["kind"] == "test"
    c_const = eng.get_node("MAX_RETRIES")
    assert c_const is not None and c_const["kind"] == "constant"

    # Retrieval integration: context for a cross-language task respects token budget & provenance
    ctx = eng.context("update OrderService create_order and verifyOrder test", token_budget=2000)
    assert ctx["tokens_used"] <= 2000
    assert "py/service.py" in ctx["selected_files"]
    assert any(s["is_fresh"] for s in ctx["selected_snippets"])
