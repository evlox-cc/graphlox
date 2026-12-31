"""Comprehensive regression & equivalence tests for ADCO v1.2.1 acceleration (Phases 1–4).

Verifies mathematical & selection equivalence between reference (`use_fast_engine=False`)
and optimized (`use_fast_engine=True`) implementations across PPR edge cases, requirement
extraction, lexical scoring, cache-first rendering/AST reuse, incremental objective/edges,
and automatic cache invalidation on graph updates.
"""

from __future__ import annotations

import math
from pathlib import Path

import pytest

from graphlox.adco_v121.accel import (
    clear_graph_index_cache,
    compute_graph_fingerprint,
    get_or_build_graph_index,
)
from graphlox.adco_v121.assembly import ADCOv121Assembler
from graphlox.adco_v121.engine import strict_greedy_fill
from graphlox.adco_v121.intelligence import (
    compute_role_damped_ppr,
    extract_requirements_v121,
    generate_candidates_v121,
)
from graphlox.adco_v121.models import ADCOv121Config
from graphlox.adco_v121.objective import ADCOv121ObjectiveEvaluator
from graphlox.adco_v121.rendering import ADCOv121BlockTokenizer, render_compact_class_tier2
from graphlox.assembly.models import AssemblyConfig, AssemblyMode
from graphlox.graph.builder import build_code_graph
from graphlox.ingestion.pipeline import extract_python_repository
from graphlox.intelligence.expansion import TaskKind
from graphlox.intelligence.lexical import score_lexical_relevance
from graphlox.models import CodeGraph, ContextTier, SymbolType
from graphlox.optimization.tokenizer import TiktokenTokenizer


def _build_graph(tmp_path: Path, files: dict[str, str], *, name: str = "repo") -> CodeGraph:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    for rel, content in files.items():
        p = repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    ext = extract_python_repository(repo, include_tier3_content=True)
    return build_code_graph(ext, enable_oop_resolution=True)


SAMPLE_FILES = {
    "app/service.py": (
        '"""Order processing service."""\n\n'
        "class EmptyMarker:\n"
        "    pass\n\n"
        "class OrderService:\n"
        '    """Processes customer orders."""\n'
        "    MAX_ITEMS: int = 50\n\n"
        "    class InnerConfig:\n"
        "        strict = True\n\n"
        "    @staticmethod\n"
        "    def format_id(order_id: int) -> str:\n"
        '        return f"ORD-{order_id}"\n\n'
        "    async def process_order(self, order_id: int) -> bool:\n"
        "        if not validate_order(order_id):\n"
        "            return False\n"
        "        log_audit(self.format_id(order_id))\n"
        "        return True\n\n"
        "def validate_order(order_id: int) -> bool:\n"
        "    if order_id <= 0:\n"
        "        return False\n"
        "    return True\n\n"
        "def log_audit(msg: str) -> None:\n"
        "    print(msg)\n\n"
        "def isolated_helper() -> int:\n"
        "    return 42\n"
    ),
    "app/cycle.py": (
        "def ping(n: int) -> int:\n"
        "    return pong(n - 1) if n > 0 else 0\n\n"
        "def pong(n: int) -> int:\n"
        "    return ping(n - 1) if n > 0 else 0\n"
    ),
}


# =====================================================================
# Phase 1: PPR Equivalence, Edge Cases & Cache Invalidation
# =====================================================================


def test_ppr_empty_and_single_node(tmp_path: Path) -> None:
    clear_graph_index_cache()
    empty = CodeGraph(repo_id="repo_empty")
    assert compute_role_damped_ppr(empty, ["x"], use_fast_engine=True) == {}
    assert compute_role_damped_ppr(empty, ["x"], use_fast_engine=False) == {}

    g_one = _build_graph(tmp_path, {"solo.py": "def only_fn():\n    return 1\n"}, name="solo")
    sids = [s.symbol_id for s in g_one.symbols() if s.symbol_type == SymbolType.FUNCTION]
    ref = compute_role_damped_ppr(g_one, sids, use_fast_engine=False)
    fast = compute_role_damped_ppr(g_one, sids, use_fast_engine=True)
    assert set(ref) == set(fast)
    for k in ref:
        assert math.isclose(ref[k], fast[k], rel_tol=1e-12, abs_tol=1e-12)


