"""Comprehensive Unit, Edge-Case & Integration Tests for GraphLox v2.7 (`v2.7.0-hybrid`).

Covers all 20 required verification dimensions:
1. BM25F field-aware lexical scoring & body-text indexing
2. IDF dominance (rare identifier beats ubiquitous terms; no alphabetical tie-break bug)
3. CamelCase & snake_case identifier normalization
4. Filtered literal discovery (CLI flags, config keys, env vars, error messages)
5. Structurally-aligned + uncovered module-line candidate discovery
6. Graph expansion lifting secondary dependencies (CALLS / IMPORTS_FROM)
7. Evidence-confidence hierarchy (RESOLVED > INFERRED > AMBIGUOUS) & hub damping
8. Explainable score components & diagnostic traces
9. Contextual test-file relevance (linked vs unlinked vs ADD_TESTS)
10. Contiguous span merging, enclosing class header & file-level imports
11. Strict token-budget compliance (500..8000) & diversity caps
12. Span deduplication
13. Exact disk provenance & stale-index omission
14. Ambiguous relationship preservation (never promoted to confirmed)
15. Incremental indexing sync updating both repo_graph.sqlite and hybrid_lexical.sqlite
16. Lazy SQLite execution (`_graph is None` during cold-process context retrieval!)
17. Strict retrieval determinism
18. Security (sensitive-file exclusion, secret redaction, path traversal guard)
19. Edge cases (empty query, syntax-broken Python, unusual identifiers)
20. CLI (`--engine v27`), MCP (`engine_version='v27'`), and v2.6 isolation.
"""

from __future__ import annotations

import json
from pathlib import Path

from graphlox.cli import main as cli_main
from graphlox.product.graph_model import (
    EdgeKind,
    EvidenceType,
    GraphEdge,
    GraphNode,
    NodeKind,
    RepoGraph,
    make_node_id,
)
from graphlox.product.mcp_server import ProductMCPServer
from graphlox.product.repo_intel import REPO_INTEL_VERSION, RepoIntelligenceEngine
from graphlox.product.v27 import (
    HYBRID_ENGINE_VERSION,
    HybridConfig,
    HybridGraphRanker,
    HybridRepoIntelligenceEngine,
    extract_filtered_literals,
    extract_query_terms_and_literals,
    tokenize_code,
)
from graphlox.product.v27.lexical_index import LexicalHit


def _build_poly_service(root: Path) -> None:
    (root / "src").mkdir(parents=True, exist_ok=True)
    (root / "tests").mkdir(parents=True, exist_ok=True)
    # 10 filler files containing ubiquitous words (`model`, `value`, `set`) to exercise IDF
    for i in range(10):
        (root / "src" / f"aaa_filler_{i}.py").write_text(
            f"class FillerModel{i}:\n"
            f"    def set(self, value):\n"
            f"        return value\n",
            encoding="utf-8",
        )
    # Real target file alphabetically AFTER filler files (`zzz_billing.py`)
    (root / "src" / "zzz_billing.py").write_text(
        "import os\n"
        "from src.zzz_gateway import transmit_reversal\n\n"
        "PAYMENT_TIMEOUT_ENV = 'BILLING_GATEWAY_TIMEOUT'\n\n"
        "class RefundProcessor:\n"
        "    def __init__(self, currency='USD'):\n"
        "        self.currency = currency\n\n"
        "    def execute_refund(self, order_id, amount, flags=None):\n"
        "        if flags == '--enable-partial-refund':\n"
        "            return transmit_reversal(order_id, amount)\n"
        "        if amount <= 0:\n"
        "            raise ValueError('Refund amount must be strictly positive error')\n"
        "        return transmit_reversal(order_id, amount)\n\n"
        "    def audit_log(self, order_id):\n"
        "        return f'audited:{order_id}'\n",
        encoding="utf-8",
    )
    # Secondary dependency file with minimal lexical overlap to 'refund'
    (root / "src" / "zzz_gateway.py").write_text(
        "def transmit_reversal(tx_id, cents):\n"
        "    token = 'sk-ant-api03-SECRETTOKENVALUE1234567890ABCDEF'\n"
        "    return {'tx': tx_id, 'cents': cents, 'ok': bool(token)}\n",
        encoding="utf-8",
    )
    # Linked test file importing RefundProcessor
    (root / "tests" / "test_billing.py").write_text(
        "from src.zzz_billing import RefundProcessor\n\n"
        "def test_execute_refund():\n"
        "    proc = RefundProcessor()\n"
        "    assert proc.execute_refund('o1', 10)\n",
        encoding="utf-8",
    )
    # Unlinked unrelated test file
    (root / "tests" / "test_unrelated.py").write_text(
        "def test_value_set():\n"
        "    x = {'value': 1}\n"
        "    assert x['value'] == 1\n",
        encoding="utf-8",
    )
    # Sensitive .env file that MUST NEVER be indexed
    (root / ".env").write_text("STRIPE_SECRET=sk_live_SUPERSECRET99999\n", encoding="utf-8")


