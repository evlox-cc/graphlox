"""GraphLox 0.3.8 regression tests: adaptive repo-size overhead, minimal/adaptive MCP profiles,
5-mutation cache invalidation, Studio cost-optimization telemetry, concurrency, and security."""

from __future__ import annotations

import importlib.util
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from graphlox.optimization.tokenizer import TiktokenTokenizer
from graphlox.studio_product.adaptive_strategy import (
    AdaptiveRetrievalOverheadEstimator,
    RepoProfile,
    classify_repo_size_tier,
)
from graphlox.studio_product.local_api import GraphLoxLocalAPIRouter, create_local_http_server
from graphlox.studio_product.mcp_server import (
    GraphLoxProductMCPServer,
    get_tool_definitions_for_profile,
)
from graphlox.studio_product.security_util import redact_secrets, validate_repo_relative_path
from graphlox.studio_product.service import GraphLoxProductService

_REPO_ROOT = Path(__file__).resolve().parents[3]
_RUNNER_PATH = _REPO_ROOT / "docs/audit/cost-optimization/033/run_live_claude_032_validation.py"


def _make_mini_repo(root: Path) -> Path:
    (root / "pkg").mkdir(parents=True, exist_ok=True)
    (root / "pkg/__init__.py").write_text("", encoding="utf-8")
    (root / "pkg/alpha.py").write_text(
        "from pkg.beta import compute_tax\n\n"
        "def checkout(amount: float) -> float:\n"
        "    return amount + compute_tax(amount)\n",
        encoding="utf-8",
    )
    (root / "pkg/beta.py").write_text(
        "def compute_tax(amount: float) -> float:\n"
        "    return round(amount * 0.1, 2)\n",
        encoding="utf-8",
    )
    (root / "pkg/gamma.py").write_text(
        "def compute_discount(amount: float) -> float:\n"
        "    return round(amount * 0.05, 2)\n",
        encoding="utf-8",
    )
    return root


def test_adaptive_repo_size_tier_is_multi_factor_not_file_count_only() -> None:
    # 20 tiny 500-byte files -> tiny
    assert classify_repo_size_tier(file_count=20, total_code_bytes=10_000, symbol_count=40, edge_count=60) == "tiny"
    # Same 20 files, but 150 KB each (3 MB total, 3,000 symbols) -> medium (NOT tiny!)
    assert classify_repo_size_tier(file_count=20, total_code_bytes=3_000_000, symbol_count=3_000, edge_count=5_000) == "medium"
    # 80 files, 600 KB -> small
    assert classify_repo_size_tier(file_count=80, total_code_bytes=600_000, symbol_count=1_200, edge_count=3_000) == "small"
    # 2,900 files, 25 MB -> large
    assert classify_repo_size_tier(file_count=2_900, total_code_bytes=25_000_000, symbol_count=45_000, edge_count=90_000) == "large"


def test_adaptive_strategy_handles_tiny_vs_large_without_blind_dependency_bypass() -> None:
    est = AdaptiveRetrievalOverheadEstimator()

    tiny_repo = RepoProfile(
        file_count=14,
        total_code_bytes=4_000,
        avg_file_bytes=285.7,
        estimated_total_code_tokens=1_000,
        symbol_count=22,
        edge_count=40,
        graph_density=2.86,
        language_count=3,
        languages={"python": 8, "go": 2, "typescript": 4},
        size_tier="tiny",
    )
    # Single-file localized query -> direct_path_resolution (0 MCP schema overhead)
    d_loc = est.select_strategy(tiny_repo, "Explain ComputeBackoff in worker/retry.go")
    assert d_loc.strategy == "direct_path_resolution"
    assert d_loc.recommended_mcp_profile == "none"
    assert d_loc.schema_overhead_per_turn_tokens == 0

    # Simple query without paths -> direct_lightweight
    d_simple = est.select_strategy(tiny_repo, "What does normalize_phone do?")
    assert d_simple.strategy == "direct_lightweight"
    assert d_simple.recommended_mcp_profile == "none"

    # Multi-file dependency query on TINY repo -> MUST NOT bypass GraphLox; selects minimal 1-tool MCP!
    d_dep = est.select_strategy(
        tiny_repo,
        "Trace cross-language dependencies between frontend/LeadCard.tsx, frontend/apiClient.ts, and backend/api.py",
    )
    assert d_dep.strategy == "graphlox_minimal_mcp"
    assert d_dep.recommended_mcp_profile == "minimal"
    assert 0 < d_dep.schema_overhead_per_turn_tokens < 160

    # Large repo complex query -> hybrid_retrieval with compact 5-tool MCP
    large_repo = RepoProfile(
        file_count=2_989,
        total_code_bytes=28_000_000,
        avg_file_bytes=9_367.7,
        estimated_total_code_tokens=7_000_000,
        symbol_count=48_000,
        edge_count=110_000,
        graph_density=36.8,
        language_count=2,
        languages={"python": 2_900, "javascript": 89},
        size_tier="large",
    )
    # Large repo multi-hop change-impact / cross-module dependency query -> hybrid_retrieval with compact 5-tool MCP
    d_large_impact = est.select_strategy(
        large_repo,
        "Analyze the change impact and cross-module dependencies of refactoring BaseHandler.load_middleware in django/core/handlers/base.py",
    )
    assert d_large_impact.strategy == "hybrid_retrieval"
    assert d_large_impact.recommended_mcp_profile == "compact"
    assert d_large_impact.estimated_net_token_delta < 0

    # Focused bug-fix on large repo uses minimal 1-tool MCP to avoid unused secondary tool schema bloat
    d_large_bug = est.select_strategy(
        large_repo,
        "Fix bug in CsrfViewMiddleware._origin_verified in django/middleware/csrf.py",
    )
    assert d_large_bug.strategy == "hybrid_retrieval"
    assert d_large_bug.recommended_mcp_profile == "minimal"
    assert d_large_bug.estimated_net_token_delta < 0