@pytest.mark.parametrize("task_kind", [TaskKind.BUG_FIX, TaskKind.FEATURE, TaskKind.EXPLAIN])
def test_ppr_equivalence_weighted_cycles_dangling(tmp_path: Path, task_kind: TaskKind) -> None:
    clear_graph_index_cache()
    g = _build_graph(tmp_path, SAMPLE_FILES)
    seeds = [
        s.symbol_id
        for s in g.symbols()
        if s.name in ("process_order", "ping", "isolated_helper")
    ]
    weights = {sid: 0.5 + 0.2 * i for i, sid in enumerate(seeds)}

    ref = compute_role_damped_ppr(
        g, seeds, seed_weights=weights, task_kind=task_kind, use_fast_engine=False
    )
    fast = compute_role_damped_ppr(
        g, seeds, seed_weights=weights, task_kind=task_kind, use_fast_engine=True
    )
    assert set(ref) == set(fast)
    for k in ref:
        assert math.isclose(ref[k], fast[k], rel_tol=1e-12, abs_tol=1e-12)


def test_graph_index_cache_invalidation_on_update(tmp_path: Path) -> None:
    clear_graph_index_cache()
    g1 = _build_graph(tmp_path, SAMPLE_FILES, name="v1")
    fp1 = compute_graph_fingerprint(g1)
    idx1 = get_or_build_graph_index(g1)
    # Repeated call returns cached index
    assert get_or_build_graph_index(g1) is idx1

    # Modified repo produces different fingerprint & fresh index
    updated = dict(SAMPLE_FILES)
    updated["app/service.py"] += "\ndef cancel_order(order_id: int) -> bool:\n    return True\n"
    g2 = _build_graph(tmp_path, updated, name="v2")
    fp2 = compute_graph_fingerprint(g2)
    idx2 = get_or_build_graph_index(g2)
    assert fp1 != fp2
    assert idx2 is not idx1
    assert any(s.name == "cancel_order" for s in g2.symbols())


# =====================================================================
# Phase 2: Requirement Extraction & Lexical Index Equivalence
# =====================================================================


def test_requirement_and_lexical_equivalence(tmp_path: Path) -> None:
    clear_graph_index_cache()
    g = _build_graph(tmp_path, SAMPLE_FILES)
    prompt = "Fix bug in OrderService.process_order when validate_order fails in app/service.py"

    req_ref = extract_requirements_v121(prompt, g, use_fast_engine=False)
    req_fast = extract_requirements_v121(prompt, g, use_fast_engine=True)
    assert req_ref.requirement_set.symbol_matches == req_fast.requirement_set.symbol_matches
    assert req_ref.requirement_set.matchable_requirements == req_fast.requirement_set.matchable_requirements

    lex_ref = score_lexical_relevance(g, prompt, req_ref.requirement_set)
    lex_fast = get_or_build_graph_index(g).score_lexical_relevance_fast(prompt, req_fast.requirement_set)
    for sid, lb_ref in lex_ref.items():
        lb_fast = lex_fast.get(sid)
        if lb_ref.combined_score == 0.0:
            assert lb_fast is None or lb_fast.combined_score == 0.0
        else:
            assert lb_fast is not None
            assert math.isclose(lb_ref.combined_score, lb_fast.combined_score, abs_tol=1e-12)
            assert math.isclose(lb_ref.bm25_raw, lb_fast.bm25_raw, abs_tol=1e-12)
            assert math.isclose(lb_ref.trigram_score, lb_fast.trigram_score, abs_tol=1e-12)
            assert lb_ref.exact_match_score == lb_fast.exact_match_score


# =====================================================================
# Phase 3: Cache-First Rendering & AST Reuse (Empty, Nested, Decorated, Async)
# =====================================================================