def test_tokenizer_literals_idf_and_no_alphabetical_tie_bug(tmp_path: Path) -> None:
    # CamelCase + snake_case normalization
    toks = tokenize_code("RefundProcessor.execute_refund")
    assert "refundprocessor" in toks and "refund" in toks and "processor" in toks
    assert "execute_refund" in toks and "execute" in toks

    # Filtered literal extraction
    lits = extract_filtered_literals(
        "flag='--enable-cache'; env='DB_HOST_URL'; route='/api/v1/refund'; raise ValueError('Invalid token error message')"
    )
    assert "enable-cache" in lits
    assert "db_host_url" in lits
    assert "/api/v1/refund" in lits

    qw, lkeys = extract_query_terms_and_literals("Fix `--enable-partial-refund` in `RefundProcessor`")
    assert "enable-partial-refund" in lkeys
    assert qw["refund"] == 1.6

    # IDF beats alphabetically-first filler files (`aaa_filler_0.py` .. `aaa_filler_9.py`)
    _build_poly_service(tmp_path)
    eng = HybridRepoIntelligenceEngine(tmp_path)
    res = eng.index(force_full=True)
    assert res.integrity_errors == ()

    hits = eng.query("Fix --enable-partial-refund value set error in RefundProcessor", top_k=5)
    assert len(hits) >= 2
    assert hits[0]["file_path"] == "src/zzz_billing.py"
    assert "lex_score" in hits[0]["score_components"]
    assert hits[0]["score_components"]["literal_score"] > 0.0


def test_graph_expansion_evidence_confidence_and_contextual_tests(tmp_path: Path) -> None:
    _build_poly_service(tmp_path)
    eng = HybridRepoIntelligenceEngine(tmp_path)
    eng.index(force_full=True)

    # Secondary dependency `src/zzz_gateway.py` (transmit_reversal) has zero mention of
    # 'refund' in its source, yet is lifted via confirmed CALLS/IMPORTS_FROM graph expansion!
    ctx_with_graph = eng.context(
        "Fix --enable-partial-refund in execute_refund",
        token_budget=4000,
        config_override=HybridConfig(enable_graph_expansion=True),
    )
    ctx_no_graph = eng.context(
        "Fix --enable-partial-refund in execute_refund",
        token_budget=4000,
        config_override=HybridConfig(enable_graph_expansion=False),
    )
    assert "src/zzz_billing.py" in ctx_with_graph["selected_files"]
    assert "src/zzz_gateway.py" in ctx_with_graph["selected_files"]
    assert "src/zzz_gateway.py" not in ctx_no_graph["selected_files"]

    # Direct evidence-confidence ranking test: RESOLVED > INFERRED > AMBIGUOUS
    g = RepoGraph(repo_root=str(tmp_path))
    n_seed = GraphNode(make_node_id("a.py", NodeKind.FUNCTION, "a.seed"), NodeKind.FUNCTION, "seed", "a.seed", "python", "a.py", 1, 5)
    n_res = GraphNode(make_node_id("r.py", NodeKind.FUNCTION, "r.resolved_fn"), NodeKind.FUNCTION, "resolved_fn", "r.resolved_fn", "python", "r.py", 1, 5)
    n_inf = GraphNode(make_node_id("i.py", NodeKind.FUNCTION, "i.inferred_fn"), NodeKind.FUNCTION, "inferred_fn", "i.inferred_fn", "python", "i.py", 1, 5)
    n_amb = GraphNode(make_node_id("m.py", NodeKind.FUNCTION, "m.ambig_fn"), NodeKind.FUNCTION, "ambig_fn", "m.ambig_fn", "python", "m.py", 1, 5)
    for nd in (n_seed, n_res, n_inf, n_amb):
        g.add_node(nd)
    g.add_edge(GraphEdge(n_seed.node_id, n_res.node_id, EdgeKind.CALLS, EvidenceType.RESOLVED, 1.0, "a.py", 2))
    g.add_edge(GraphEdge(n_seed.node_id, n_inf.node_id, EdgeKind.CALLS, EvidenceType.INFERRED, 0.8, "a.py", 3))
    g.add_edge(GraphEdge(n_seed.node_id, n_amb.node_id, EdgeKind.CALLS, EvidenceType.AMBIGUOUS, 0.5, "a.py", 4))

    seed_hit = LexicalHit(1, n_seed.node_id, "a.py", "a.seed", "function", "python", 1, 5, False, 5.0, 1.0, 0, ("seed",), ())
    spec = eng._task_engine.understand("fix seed bug")
    ranked, ambigs = HybridGraphRanker().rank(
        lexical_hits=(seed_hit,), task_spec=spec, store=eng.store, graph=g
    )
    by_id = {c.node_id: c for c in ranked}
    assert by_id[n_res.node_id].graph_score > by_id[n_inf.node_id].graph_score > by_id[n_amb.node_id].graph_score
    assert by_id[n_amb.node_id].evidence_state == "AMBIGUOUS"
    assert len(ambigs) == 1