def test_mcp_minimal_and_adaptive_profiles_reduce_schema_tokens_and_preserve_compat(tmp_path: Path) -> None:
    repo = _make_mini_repo(tmp_path / "mini")
    svc = GraphLoxProductService(repo)
    svc.index_repository(force_full=True)

    # Default remains full (10 tools) for backward compatibility
    mcp_full = GraphLoxProductMCPServer(svc)
    mcp_compact = GraphLoxProductMCPServer(svc, tool_profile="compact")
    mcp_minimal = GraphLoxProductMCPServer(svc, tool_profile="minimal")
    mcp_adaptive = GraphLoxProductMCPServer(svc, tool_profile="adaptive")

    assert len(mcp_full.list_tools()) == 10
    assert len(mcp_compact.list_tools()) == 5
    assert len(mcp_minimal.list_tools()) == 1
    assert mcp_minimal.list_tools()[0]["name"] == "get_task_context"
    # Tiny repo adaptive profile resolves to minimal!
    assert mcp_adaptive.resolved_tool_profile() == "minimal"
    assert len(mcp_adaptive.list_tools()) == 1

    tok = TiktokenTokenizer()
    t_full = tok.count_tokens(json.dumps(get_tool_definitions_for_profile("full"), separators=(",", ":")))
    t_compact = tok.count_tokens(json.dumps(get_tool_definitions_for_profile("compact"), separators=(",", ":")))
    t_minimal = tok.count_tokens(json.dumps(get_tool_definitions_for_profile("minimal"), separators=(",", ":")))
    assert t_minimal < t_compact < t_full
    assert (1.0 - t_minimal / t_compact) >= 0.70
    assert (1.0 - t_minimal / t_full) >= 0.85

    # Compact text formatting on search_code_graph while structuredContent keeps full dict
    s_res = mcp_compact.call_tool("search_code_graph", {"query": "checkout"})
    assert s_res["isError"] is False
    assert "[search_code_graph" in s_res["content"][0]["text"]
    assert isinstance(s_res["structuredContent"]["results"], list)


def test_five_mutation_cache_invalidation_exactness(tmp_path: Path) -> None:
    repo = _make_mini_repo(tmp_path / "cache_repo")
    svc = GraphLoxProductService(repo)
    svc.index_repository(force_full=True)
    q = "Trace checkout in pkg/alpha.py calling compute_tax in pkg/beta.py"

    # Warm hit works
    r0 = svc.get_adaptive_task_context(q, mode="adaptive", token_budget=1400)
    r1 = svc.get_adaptive_task_context(q, mode="adaptive", token_budget=1400)
    assert r0["optimization"]["cache_reused"] is False
    assert r1["optimization"]["cache_reused"] is True
    assert "0.1" in r1["context"]

    # 1. File modification invalidates immediately
    (repo / "pkg/beta.py").write_text("def compute_tax(amount: float) -> float:\n    return round(amount * 0.25, 2)\n", encoding="utf-8")
    r_mod = svc.get_adaptive_task_context(q, mode="adaptive", token_budget=1400)
    assert r_mod["optimization"]["cache_reused"] is False
    assert "0.25" in r_mod["context"]

    # Re-prime
    svc.index_repository(force_full=False)
    svc.get_adaptive_task_context(q, mode="adaptive", token_budget=1400)

    # 2. File deletion invalidates immediately
    (repo / "pkg/beta.py").unlink()
    r_del = svc.get_adaptive_task_context(q, mode="adaptive", token_budget=1400)
    assert r_del["optimization"]["cache_reused"] is False

    # Restore & re-prime
    (repo / "pkg/beta.py").write_text("def compute_tax(amount: float) -> float:\n    return round(amount * 0.15, 2)\n", encoding="utf-8")
    svc.index_repository(force_full=False)
    svc.get_adaptive_task_context(q, mode="adaptive", token_budget=1400)

    # 3. File rename invalidates immediately
    (repo / "pkg/beta.py").rename(repo / "pkg/beta_v2.py")
    r_ren = svc.get_adaptive_task_context(q, mode="adaptive", token_budget=1400)
    assert r_ren["optimization"]["cache_reused"] is False

    # Restore & re-prime
    (repo / "pkg/beta_v2.py").rename(repo / "pkg/beta.py")
    svc.index_repository(force_full=False)
    svc.get_adaptive_task_context(q, mode="adaptive", token_budget=1400)
    assert svc.get_adaptive_task_context(q, mode="adaptive", token_budget=1400)["optimization"]["cache_reused"] is True

    # 4. Dependency change + incremental re-index invalidates immediately (even in SQLite WAL mode!)
    (repo / "pkg/alpha.py").write_text(
        "from pkg.gamma import compute_discount\n\n"
        "def checkout(amount: float) -> float:\n"
        "    return amount - compute_discount(amount)\n",
        encoding="utf-8",
    )
    svc.index_repository(force_full=False)
    r_dep = svc.get_adaptive_task_context(q, mode="adaptive", token_budget=1400)
    assert r_dep["optimization"]["cache_reused"] is False
    assert "compute_discount" in r_dep["context"]

    # 5. Full graph rebuild invalidates immediately
    assert svc.get_adaptive_task_context(q, mode="adaptive", token_budget=1400)["optimization"]["cache_reused"] is True
    svc.index_repository(force_full=True)
    r_reb = svc.get_adaptive_task_context(q, mode="adaptive", token_budget=1400)
    assert r_reb["optimization"]["cache_reused"] is False


