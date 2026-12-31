"""Task-Aware Dependency Expansion over real CodeGraph edges (v2.0.0-task-aware).

Expands from discovered seed symbols along real graph relationships (IMPORTS, CALLS,
INHERITS, REFERENCES, CONTAINS) with bounded traversal depth and fanout, distinguishing
confirmed graph edges from inferred test links and ranking by task relevance.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Any

from graphlox.models import CodeGraph, RelationshipType, ResolutionStatus, SymbolType
from graphlox.product.discovery import DiscoveryMatch, is_test_path
from graphlox.product.task_understanding.engine import split_identifier
from graphlox.product.task_understanding.models import TaskSpec

_EDGE_PRIORITY: dict[RelationshipType, float] = {
    RelationshipType.CALLS: 1.00,
    RelationshipType.INHERITS: 0.92,
    RelationshipType.IMPORTS: 0.85,
    RelationshipType.TESTS: 0.78,
    RelationshipType.CONTAINS: 0.65,
}


@dataclass(frozen=True, slots=True)
class ExpandedDependency:
    """One dependency symbol discovered through bounded graph traversal."""

    symbol_id: str
    file_id: str
    relative_path: str
    symbol_name: str
    qualified_name: str
    symbol_type: str
    depth: int
    edge_provenance: str  # "confirmed_graph_edge" | "inferred_test_link"
    relation_types: tuple[str, ...]
    via_symbol_id: str
    via_symbol_name: str
    relevance_score: float
    reason: str
    is_test_file: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "symbol_id": self.symbol_id,
            "file_id": self.file_id,
            "relative_path": self.relative_path,
            "symbol_name": self.symbol_name,
            "qualified_name": self.qualified_name,
            "symbol_type": self.symbol_type,
            "depth": self.depth,
            "edge_provenance": self.edge_provenance,
            "relation_types": list(self.relation_types),
            "via_symbol_id": self.via_symbol_id,
            "via_symbol_name": self.via_symbol_name,
            "relevance_score": round(self.relevance_score, 6),
            "reason": self.reason,
            "is_test_file": self.is_test_file,
        }


class TaskAwareDependencyExpander:
    """Bounded, provenance-preserving dependency expansion using actual :class:`CodeGraph` edges."""

    def __init__(
        self,
        *,
        max_depth: int = 2,
        max_neighbors_per_node: int = 8,
        max_expanded_total: int = 30,
        include_related_tests: bool = True,
    ) -> None:
        if max_depth < 1:
            raise ValueError("max_depth must be >= 1")
        self._max_depth = max_depth
        self._max_neighbors = max_neighbors_per_node
        self._max_total = max_expanded_total
        self._include_tests = include_related_tests

    def expand(
        self,
        graph: CodeGraph,
        seeds: tuple[DiscoveryMatch, ...] | list[DiscoveryMatch],
        task_spec: TaskSpec,
    ) -> tuple[ExpandedDependency, ...]:
        """Traverse real graph edges from *seeds* and return ranked :class:`ExpandedDependency` items."""
        if not seeds:
            return ()

        file_path_map = {sf.file_id: sf.relative_path for sf in graph.source_files()}
        query_terms = set(task_spec.search_terms) | {
            st for dh in task_spec.dependency_hints for st in split_identifier(dh)
        }
        seed_ids = {s.symbol_id for s in seeds}
        seed_scores = {s.symbol_id: s.score for s in seeds}

        # Best discovered record per expanded symbol_id
        best: dict[str, ExpandedDependency] = {}
        queue: deque[tuple[str, str, int, float]] = deque()
        for s in seeds[:12]:
            queue.append((s.symbol_id, s.qualified_name, 0, s.score))

        visited_depth: dict[str, int] = {s.symbol_id: 0 for s in seeds[:12]}

        while queue:
            cur_id, cur_name, depth, cur_score = queue.popleft()
            if depth >= self._max_depth:
                continue

            # Gather confirmed outgoing (dependencies) and incoming (callers/importers) edges
            neighbors: list[tuple[str, RelationshipType, str]] = []
            for rel in graph.outgoing_relationships(cur_id):
                if rel.resolution_status != ResolutionStatus.RESOLVED:
                    continue
                if rel.target_symbol_id == cur_id:
                    continue
                neighbors.append((rel.target_symbol_id, rel.relation_type, "outgoing"))
            for rel in graph.incoming_relationships(cur_id):
                if rel.resolution_status != ResolutionStatus.RESOLVED:
                    continue
                if rel.source_symbol_id == cur_id:
                    continue
                neighbors.append((rel.source_symbol_id, rel.relation_type, "incoming"))

            scored_neighbors: list[tuple[float, str, RelationshipType, str, Any]] = []
            for nb_id, rtype, direction in neighbors:
                if nb_id in seed_ids:
                    continue
                sym = graph.get_symbol(nb_id)
                if sym is None or sym.symbol_type in (SymbolType.IMPORT, SymbolType.MODULE):
                    continue
                fpath = file_path_map.get(sym.file_id, "")
                if not fpath:
                    continue
                qname = sym.qualified_name or sym.name
                toks = set(split_identifier(qname)) | set(split_identifier(fpath))
                overlap = len(toks & query_terms)
                task_affinity = min(1.0, overlap / 3.0) if query_terms else 0.0
                edge_w = _EDGE_PRIORITY.get(rtype, 0.5)
                hop_decay = 0.72 ** (depth + 1)
                dir_bonus = 1.0 if direction == "outgoing" else 0.90
                rel_score = (0.55 * cur_score * edge_w + 0.45 * task_affinity) * hop_decay * dir_bonus
                scored_neighbors.append((rel_score, nb_id, rtype, direction, sym))

            scored_neighbors.sort(key=lambda x: (-x[0], x[1]))
            for rel_score, nb_id, rtype, direction, sym in scored_neighbors[: self._max_neighbors]:
                fpath = file_path_map.get(sym.file_id, "")
                qname = sym.qualified_name or sym.name
                test_flag = is_test_path(fpath)
                verb = f"{cur_name} --{rtype.value}--> {qname}" if direction == "outgoing" else f"{qname} --{rtype.value}--> {cur_name}"
                cand = ExpandedDependency(
                    symbol_id=nb_id,
                    file_id=sym.file_id,
                    relative_path=fpath,
                    symbol_name=sym.name,
                    qualified_name=qname,
                    symbol_type=sym.symbol_type.value,
                    depth=depth + 1,
                    edge_provenance="confirmed_graph_edge",
                    relation_types=(rtype.value,),
                    via_symbol_id=cur_id,
                    via_symbol_name=cur_name,
                    relevance_score=rel_score,
                    reason=f"Confirmed {direction} {rtype.value} edge ({verb})",
                    is_test_file=test_flag,
                )
                prev = best.get(nb_id)
                if prev is None or cand.relevance_score > prev.relevance_score:
                    best[nb_id] = cand
                if nb_id not in visited_depth or depth + 1 < visited_depth[nb_id]:
                    visited_depth[nb_id] = depth + 1
                    queue.append((nb_id, qname, depth + 1, rel_score))

        # Optional related test discovery (explicitly labeled inferred_test_link if no direct graph edge)
        if self._include_tests:
            seed_stems: set[str] = set()
            for s in seeds[:6]:
                if s.is_test_file:
                    continue
                parts = s.relative_path.replace("\\", "/").split("/")
                stem = parts[-1].removesuffix(".py").lower()
                if len(stem) >= 4 and stem != "__init__":
                    seed_stems.add(stem)
                if len(parts) >= 2:
                    pkg = parts[-2].lower()
                    if len(pkg) >= 4 and pkg not in ("src", "lib", "core", "utils", "common"):
                        seed_stems.add(pkg)
            if seed_stems:
                for sym in graph.symbols():
                    if (
                        sym.symbol_id in seed_ids
                        or sym.symbol_id in best
                        or sym.symbol_type in (SymbolType.IMPORT, SymbolType.MODULE)
                    ):
                        continue
                    fpath = file_path_map.get(sym.file_id, "")
                    if not fpath or not is_test_path(fpath):
                        continue
                    low_path = fpath.lower()
                    matched_stems = [st for st in seed_stems if st in low_path]
                    if not matched_stems:
                        continue
                    qname = sym.qualified_name or sym.name
                    top_seed = seeds[0]
                    best[sym.symbol_id] = ExpandedDependency(
                        symbol_id=sym.symbol_id,
                        file_id=sym.file_id,
                        relative_path=fpath,
                        symbol_name=sym.name,
                        qualified_name=qname,
                        symbol_type=sym.symbol_type.value,
                        depth=1,
                        edge_provenance="inferred_test_link",
                        relation_types=("TESTS_MODULE",),
                        via_symbol_id=top_seed.symbol_id,
                        via_symbol_name=top_seed.qualified_name,
                        relevance_score=min(0.45, 0.35 * max(seed_scores.values(), default=0.5)),
                        reason=f"Inferred related test file matching module stem(s): {', '.join(sorted(matched_stems))}",
                        is_test_file=True,
                    )

        ranked = sorted(
            best.values(),
            key=lambda d: (-d.relevance_score, d.depth, d.relative_path, d.qualified_name),
        )
        return tuple(ranked[: self._max_total])