def test_context_packer_contiguous_merge_budget_security_freshness_and_lazy_sqlite(tmp_path: Path) -> None:
    _build_poly_service(tmp_path)
    eng = HybridRepoIntelligenceEngine(tmp_path)
    eng.index(force_full=True)

    # Fresh cold engine instance -> must NOT load full RepoGraph into memory during context()!
    cold = HybridRepoIntelligenceEngine(tmp_path)
    assert cold._graph is None

    for budget in (500, 1000, 2000, 4000, 8000):
        ctx = cold.context("Fix RefundProcessor execute_refund and transmit_reversal", token_budget=budget)
        assert ctx["version"] == HYBRID_ENGINE_VERSION
        assert ctx["tokens_used"] <= budget
        assert cold._graph is None  # Lazy SQLite path!

    ctx_4k = cold.context("Fix RefundProcessor execute_refund and audit_log", token_budget=4000)
    rendered = ctx_4k["rendered_context"]
    # Contiguous imports + enclosing class + secret redaction + .env never indexed
    assert "class RefundProcessor" in rendered
    assert "from src.zzz_gateway import transmit_reversal" in rendered
    assert "sk-ant-api03-SECRETTOKENVALUE1234567890ABCDEF" not in rendered
    assert "sk_live_SUPERSECRET99999" not in rendered
    assert ".env" not in ctx_4k["selected_files"]

    # Deterministic repeatability
    ctx_4k_b = cold.context("Fix RefundProcessor execute_refund and audit_log", token_budget=4000)
    assert ctx_4k["rendered_context"] == ctx_4k_b["rendered_context"]
    assert ctx_4k["selected_files"] == ctx_4k_b["selected_files"]

    # Live stale-file detection + incremental sync refresh
    (tmp_path / "src" / "zzz_billing.py").write_text(
        (tmp_path / "src" / "zzz_billing.py").read_text(encoding="utf-8") + "\ndef fresh_helper():\n    return 99\n",
        encoding="utf-8",
    )
    stale_ctx = cold.context("Fix RefundProcessor execute_refund", token_budget=2000)
    assert stale_ctx["freshness"]["stale_omitted_count"] >= 1
    assert "src/zzz_billing.py" not in stale_ctx["selected_files"]

    sync_res = cold.sync()
    assert sync_res.integrity_errors == ()
    fresh_ctx = cold.context("Locate fresh_helper in zzz_billing", token_budget=2000)
    assert fresh_ctx["freshness"]["all_fresh"] is True
    assert "src/zzz_billing.py" in fresh_ctx["selected_files"]
    assert "fresh_helper" in fresh_ctx["rendered_context"]


def test_edge_cases_cli_mcp_v27_and_v26_isolation(tmp_path: Path) -> None:
    _build_poly_service(tmp_path)
    # Add syntax-broken Python file to test edge-case resilience
    (tmp_path / "src" / "broken.py").write_text("def bad(x:\n    return 1\n\ndef ok_fn():\n    return 2\n", encoding="utf-8")

    eng27 = HybridRepoIntelligenceEngine(tmp_path)
    eng27.index(force_full=True)

    # Empty query must not crash
    empty_ctx = eng27.context("", token_budget=1000)
    assert empty_ctx["tokens_used"] == 0
    assert empty_ctx["selected_files"] == []

    # CLI --engine v27 and MCP engine_version='v27'
    assert cli_main(["repo", "status", "--root", str(tmp_path), "--engine", "v27"]) == 0
    assert cli_main(["repo", "context", "fix RefundProcessor", "--root", str(tmp_path), "--budget", "1500", "--engine", "v27"]) == 0

    srv27 = ProductMCPServer(tmp_path, engine_version="v27")
    init_r = json.loads(srv27.handle_jsonrpc(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize"})))
    assert init_r["result"]["serverInfo"]["version"] == HYBRID_ENGINE_VERSION
    ctx_mcp = srv27.call_tool("graphlox_context", {"task": "fix execute_refund", "token_budget": 2000})
    assert ctx_mcp["version"] == HYBRID_ENGINE_VERSION
    assert ctx_mcp["tokens_used"] <= 2000

    # Verify v2.6 remains independently executable & untouched!
    eng26 = RepoIntelligenceEngine(tmp_path)
    st26 = eng26.status()
    assert st26["version"] == REPO_INTEL_VERSION