def test_local_api_cost_optimization_and_strategy_separate_estimated_vs_verified(tmp_path: Path) -> None:
    repo = _make_mini_repo(tmp_path / "api_repo")
    svc = GraphLoxProductService(repo)
    svc.index_repository(force_full=True)
    svc.get_adaptive_task_context("Trace checkout in pkg/alpha.py", mode="adaptive", token_budget=1200)

    router = GraphLoxLocalAPIRouter(svc)
    status, payload = router.dispatch("GET", "/api/cost-optimization")
    assert status == 200
    assert payload["repository_profile"]["size_tier"] == "tiny"
    assert payload["mcp_schema_overhead"]["adaptive_resolved_profile"] == "minimal"
    assert payload["mcp_schema_overhead"]["minimal"] < payload["mcp_schema_overhead"]["compact"]
    # Never fabricate provider cache reads or verified financial savings when no live usage exists!
    assert payload["cache_separation"]["provider_cache_source"] == "Unavailable"
    assert payload["cache_separation"]["provider_cache_read_tokens"] is None
    assert payload["savings_separation"]["verified_api_cost_usd"] is None
    assert payload["savings_separation"]["verified_source"] == "Unavailable"

    st2, strat = router.dispatch(
        "GET",
        "/api/cost-optimization/strategy",
        query_string="task=Explain+checkout+in+pkg/alpha.py&token_budget=1200",
    )
    assert st2 == 200
    assert strat["strategy"] == "direct_path_resolution"
    assert strat["recommended_mcp_profile"] == "none"


def test_security_invariants_and_concurrency_v038(tmp_path: Path) -> None:
    repo = _make_mini_repo(tmp_path / "sec_repo")
    outside = tmp_path / "secret.txt"
    outside.write_text("SECRET", encoding="utf-8")

    import sys

    with pytest.raises(PermissionError):
        validate_repo_relative_path("../secret.txt", repo)
    try:
        (repo / "link_out.py").symlink_to(outside)
    except OSError:
        if sys.platform != "win32":
            raise
    else:
        with pytest.raises(PermissionError):
            validate_repo_relative_path("link_out.py", repo)

    redacted = redact_secrets("key=sk-ant-api03-abcdefghijklmnop123456 url=postgres://u:supersecretpw@h/db")
    assert "sk-ant-api03" not in redacted
    assert "supersecretpw" not in redacted

    svc = GraphLoxProductService(repo)
    svc.index_repository(force_full=True)
    with pytest.raises(ValueError):
        create_local_http_server(svc, host="0.0.0.0", port=0)

    # Live runner lock remains True
    spec = importlib.util.spec_from_file_location("live_runner_038_lock", _RUNNER_PATH)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.LIVE_EXECUTION_LOCKED is True

    # Concurrent retrieval & strategy queries remain thread-safe
    def _worker(i: int) -> bool:
        dec = svc.recommend_retrieval_strategy(f"Trace checkout and compute_tax call chain #{i}")
        res = svc.get_adaptive_task_context(
            "Trace checkout in pkg/alpha.py calling compute_tax in pkg/beta.py",
            mode="adaptive",
            token_budget=1200,
        )
        return dec["strategy"] in ("graphlox_minimal_mcp", "direct_path_resolution") and res["status"] == "success"

    with ThreadPoolExecutor(max_workers=6) as ex:
        outcomes = list(ex.map(_worker, range(12)))
    assert all(outcomes)
