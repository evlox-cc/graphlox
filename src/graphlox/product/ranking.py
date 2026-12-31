"""Task-Aware Ranking & Exact Token Budget Management (v2.0.0-task-aware).

Implements:
- Documented, transparent multi-signal ranking over discovery + dependency candidates.
- Redundancy-aware selection (prevents overlapping spans in the same file from wasting budget).
- Minimum-relevance stopping (avoids filling budget with low-value files).
- Exact ``TiktokenTokenizer`` accounting on the actual rendered context text.
- Graceful degradation from verbatim source to summary when budget is tight.
- Complete omission reporting (symbol, file, and exact omission reason).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from graphlox.interfaces.tokenizer import TokenizerInterface
from graphlox.models import CodeGraph
from graphlox.optimization.tokenizer import TiktokenTokenizer
from graphlox.product.context_builder import (
    PatchReadinessContext,
    SourceGroundedBlock,
    SourceGroundedContextBuilder,
)
from graphlox.product.discovery import DiscoveryMatch
from graphlox.product.expansion import ExpandedDependency
from graphlox.product.task_understanding.models import TaskSpec

# Documented ranking weights combining discovery relevance, dependency proximity, and confidence
RANKING_SIGNALS: dict[str, float] = {
    "seed_discovery_score": 0.65,
    "dependency_relevance_score": 0.35,
    "confirmed_edge_bonus": 0.08,
    "min_relevance_cutoff": 0.06,
}


@dataclass(frozen=True, slots=True)
class RankedCandidate:
    """Unified ranked candidate merging discovery and dependency-expansion evidence."""

    symbol_id: str
    relative_path: str
    qualified_name: str
    score: float
    is_seed: bool
    is_test_file: bool
    explanation: str
    dependency_evidence: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class OmittedCandidate:
    """Record explaining why a ranked candidate was omitted from the final context."""

    symbol_id: str
    relative_path: str
    qualified_name: str
    score: float
    reason: str  # "budget_exceeded" | "duplicate_span_covered" | "low_relevance_cutoff" | "stale_or_unavailable"

    def to_dict(self) -> dict[str, Any]:
        return {
            "symbol_id": self.symbol_id,
            "relative_path": self.relative_path,
            "qualified_name": self.qualified_name,
            "score": round(self.score, 6),
            "reason": self.reason,
        }


@dataclass(frozen=True, slots=True)
class BudgetAllocationResult:
    """Exact token-budget allocation and omission summary."""

    total_budget: int
    tokens_used: int
    remaining_budget: int
    selected_blocks: tuple[SourceGroundedBlock, ...]
    selected_files: tuple[str, ...]
    selected_symbols: tuple[str, ...]
    omitted_candidates: tuple[OmittedCandidate, ...]
    graceful_degradations: int
    rendered_text: str
    patch_readiness: PatchReadinessContext

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_budget": self.total_budget,
            "tokens_used": self.tokens_used,
            "remaining_budget": self.remaining_budget,
            "selected_file_count": len(self.selected_files),
            "selected_symbol_count": len(self.selected_symbols),
            "selected_files": list(self.selected_files),
            "selected_symbols": list(self.selected_symbols),
            "omitted_count": len(self.omitted_candidates),
            "omitted_candidates": [o.to_dict() for o in self.omitted_candidates],
            "graceful_degradations": self.graceful_degradations,
        }


class TaskAwareRanker:
    """Combines hybrid discovery matches and expanded dependencies with clear explanations."""

    def rank(
        self,
        *,
        discovery_matches: tuple[DiscoveryMatch, ...] | list[DiscoveryMatch],
        expanded_dependencies: tuple[ExpandedDependency, ...] | list[ExpandedDependency],
        task_spec: TaskSpec,
    ) -> tuple[RankedCandidate, ...]:
        del task_spec
        merged: dict[str, RankedCandidate] = {}

        for m in discovery_matches:
            expl = "; ".join(m.evidence) if m.evidence else f"Matched via {', '.join(m.matched_methods)}"
            merged[m.symbol_id] = RankedCandidate(
                symbol_id=m.symbol_id,
                relative_path=m.relative_path,
                qualified_name=m.qualified_name,
                score=m.score,
                is_seed=True,
                is_test_file=m.is_test_file,
                explanation=expl,
                dependency_evidence=(),
            )

        for dep in expanded_dependencies:
            bonus = 0.12 if dep.edge_provenance == "confirmed_graph_edge" else 0.0
            dep_score = dep.relevance_score + bonus
            prev = merged.get(dep.symbol_id)
            if prev is not None:
                new_score = prev.score + 0.35 * dep_score
                merged[dep.symbol_id] = RankedCandidate(
                    symbol_id=prev.symbol_id,
                    relative_path=prev.relative_path,
                    qualified_name=prev.qualified_name,
                    score=new_score,
                    is_seed=True,
                    is_test_file=prev.is_test_file,
                    explanation=f"{prev.explanation}; {dep.reason}",
                    dependency_evidence=(*prev.dependency_evidence, dep.reason),
                )
            else:
                merged[dep.symbol_id] = RankedCandidate(
                    symbol_id=dep.symbol_id,
                    relative_path=dep.relative_path,
                    qualified_name=dep.qualified_name,
                    score=dep_score,
                    is_seed=False,
                    is_test_file=dep.is_test_file,
                    explanation=dep.reason,
                    dependency_evidence=(dep.reason,),
                )

        ranked = sorted(
            merged.values(),
            key=lambda c: (-c.score, 0 if c.is_seed else 1, c.relative_path, c.qualified_name),
        )
        return tuple(ranked)


class TokenBudgetManager:
    """Redundancy-aware, exact-tokenizer budget manager with graceful degradation."""

    def __init__(
        self,
        *,
        tokenizer: TokenizerInterface | None = None,
        min_relevance_cutoff: float = RANKING_SIGNALS["min_relevance_cutoff"],
    ) -> None:
        self._tokenizer = tokenizer or TiktokenTokenizer()
        self._min_cutoff = min_relevance_cutoff

    def allocate(
        self,
        *,
        graph: CodeGraph,
        repo_root: Path | str,
        ranked_candidates: tuple[RankedCandidate, ...] | list[RankedCandidate],
        context_builder: SourceGroundedContextBuilder,
        token_budget: int,
        include_line_numbers: bool = True,
        enable_diversity: bool = True,
    ) -> BudgetAllocationResult:
        if token_budget <= 0:
            raise ValueError(f"token_budget must be > 0, got {token_budget}")

        selected: list[SourceGroundedBlock] = []
        omitted: list[OmittedCandidate] = []
        covered_ranges_by_file: dict[str, list[tuple[int, int]]] = {}
        seed_ids: set[str] = {c.symbol_id for c in ranked_candidates if c.is_seed}
        degradations = 0
        current_tokens = 40

        # Two-pass diversity-aware ordering:
        # Pass 1: top-ranked candidate per distinct file (prevents single-file budget hogging).
        # Pass 2: remaining candidates in original rank order to deepen top files.
        if enable_diversity:
            seen_files_pass1: set[str] = set()
            pass1: list[RankedCandidate] = []
            pass2: list[RankedCandidate] = []
            for cand in ranked_candidates:
                if cand.relative_path not in seen_files_pass1:
                    seen_files_pass1.add(cand.relative_path)
                    pass1.append(cand)
                else:
                    pass2.append(cand)
            ordered_passes: list[tuple[bool, RankedCandidate]] = [
                *((True, c) for c in pass1),
                *((False, c) for c in pass2),
            ]
        else:
            ordered_passes = [(False, c) for c in ranked_candidates]

        pass1_soft_cap = max(350, min(900, token_budget // 3))

        for is_pass1, cand in ordered_passes:
            if cand.score < self._min_cutoff:
                omitted.append(
                    OmittedCandidate(
                        symbol_id=cand.symbol_id,
                        relative_path=cand.relative_path,
                        qualified_name=cand.qualified_name,
                        score=cand.score,
                        reason="low_relevance_cutoff",
                    )
                )
                continue

            # Check bidirectional substantial span overlap before reading disk
            span = graph.get_span(cand.symbol_id)
            if span is not None:
                existing_ranges = covered_ranges_by_file.get(cand.relative_path, [])
                cand_len = max(1, span.end_line - span.start_line + 1)
                is_dup = False
                for s, e in existing_ranges:
                    inter = max(0, min(e, span.end_line) - max(s, span.start_line) + 1)
                    if inter > 0 and (
                        (s <= span.start_line and span.end_line <= e)
                        or (inter / min(cand_len, max(1, e - s + 1)) >= 0.75)
                    ):
                        is_dup = True
                        break
                if is_dup:
                    omitted.append(
                        OmittedCandidate(
                            symbol_id=cand.symbol_id,
                            relative_path=cand.relative_path,
                            qualified_name=cand.qualified_name,
                            score=cand.score,
                            reason="duplicate_span_covered",
                        )
                    )
                    continue

            blk = context_builder.build_block(
                graph=graph,
                repo_root=repo_root,
                symbol_id=cand.symbol_id,
                retrieval_reason=cand.explanation,
                score=cand.score,
                is_test_file=cand.is_test_file,
                extra_dependency_evidence=cand.dependency_evidence,
                summary_only=False,
            )
            if blk is None or blk.representation_kind == "unavailable":
                omitted.append(
                    OmittedCandidate(
                        symbol_id=cand.symbol_id,
                        relative_path=cand.relative_path,
                        qualified_name=cand.qualified_name,
                        score=cand.score,
                        reason="stale_or_unavailable",
                    )
                )
                continue

            rendered_blk = blk.render(include_line_numbers=include_line_numbers)
            blk_tokens = self._tokenizer.count_tokens(rendered_blk) + 4

            # In Pass 1, if a single non-top-1 block is oversized (> pass1_soft_cap), prefer
            # summary_only so other high-ranked files aren't starved out.
            exceeds_soft_cap = (
                enable_diversity
                and is_pass1
                and (
                    (len(selected) >= 1 and blk_tokens > pass1_soft_cap)
                    or (len(selected) == 0 and len(pass1) > 1 and blk_tokens > int(token_budget * 0.65))
                )
            )

            if not exceeds_soft_cap and current_tokens + blk_tokens <= token_budget:
                selected.append(blk)
                current_tokens += blk_tokens
                if blk.context_start_line is not None and blk.context_end_line is not None:
                    covered_ranges_by_file.setdefault(blk.relative_path, []).append(
                        (blk.context_start_line, blk.context_end_line)
                    )
                continue

            # Graceful degradation: try summary_only if verbatim source exceeded remaining/soft budget
            summary_blk = context_builder.build_block(
                graph=graph,
                repo_root=repo_root,
                symbol_id=cand.symbol_id,
                retrieval_reason=cand.explanation,
                score=cand.score,
                is_test_file=cand.is_test_file,
                extra_dependency_evidence=cand.dependency_evidence,
                summary_only=True,
            )
            if summary_blk is not None:
                sum_tokens = (
                    self._tokenizer.count_tokens(
                        summary_blk.render(include_line_numbers=include_line_numbers)
                    )
                    + 4
                )
                if current_tokens + sum_tokens <= token_budget:
                    selected.append(summary_blk)
                    current_tokens += sum_tokens
                    degradations += 1
                    continue

            omitted.append(
                OmittedCandidate(
                    symbol_id=cand.symbol_id,
                    relative_path=cand.relative_path,
                    qualified_name=cand.qualified_name,
                    score=cand.score,
                    reason="budget_exceeded",
                )
            )

        patch_ctx = context_builder.build_patch_readiness_context(
            blocks=selected,
            seed_symbol_ids=seed_ids,
            include_line_numbers=include_line_numbers,
        )
        exact_tokens = self._tokenizer.count_tokens(patch_ctx.rendered_text)

        # Final hard-budget guard (drop lowest-priority tail blocks if header overhead pushed over)
        while exact_tokens > token_budget and selected:
            dropped = selected.pop()
            omitted.append(
                OmittedCandidate(
                    symbol_id=dropped.symbol_id,
                    relative_path=dropped.relative_path,
                    qualified_name=dropped.qualified_name,
                    score=dropped.score,
                    reason="budget_exceeded",
                )
            )
            patch_ctx = context_builder.build_patch_readiness_context(
                blocks=selected,
                seed_symbol_ids=seed_ids,
                include_line_numbers=include_line_numbers,
            )
            exact_tokens = self._tokenizer.count_tokens(patch_ctx.rendered_text)

        return BudgetAllocationResult(
            total_budget=token_budget,
            tokens_used=exact_tokens,
            remaining_budget=max(0, token_budget - exact_tokens),
            selected_blocks=tuple(selected),
            selected_files=tuple(sorted({b.relative_path for b in selected})),
            selected_symbols=tuple(b.qualified_name for b in selected),
            omitted_candidates=tuple(omitted),
            graceful_degradations=degradations,
            rendered_text=patch_ctx.rendered_text,
            patch_readiness=patch_ctx,
        )
