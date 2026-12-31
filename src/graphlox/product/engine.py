"""Unified Task-Aware Retrieval Engine (Product Layer v2.0.0-task-aware).

Orchestrates:
  1. Source freshness audit (and optional incremental reconciliation).
  2. Deterministic Task Understanding -> ``TaskSpec``.
  3. Hybrid Candidate Discovery (BM25 + exact + trigram + concept vocab + path + graph).
  4. Bounded Task-Aware Dependency Expansion (real CodeGraph edges + provenance).
  5. Source-Grounded Context Builder & Patch-Readiness Representation (exact line ranges,
     preserved indentation, imports, surrounding lines, SHA-256 freshness).
  6. Redundancy-aware Ranking & Exact Token Budget Management with omission reporting.
  7. Structured failure diagnostics (categories A–L) with zero fabricated source.

Strictly isolated from frozen ADCO v1.1, ADCO v1.2.1, and Spec 37.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

from graphlox.ingestion.incremental import IncrementalUpdateResult
from graphlox.interfaces.tokenizer import TokenizerInterface
from graphlox.models import CodeGraph
from graphlox.optimization.tokenizer import TiktokenTokenizer
from graphlox.product.context_builder import PatchReadinessContext, SourceGroundedContextBuilder
from graphlox.product.discovery import DiscoveryMatch, HybridCandidateDiscovery
from graphlox.product.expansion import ExpandedDependency, TaskAwareDependencyExpander
from graphlox.product.freshness import FreshnessReport, SourceFreshnessManager
from graphlox.product.literal_index import FilteredLiteralIndex
from graphlox.product.ranking import (
    BudgetAllocationResult,
    TaskAwareRanker,
    TokenBudgetManager,
)
from graphlox.product.task_understanding import TaskSpec, TaskUnderstandingEngine

PRODUCT_ENGINE_VERSION = "2.0.0-task-aware"


class DiagnosticCategory(StrEnum):
    """Explicit failure/warning categories (A–L) reported transparently to callers."""

    MALFORMED_SOURCE = "malformed_source"
    UNSUPPORTED_SYNTAX = "unsupported_syntax"
    MISSING_SYMBOL = "missing_symbol"
    UNRESOLVED_DEPENDENCY = "unresolved_dependency"
    MISSING_SPAN = "missing_span"
    STALE_INDEX = "stale_index"
    MISSING_CONTEXT = "missing_context"
    CONTEXT_TRUNCATION = "context_truncation"
    BUDGET_OVERFLOW = "budget_overflow"
    RETRIEVAL_AMBIGUITY = "retrieval_ambiguity"
    PARSER_FAILURE = "parser_failure"
    GRAPH_INCONSISTENCY = "graph_inconsistency"


@dataclass(frozen=True, slots=True)
class RetrievalDiagnostic:
    """One structured warning or failure diagnostic."""

    category: DiagnosticCategory
    severity: str  # "warning" | "error"
    message: str

    def to_dict(self) -> dict[str, str]:
        return {
            "category": self.category.value,
            "severity": self.severity,
            "message": self.message,
        }


@dataclass(frozen=True, slots=True)
class TaskAwareRetrievalResult:
    """Complete, transparent output of :class:`TaskAwareRetrievalEngine.retrieve`."""

    engine_version: str
    task_spec: TaskSpec
    discovery_matches: tuple[DiscoveryMatch, ...]
    expanded_dependencies: tuple[ExpandedDependency, ...]
    budget_result: BudgetAllocationResult
    patch_readiness: PatchReadinessContext
    freshness: FreshnessReport
    diagnostics: tuple[RetrievalDiagnostic, ...]
    confidence: float
    uncertainty_notes: tuple[str, ...]
    elapsed_ms: float

    @property
    def rendered_context(self) -> str:
        return self.budget_result.rendered_text

    def to_dict(self) -> dict[str, Any]:
        return {
            "engine_version": self.engine_version,
            "confidence": round(self.confidence, 4),
            "elapsed_ms": round(self.elapsed_ms, 2),
            "task_spec": self.task_spec.to_dict(),
            "freshness": self.freshness.to_dict(),
            "budget": self.budget_result.to_dict(),
            "patch_readiness": self.patch_readiness.to_dict(),
            "diagnostics": [d.to_dict() for d in self.diagnostics],
            "uncertainty_notes": list(self.uncertainty_notes),
        }


class TaskAwareRetrievalEngine:
    """Product-grade, task-aware, source-grounded repository retrieval engine."""

    def __init__(
        self,
        *,
        freshness_manager: SourceFreshnessManager,
        task_engine: TaskUnderstandingEngine | None = None,
        discovery: HybridCandidateDiscovery | None = None,
        expander: TaskAwareDependencyExpander | None = None,
        ranker: TaskAwareRanker | None = None,
        tokenizer: TokenizerInterface | None = None,
    ) -> None:
        self._freshness = freshness_manager
        self._task_engine = task_engine or TaskUnderstandingEngine()
        self._discovery = discovery or HybridCandidateDiscovery()
        self._expander = expander or TaskAwareDependencyExpander()
        self._ranker = ranker or TaskAwareRanker()
        self._tokenizer = tokenizer or TiktokenTokenizer()
        self._literal_index: FilteredLiteralIndex | None = None
        self._literal_graph_id: int | None = None

    @classmethod
    def from_repository(
        cls,
        repo_root: Path | str,
        *,
        enable_oop_resolution: bool = True,
    ) -> TaskAwareRetrievalEngine:
        fm = SourceFreshnessManager(repo_root, enable_oop_resolution=enable_oop_resolution)
        return cls(freshness_manager=fm)

    @classmethod
    def from_graph(
        cls,
        graph: CodeGraph,
        repo_root: Path | str,
    ) -> TaskAwareRetrievalEngine:
        fm = SourceFreshnessManager(repo_root, graph=graph)
        return cls(freshness_manager=fm)

    @property
    def graph(self) -> CodeGraph:
        return self._freshness.graph

    def check_freshness(self) -> FreshnessReport:
        return self._freshness.check_freshness()

    def reconcile(self, *, force_full: bool = False) -> IncrementalUpdateResult:
        res = self._freshness.reconcile(force_full=force_full)
        self._literal_index = None
        self._literal_graph_id = None
        return res

    def _get_literal_index(self) -> FilteredLiteralIndex:
        gid = id(self._freshness.graph)
        if self._literal_index is None or self._literal_graph_id != gid:
            self._literal_index = FilteredLiteralIndex.build(
                self._freshness.graph, self._freshness.repo_root
            )
            self._literal_graph_id = gid
        return self._literal_index

    def retrieve(
        self,
        task_description: str,
        *,
        token_budget: int = 4000,
        surrounding_lines: int = 3,
        include_line_numbers: bool = True,
        include_tests: bool | None = None,
        auto_reconcile: bool = False,
        top_k_discovery: int = 40,
        enable_literal_index: bool = True,
        enable_diversity: bool = True,
    ) -> TaskAwareRetrievalResult:
        """Execute the full task-aware retrieval pipeline and return source-grounded context."""
        t0 = time.perf_counter()
        diagnostics: list[RetrievalDiagnostic] = []
        uncertainty: list[str] = []

        freshness = self._freshness.check_freshness()
        if not freshness.is_fresh:
            if auto_reconcile:
                self._freshness.reconcile()
                freshness = self._freshness.check_freshness()
            else:
                diagnostics.append(
                    RetrievalDiagnostic(
                        category=DiagnosticCategory.STALE_INDEX,
                        severity="warning",
                        message=(
                            f"Index is stale: {len(freshness.modified_files)} modified, "
                            f"{len(freshness.deleted_files)} deleted, "
                            f"{len(freshness.added_files)} added, "
                            f"{len(freshness.renamed_files)} renamed. Call reconcile() to refresh."
                        ),
                    )
                )
        for err_path, err_reason in freshness.scan_errors:
            diagnostics.append(
                RetrievalDiagnostic(
                    category=DiagnosticCategory.PARSER_FAILURE,
                    severity="warning",
                    message=f"Scan/parse error on {err_path}: {err_reason}",
                )
            )

        graph = self._freshness.graph
        task_spec = self._task_engine.understand(task_description, graph=graph)

        for amb in task_spec.unresolved_ambiguity:
            uncertainty.append(amb)
            diagnostics.append(
                RetrievalDiagnostic(
                    category=DiagnosticCategory.RETRIEVAL_AMBIGUITY,
                    severity="warning",
                    message=amb,
                )
            )
        for unk in task_spec.unknown_information:
            uncertainty.append(unk)

        lit_idx = self._get_literal_index() if enable_literal_index else None
        discovery_matches = self._discovery.discover(
            graph,
            task_spec,
            top_k=top_k_discovery,
            include_tests=include_tests,
            literal_index=lit_idx,
        )
        expanded_deps = self._expander.expand(graph, discovery_matches, task_spec)
        ranked = self._ranker.rank(
            discovery_matches=discovery_matches,
            expanded_dependencies=expanded_deps,
            task_spec=task_spec,
        )

        ctx_builder = SourceGroundedContextBuilder(
            surrounding_lines=surrounding_lines,
            allow_stale_source=False,
        )
        budget_mgr = TokenBudgetManager(tokenizer=self._tokenizer)
        budget_res = budget_mgr.allocate(
            graph=graph,
            repo_root=self._freshness.repo_root,
            ranked_candidates=ranked,
            context_builder=ctx_builder,
            token_budget=token_budget,
            include_line_numbers=include_line_numbers,
            enable_diversity=enable_diversity,
        )

        if not budget_res.selected_blocks:
            diagnostics.append(
                RetrievalDiagnostic(
                    category=DiagnosticCategory.MISSING_CONTEXT,
                    severity="error",
                    message="No fresh, grounded source blocks could be selected for this task.",
                )
            )
            uncertainty.append("No matching repository source blocks were retrieved.")

        if budget_res.graceful_degradations > 0:
            diagnostics.append(
                RetrievalDiagnostic(
                    category=DiagnosticCategory.CONTEXT_TRUNCATION,
                    severity="warning",
                    message=(
                        f"{budget_res.graceful_degradations} block(s) degraded from verbatim "
                        "source to summary_only to fit within token budget."
                    ),
                )
            )

        stale_omitted = [o for o in budget_res.omitted_candidates if o.reason == "stale_or_unavailable"]
        if stale_omitted:
            diagnostics.append(
                RetrievalDiagnostic(
                    category=DiagnosticCategory.STALE_INDEX,
                    severity="warning",
                    message=(
                        f"{len(stale_omitted)} candidate(s) omitted because disk source was stale "
                        "or unavailable (never fabricated)."
                    ),
                )
            )

        # Overall retrieval confidence
        top_score = discovery_matches[0].score if discovery_matches else 0.0
        overall_conf = max(
            0.0,
            min(
                1.0,
                0.50 * task_spec.confidence
                + 0.40 * min(1.0, top_score * 1.4)
                + (0.10 if budget_res.selected_blocks else -0.25),
            ),
        )
        if overall_conf < 0.45:
            uncertainty.append(
                f"Low overall retrieval confidence ({overall_conf:.2f}); verify repository coverage."
            )

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return TaskAwareRetrievalResult(
            engine_version=PRODUCT_ENGINE_VERSION,
            task_spec=task_spec,
            discovery_matches=discovery_matches,
            expanded_dependencies=expanded_deps,
            budget_result=budget_res,
            patch_readiness=budget_res.patch_readiness,
            freshness=freshness,
            diagnostics=tuple(diagnostics),
            confidence=overall_conf,
            uncertainty_notes=tuple(dict.fromkeys(uncertainty)),
            elapsed_ms=elapsed_ms,
        )