def test_cache_first_rendering_and_source_invalidation(tmp_path: Path) -> None:
    tok = TiktokenTokenizer()
    btok = ADCOv121BlockTokenizer(tok, use_compact_class_tier2=True)
    g1 = _build_graph(tmp_path, SAMPLE_FILES, name="r1")

    cls_ids = [s.symbol_id for s in g1.symbols() if s.symbol_type == SymbolType.CLASS]
    assert len(cls_ids) >= 2  # EmptyMarker, OrderService, InnerConfig
    for cid in cls_ids:
        rendered = render_compact_class_tier2(g1, cid)
        assert rendered.startswith("class ")
        c1 = btok.block_tokens_with_sep(g1, cid, ContextTier.TIER_2_SIGNATURE)
        misses_before = btok.cache_misses
        c2 = btok.block_tokens_with_sep(g1, cid, ContextTier.TIER_2_SIGNATURE)
        assert c1 == c2
        assert btok.cache_misses == misses_before
        assert btok.cache_hits >= 1

    # Source modification must invalidate cache via SourceFile.content_hash
    mod = dict(SAMPLE_FILES)
    mod["app/service.py"] = mod["app/service.py"].replace("MAX_ITEMS: int = 50", "MAX_ITEMS: int = 999")
    g2 = _build_graph(tmp_path, mod, name="r2")
    order_cls_2 = next(s.symbol_id for s in g2.symbols() if s.name == "OrderService")
    misses_before_2 = btok.cache_misses
    _ = btok.block_tokens_with_sep(g2, order_cls_2, ContextTier.TIER_2_SIGNATURE)
    assert btok.cache_misses == misses_before_2 + 1


# =====================================================================
# Phase 4: Incremental Objective & End-to-End Assembly Equivalence
# =====================================================================


@pytest.mark.parametrize("budget", [200, 1000, 4000])
def test_end_to_end_adco_v121_equivalence(tmp_path: Path, budget: int) -> None:
    clear_graph_index_cache()
    g = _build_graph(tmp_path, SAMPLE_FILES)
    cfg = ADCOv121Config()
    prompt = "Fix bug in OrderService.process_order calling validate_order and log_audit"

    intel_ref = generate_candidates_v121(g, prompt, task_kind=TaskKind.BUG_FIX, config=cfg, use_fast_engine=False)
    intel_fast = generate_candidates_v121(g, prompt, task_kind=TaskKind.BUG_FIX, config=cfg, use_fast_engine=True)
    assert intel_ref.candidate_ids_c == intel_fast.candidate_ids_c
    assert intel_ref.closed_universe_ids == intel_fast.closed_universe_ids

    ev = ADCOv121ObjectiveEvaluator(intel_fast, cfg)
    meth_id = next(s.symbol_id for s in g.symbols() if s.name == "process_order")
    val_id = next(s.symbol_id for s in g.symbols() if s.name == "validate_order")
    state = {meth_id: ContextTier.TIER_2_SIGNATURE}
    req_best = ev.build_incremental_coverage(state)
    bundle = {meth_id: ContextTier.TIER_3_FULL_CODE, val_id: ContextTier.TIER_2_SIGNATURE}
    assert math.isclose(
        ev.marginal_gain(state, bundle),
        ev.marginal_gain_incremental(state, req_best, bundle),
        abs_tol=1e-12,
    )

    btok = ADCOv121BlockTokenizer(TiktokenTokenizer(), use_compact_class_tier2=True)
    s_ref, u_ref, stop_ref = strict_greedy_fill(
        graph=g, intel=intel_ref, evaluator=ev, block_tok=btok,
        zone1_tiers={}, zone1_block_ids={}, seed_bundle={}, notice_reserve=0,
        working_budget=budget, containment_pairs=set(), config=cfg, include_edges=True,
        use_fast_engine=False,
    )
    s_fast, u_fast, stop_fast = strict_greedy_fill(
        graph=g, intel=intel_fast, evaluator=ev, block_tok=btok,
        zone1_tiers={}, zone1_block_ids={}, seed_bundle={}, notice_reserve=0,
        working_budget=budget, containment_pairs=set(), config=cfg, include_edges=True,
        use_fast_engine=True,
    )
    assert s_ref == s_fast
    assert u_ref == u_fast
    assert stop_ref == stop_fast

    asm = ADCOv121Assembler(config=cfg)
    t_ref = asm.assemble_turn(
        graph=g, task_text=prompt,
        assembly_config=AssemblyConfig(mode=AssemblyMode.FRESH_RENDER, token_budget=budget),
        task_kind=TaskKind.BUG_FIX, intelligence=intel_ref,
    )
    t_fast = asm.assemble_turn(
        graph=g, task_text=prompt,
        assembly_config=AssemblyConfig(mode=AssemblyMode.FRESH_RENDER, token_budget=budget),
        task_kind=TaskKind.BUG_FIX, intelligence=intel_fast,
    )
    assert t_ref.rendered_text == t_fast.rendered_text
    assert t_ref.context.total_tokens == t_fast.context.total_tokens
