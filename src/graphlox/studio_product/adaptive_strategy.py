"""Adaptive Repository-Size & Retrieval-Overhead Estimator (GraphLox 0.3.8).

Eliminates the small-repository overhead regression observed in GraphLox 0.3.7
(where fixed 5-tool MCP schemas outweighed reading tiny files directly) without
using naive file-count-only bypasses that fail on small repositories with
complex cross-file or cross-language dependencies.

Every strategy decision is computed transparently from multi-factor repository
and query metrics plus real tiktoken-measured MCP schema costs:
  - Repository file count, total code bytes, average file bytes
  - Symbol count, relationship edge count, graph density (edges / file)
  - Language diversity
  - Query intent complexity (explicit paths, symbols, dependency/impact cues)
  - Real measured MCP schema overhead per turn (`minimal` vs `compact` vs `none`)
  - Predicted baseline multi-turn exploration cost vs GraphLox retrieval cost
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from graphlox.optimization.tokenizer import TiktokenTokenizer
from graphlox.studio_product.adaptive_context import classify_task_category
from graphlox.studio_product.retrieval_pipeline import analyze_query_intent

VALID_RETRIEVAL_STRATEGIES: tuple[str, ...] = (
    "direct_lightweight",
    "direct_path_resolution",
    "graphlox_minimal_mcp",
    "graphlox_compact_mcp",
    "hybrid_retrieval",
)

_MULTI_FILE_PATTERNS = re.compile(
    r"\b("
    r"cross[- ]?module|cross[- ]?file|cross[- ]?language|multi[- ]?file|"
    r"dependenc(?:y|ies)|callers?|callees?|impact|downstream|upstream|"
    r"trace|lifecycle|flow|workflow|pipeline|architecture|refactor|"
    r"integration|interact(?:s|ion)?|chain|propagate|dispatch|middleware|"
    r"all callers|affected files|related files|end[- ]to[- ]end"
    r")\b",
    re.I,
)

_LOCALIZED_SIMPLE_PATTERNS = re.compile(
    r"\b(explain|what does|where is|docstring|signature|typo|rename local|single line|constant value)\b",
    re.I,
)

_BASELINE_TOOL_OVERHEAD_PER_TURN = 298  # 86 system + 212 baseline 3-tool schema (measured via tiktoken)


@dataclass(frozen=True)
class RepoProfile:
    """Multi-factor structural profile of a repository (never file-count-only)."""

    file_count: int
    total_code_bytes: int
    avg_file_bytes: float
    estimated_total_code_tokens: int
    symbol_count: int
    edge_count: int
    graph_density: float
    language_count: int
    languages: dict[str, int]
    size_tier: str  # "tiny" | "small" | "medium" | "large"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class QueryProfile:
    """Structural complexity profile extracted from a natural-language task."""

    task_category: str
    word_count: int
    explicit_paths_count: int
    explicit_symbols_count: int
    multi_file_intent: bool
    wants_tests: bool
    wants_config: bool
    localized_simple: bool
    complexity: str  # "simple" | "moderate" | "complex"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class StrategyDecision:
    """Transparent, reproducible retrieval-strategy recommendation."""

    strategy: str
    recommended_mcp_profile: str  # "none" | "minimal" | "compact"
    recommended_context_mode: str  # "minimal" | "balanced" | "deep" | "adaptive"
    recommended_token_budget: int
    schema_overhead_per_turn_tokens: int
    expected_baseline_tokens: int
    expected_graphlox_tokens: int
    estimated_net_token_delta: int
    estimated_net_savings_pct: float
    repo_profile: dict[str, Any]
    query_profile: dict[str, Any]
    rationale: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def classify_repo_size_tier(
    *,
    file_count: int,
    total_code_bytes: int,
    symbol_count: int,
    edge_count: int,
) -> str:
    """Classify repository scale using multiple structural dimensions (not file count alone).

    A repository with 20 huge files (2 MB total) is classified higher than a
    repository with 20 tiny 500-byte files (10 KB total).
    """
    if file_count <= 25 and total_code_bytes <= 80_000 and symbol_count <= 200 and edge_count <= 300:
        return "tiny"
    if file_count <= 120 and total_code_bytes <= 1_200_000 and symbol_count <= 2_500:
        return "small"
    if file_count <= 600 and total_code_bytes <= 8_000_000 and symbol_count <= 15_000:
        return "medium"
    return "large"


def profile_repository(
    repo_root: Path,
    *,
    summary: dict[str, Any] | None = None,
    graph: Any = None,
) -> RepoProfile:
    """Compute a real multi-factor ``RepoProfile`` from the indexed graph & workspace files."""
    root = repo_root.resolve()
    file_paths: list[str] = []
    symbol_count = 0
    edge_count = 0
    languages: dict[str, int] = {}

    if graph is not None:
        from graphlox.product.graph_model import NodeKind

        for n in graph.nodes():
            if n.kind == NodeKind.FILE and n.file_path:
                file_paths.append(n.file_path)
                lang = str(n.language or "unknown")
                languages[lang] = languages.get(lang, 0) + 1
            elif n.kind not in (
                NodeKind.REPOSITORY,
                NodeKind.DIRECTORY,
                NodeKind.FILE,
                NodeKind.EXTERNAL_DEPENDENCY,
            ):
                symbol_count += 1
        edge_count = len(list(graph.edges()))
    elif summary is not None:
        symbol_count = int(summary.get("symbols_count") or 0)
        edge_count = int(summary.get("relationships_count") or 0)
        languages = {str(k): int(v) for k, v in (summary.get("languages") or {}).items()}

    total_bytes = 0
    counted_files = 0
    if file_paths:
        for rel in file_paths:
            p = (root / rel).resolve()
            try:
                p.relative_to(root)
                if p.is_file():
                    total_bytes += p.stat().st_size
                    counted_files += 1
            except (ValueError, OSError):
                continue
        file_count = len(file_paths)
    else:
        file_count = int((summary or {}).get("files_indexed") or 0)
        # Fallback fast bounded scan if graph is not yet built
        if file_count == 0 and root.is_dir():
            for p in root.rglob("*"):
                if any(part.startswith(".") or part in ("node_modules", "__pycache__", ".venv", "venv") for part in p.parts):
                    continue
                if p.is_file() and p.suffix.lower() in (".py", ".ts", ".tsx", ".js", ".jsx", ".go", ".rs", ".java"):
                    try:
                        total_bytes += p.stat().st_size
                        counted_files += 1
                    except OSError:
                        continue
            file_count = counted_files
        elif file_count > 0:
            # Conservative estimate when only summary is available without graph
            total_bytes = file_count * 4_000
            counted_files = file_count

    avg_bytes = round(total_bytes / max(1, counted_files), 1)
    est_tokens = max(1, int(round(total_bytes / 4.0)))
    density = round(edge_count / max(1, file_count), 3)
    tier = classify_repo_size_tier(
        file_count=file_count,
        total_code_bytes=total_bytes,
        symbol_count=symbol_count,
        edge_count=edge_count,
    )
    return RepoProfile(
        file_count=file_count,
        total_code_bytes=total_bytes,
        avg_file_bytes=avg_bytes,
        estimated_total_code_tokens=est_tokens,
        symbol_count=symbol_count,
        edge_count=edge_count,
        graph_density=density,
        language_count=len(languages),
        languages=languages,
        size_tier=tier,
    )


def profile_query(task_description: str) -> QueryProfile:
    """Extract structural complexity signals from a natural-language coding task."""
    text = (task_description or "").strip()
    cat = classify_task_category(text)
    intent = analyze_query_intent(text, cat)
    words = len(text.split())
    explicit_paths = len(intent.path_frags) + len(intent.bare_basenames)
    explicit_syms = len(intent.all_symbols)

    multi_file = bool(
        _MULTI_FILE_PATTERNS.search(text)
        or cat in ("feature_flow", "cross_module_deps", "change_impact", "data_flow", "api_route_tracing")
        or explicit_paths >= 2
        or explicit_syms >= 3
        or (intent.wants_tests and explicit_paths >= 1)
        or (intent.wants_tests and explicit_syms >= 1)
    )
    localized_simple = bool(
        _LOCALIZED_SIMPLE_PATTERNS.search(text)
        and not multi_file
        and words <= 22
        and explicit_paths <= 1
        and explicit_syms <= 2
    )

    if multi_file or words >= 32 or explicit_paths >= 2 or explicit_syms >= 4:
        complexity = "complex"
    elif localized_simple or (words <= 14 and explicit_paths <= 1 and explicit_syms <= 1):
        complexity = "simple"
    else:
        complexity = "moderate"

    return QueryProfile(
        task_category=cat,
        word_count=words,
        explicit_paths_count=explicit_paths,
        explicit_symbols_count=explicit_syms,
        multi_file_intent=multi_file,
        wants_tests=bool(intent.wants_tests),
        wants_config=bool(intent.wants_config),
        localized_simple=localized_simple,
        complexity=complexity,
    )


class AdaptiveRetrievalOverheadEstimator:
    """Principled overhead-vs-value estimator for selecting retrieval strategy and MCP profile."""

    def __init__(self, *, tokenizer: TiktokenTokenizer | None = None) -> None:
        self._tokenizer = tokenizer or TiktokenTokenizer()
        self._schema_token_cache: dict[str, int] = {}

    def measure_mcp_profile_overhead(self, profile: str) -> int:
        """Return exact tiktoken-measured per-turn overhead (schema + system addon) for a profile."""
        if profile == "none":
            return 0
        if profile in self._schema_token_cache:
            return self._schema_token_cache[profile]

        from graphlox.studio_product.mcp_server import get_tool_definitions_for_profile

        defs = get_tool_definitions_for_profile(profile)
        schema_tokens = self._tokenizer.count_tokens(json.dumps(defs, separators=(",", ":")))
        # Realistic compact system-prompt addition per profile
        if profile == "minimal":
            addon_tokens = self._tokenizer.count_tokens(
                "Use `get_task_context` first for dependency-aware source context before extra file reads."
            )
        elif profile == "compact":
            addon_tokens = self._tokenizer.count_tokens(
                "You have GraphLox MCP tools (`get_task_context`, `search_code_graph`, "
                "`get_dependencies`, `get_symbol_details`, `get_related_files`). "
                "Start with `get_task_context` before issuing extra file reads."
            )
        else:
            addon_tokens = self._tokenizer.count_tokens(
                "You have full GraphLox MCP repository intelligence tools. Start with `get_task_context`."
            )
        total = schema_tokens + addon_tokens
        self._schema_token_cache[profile] = total
        return total

    def estimate_baseline_exploration_tokens(
        self,
        repo: RepoProfile,
        query: QueryProfile,
    ) -> int:
        """Predict raw input tokens required by normal multi-turn exploration without GraphLox."""
        # Tokens per opened file bounded by realistic 200-line read_file chunking (~1,100 tok max/read)
        avg_file_tok = min(1_150, max(90, int(round(repo.avg_file_bytes / 4.0))))

        if query.complexity == "simple" and query.explicit_paths_count >= 1:
            turns = 2
            files_read = 1
            search_output_tok = 80
        elif repo.size_tier == "tiny":
            turns = 4 if query.multi_file_intent else 2
            files_read = min(repo.file_count, 4 if query.multi_file_intent else 2)
            search_output_tok = 160 if query.multi_file_intent else 60
        elif repo.size_tier == "small":
            turns = 4 if query.multi_file_intent else 3
            files_read = 4 if query.multi_file_intent else 2
            search_output_tok = 320
        elif repo.size_tier == "medium":
            turns = 5 if query.multi_file_intent else 3
            files_read = 5 if query.multi_file_intent else 3
            search_output_tok = 520
        else:  # large
            turns = 5 if query.multi_file_intent else 4
            files_read = 6 if query.multi_file_intent else 3
            search_output_tok = 750

        # Cumulative conversation replay across turns (each tool result is re-sent in subsequent turns)
        fixed_turns = turns * _BASELINE_TOOL_OVERHEAD_PER_TURN
        prompt_and_outputs = turns * 180
        # Approximate triangular accumulation of read files across turns 2..turns
        replayed_reads = int(files_read * avg_file_tok * (1.0 + 0.55 * max(0, turns - 2)))
        replayed_search = int(search_output_tok * max(1, turns - 1))
        return int(fixed_turns + prompt_and_outputs + replayed_reads + replayed_search)

    def estimate_graphlox_tokens(
        self,
        repo: RepoProfile,
        query: QueryProfile,
        *,
        mcp_profile: str,
        context_budget: int,
    ) -> int:
        """Predict raw input tokens required when using GraphLox with a chosen MCP profile & budget."""
        overhead_per_turn = self.measure_mcp_profile_overhead(mcp_profile)
        avg_file_tok = min(800, max(90, int(round(repo.avg_file_bytes / 4.0))))

        if mcp_profile == "none":
            # Direct lightweight / path resolution: 2 turns, 0 MCP schema overhead
            turns = 2
            files_read = max(1, min(2, query.explicit_paths_count or 1))
            return int(
                turns * (_BASELINE_TOOL_OVERHEAD_PER_TURN + 140)
                + files_read * avg_file_tok
            )

        # GraphLox typically resolves in 2-3 turns: Turn 1 MCP context, Turn 2 targeted read (optional), Turn 3 answer
        turns = 3 if (query.multi_file_intent or repo.size_tier in ("medium", "large")) else 2
        # Context returned is usually ~60-75% of budget (capped by actual repo code size on tiny repos!)
        est_ctx_tok = min(int(context_budget * 0.68), max(220, int(repo.estimated_total_code_tokens * 0.45)))
        followup_reads = 1 if turns >= 3 else 0
        # Turn 1: base+mcp; Turn 2: base+mcp+ctx; Turn 3: base+mcp+ctx+followup
        total = turns * (_BASELINE_TOOL_OVERHEAD_PER_TURN + overhead_per_turn + 120)
        total += est_ctx_tok * max(1, turns - 1)
        total += followup_reads * avg_file_tok
        return int(total)

    def select_strategy(
        self,
        repo: RepoProfile,
        task_description: str,
        *,
        max_budget: int = 2400,
    ) -> StrategyDecision:
        """Choose the lowest-overhead, recall-safe retrieval strategy for ``(repo, task)``."""
        query = profile_query(task_description)
        base_est = self.estimate_baseline_exploration_tokens(repo, query)

        # Candidate evaluation with explicit recall-safety guardrails:
        # 1. Explicit-path, single-file localized task on tiny/small repo with small files -> direct_path_resolution
        if (
            repo.size_tier in ("tiny", "small")
            and query.explicit_paths_count == 1
            and not query.multi_file_intent
            and not query.wants_tests
            and repo.avg_file_bytes <= 6_000
        ):
            strategy = "direct_path_resolution"
            mcp_profile = "none"
            ctx_mode = "minimal"
            budget = min(max_budget, 600)
            rationale = (
                f"Single explicit file target in {repo.size_tier} repository "
                f"({repo.file_count} files, avg {repo.avg_file_bytes:.0f} B) with localized intent; "
                "direct path read avoids fixed MCP schema overhead."
            )
        # 2. Tiny repository with simple localized query (no cross-file/dependency/test intent) -> direct_lightweight
        elif (
            repo.size_tier == "tiny"
            and not query.multi_file_intent
            and not query.wants_tests
            and query.complexity == "simple"
            and repo.graph_density < 4.0
        ):
            strategy = "direct_lightweight"
            mcp_profile = "none"
            ctx_mode = "minimal"
            budget = min(max_budget, 600)
            rationale = (
                f"Tiny repository ({repo.file_count} files, {repo.total_code_bytes} B, "
                f"density={repo.graph_density}) with simple localized query; direct lightweight "
                "inspection beats fixed MCP schema overhead."
            )
        # 3. Tiny repository WITH multi-file/dependency/test/cross-language intent -> graphlox_minimal_mcp
        #    NEVER blindly bypass GraphLox when dependencies matter! Use 1-tool minimal MCP (~117 tok) + tight budget.
        elif repo.size_tier == "tiny":
            strategy = "graphlox_minimal_mcp"
            mcp_profile = "minimal"
            ctx_mode = "adaptive"
            budget = min(max_budget, 1200)
            rationale = (
                f"Tiny repository ({repo.file_count} files, {repo.language_count} lang(s), "
                f"density={repo.graph_density}) with {query.complexity} multi-file/dependency intent "
                f"({query.task_category}); selecting 1-tool minimal MCP profile (~80 schema tokens) "
                "with adaptive budgeting so complete tiny-file bodies fit in one pass without redundant follow-up reads."
            )
        # 4. Small repository: minimal MCP for simple/moderate tasks, hybrid/compact for complex cross-module tasks
        elif repo.size_tier == "small":
            if query.complexity == "complex" and (query.multi_file_intent or repo.graph_density >= 3.5):
                strategy = "graphlox_minimal_mcp"
                mcp_profile = "minimal"
                ctx_mode = "adaptive"
                budget = min(max_budget, 1400)
                # Compare minimal vs compact cost; prefer minimal unless multi-hop exploration needs extra tools
                min_est = self.estimate_graphlox_tokens(repo, query, mcp_profile="minimal", context_budget=budget)
                cmp_est = self.estimate_graphlox_tokens(repo, query, mcp_profile="compact", context_budget=budget)
                if query.task_category in ("change_impact", "cross_module_deps") and cmp_est < base_est * 0.65:
                    strategy = "hybrid_retrieval"
                    mcp_profile = "compact"
                    rationale = (
                        f"Small repository ({repo.file_count} files, {repo.symbol_count} symbols) with "
                        f"complex {query.task_category} intent; hybrid compact MCP + targeted reads "
                        f"yields predicted {round((1 - cmp_est / max(1, base_est)) * 100, 1)}% token reduction."
                    )
                else:
                    rationale = (
                        f"Small repository ({repo.file_count} files, {repo.symbol_count} symbols) with "
                        f"{query.complexity} intent; 1-tool minimal MCP saves ~{cmp_est - min_est} tokens "
                        "over 5-tool compact MCP while preserving dependency-aware context."
                    )
            else:
                strategy = "graphlox_minimal_mcp"
                mcp_profile = "minimal"
                ctx_mode = "balanced" if query.multi_file_intent else "minimal"
                budget = min(max_budget, 1100 if query.multi_file_intent else 850)
                rationale = (
                    f"Small repository ({repo.file_count} files, avg {repo.avg_file_bytes:.0f} B); "
                    "1-tool minimal MCP delivers dependency-aware retrieval with minimal schema tax."
                )
        # 5. Medium repository: compact MCP or hybrid_retrieval for complex cross-module tasks
        elif repo.size_tier == "medium":
            if query.complexity == "complex" or query.multi_file_intent:
                strategy = "hybrid_retrieval"
                mcp_profile = "compact"
                ctx_mode = "adaptive"
                budget = min(max_budget, 1800)
                rationale = (
                    f"Medium repository ({repo.file_count} files, {repo.symbol_count} symbols, "
                    f"{repo.edge_count} edges) with {query.complexity} {query.task_category} intent; "
                    "hybrid GraphLox compact MCP + targeted read minimizes exploratory turns."
                )
            else:
                strategy = "graphlox_minimal_mcp"
                mcp_profile = "minimal"
                ctx_mode = "adaptive"
                budget = min(max_budget, 1400)
                rationale = (
                    f"Medium repository ({repo.file_count} files) with localized {query.complexity} query; "
                    "minimal 1-tool MCP avoids unused secondary tool schemas."
                )
        # 6. Large repository: full benefit of GraphLox retrieval — prefer minimal 1-tool MCP
        #    when single-pass get_task_context suffices, and compact 5-tool MCP for multi-hop
        #    change-impact / cross-module dependency exploration.
        else:
            if query.task_category in ("change_impact", "cross_module_deps"):
                strategy = "hybrid_retrieval"
                mcp_profile = "compact"
                ctx_mode = "adaptive"
                budget = min(max_budget, 1800)
                rationale = (
                    f"Large repository ({repo.file_count} files, {repo.symbol_count} symbols, "
                    f"{repo.edge_count} edges) with multi-hop {query.task_category} intent; "
                    "hybrid compact 5-tool MCP + targeted read minimizes exploratory turns."
                )
            elif query.complexity == "complex" or query.multi_file_intent or query.explicit_paths_count >= 1:
                strategy = "hybrid_retrieval"
                mcp_profile = "minimal"
                ctx_mode = "adaptive"
                budget = min(max_budget, 1600)
                rationale = (
                    f"Large repository ({repo.file_count} files, {repo.symbol_count} symbols, "
                    f"{repo.edge_count} edges) with {query.complexity} {query.task_category} intent; "
                    "hybrid 1-tool minimal MCP (get_task_context) + targeted read cuts ~340 schema "
                    "tokens/turn vs 5-tool compact while preserving full dependency retrieval."
                )
            else:
                strategy = "graphlox_compact_mcp"
                mcp_profile = "compact"
                ctx_mode = "adaptive"
                budget = min(max_budget, 1600)
                rationale = (
                    f"Large repository ({repo.file_count} files, {repo.symbol_count} symbols); "
                    "compact 5-tool MCP provides high-recall symbol & dependency navigation."
                )

        gx_est = self.estimate_graphlox_tokens(
            repo,
            query,
            mcp_profile=mcp_profile,
            context_budget=budget,
        )
        schema_overhead = self.measure_mcp_profile_overhead(mcp_profile)
        delta = gx_est - base_est
        savings_pct = round(((base_est - gx_est) / max(1, base_est)) * 100.0, 2)

        return StrategyDecision(
            strategy=strategy,
            recommended_mcp_profile=mcp_profile,
            recommended_context_mode=ctx_mode,
            recommended_token_budget=budget,
            schema_overhead_per_turn_tokens=schema_overhead,
            expected_baseline_tokens=base_est,
            expected_graphlox_tokens=gx_est,
            estimated_net_token_delta=delta,
            estimated_net_savings_pct=savings_pct,
            repo_profile=repo.to_dict(),
            query_profile=query.to_dict(),
            rationale=rationale,
        )

    def recommend_default_mcp_profile(self, repo: RepoProfile) -> str:
        """Select the default MCP tool profile for ``tool_profile='adaptive'`` at server startup."""
        if repo.size_tier in ("tiny", "small"):
            return "minimal"
        return "compact"
