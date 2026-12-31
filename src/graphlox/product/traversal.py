"""Graph Traversal, Task-Specific Policies, Shortest Path, and Transitive Impact Analysis."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Any

from graphlox.product.graph_model import EdgeKind, GraphNode, NodeKind, RepoGraph

TASK_TRAVERSAL_POLICIES: dict[str, set[EdgeKind]] = {
    "feature": {
        EdgeKind.CALLS,
        EdgeKind.INSTANTIATES,
        EdgeKind.IMPORTS,
        EdgeKind.IMPORTS_FROM,
        EdgeKind.INHERITS,
        EdgeKind.IMPLEMENTS,
        EdgeKind.TESTS,
        EdgeKind.DECLARES_ROUTE,
    },
    "bug_fix": {
        EdgeKind.CALLS,
        EdgeKind.INDIRECT_CALL,
        EdgeKind.INSTANTIATES,
        EdgeKind.OVERRIDES,
        EdgeKind.IMPORTS_FROM,
        EdgeKind.TESTS,
    },
    "refactor": {
        EdgeKind.CALLS,
        EdgeKind.INDIRECT_CALL,
        EdgeKind.INSTANTIATES,
        EdgeKind.IMPORTS,
        EdgeKind.IMPORTS_FROM,
        EdgeKind.RE_EXPORTS,
        EdgeKind.INHERITS,
        EdgeKind.IMPLEMENTS,
        EdgeKind.OVERRIDES,
        EdgeKind.TESTS,
    },
}


@dataclass(frozen=True, slots=True)
class AffectedNodeHit:
    """One node transitively impacted by a change to a seed node."""

    node_id: str
    qualified_name: str
    kind: str
    file_path: str | None
    start_line: int | None
    depth: int
    via_edge_kind: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "node_id": self.node_id,
            "qualified_name": self.qualified_name,
            "kind": self.kind,
            "file_path": self.file_path,
            "start_line": self.start_line,
            "depth": self.depth,
            "via_edge_kind": self.via_edge_kind,
        }


def resolve_node_query(graph: RepoGraph, query: str) -> GraphNode | None:
    """Resolve a node by exact node_id, exact qualified_name, file path, or name."""
    direct = graph.get_node(query)
    if direct is not None:
        return direct
    q_low = query.strip().lower()
    for n in graph.nodes():
        if n.qualified_name.lower() == q_low or (n.file_path and n.file_path.lower() == q_low):
            return n
    by_name = graph.find_by_name(query)
    return by_name[0] if by_name else None


def get_callers(graph: RepoGraph, node_id: str) -> tuple[GraphNode, ...]:
    edges = graph.incoming(
        node_id, kinds={EdgeKind.CALLS, EdgeKind.INDIRECT_CALL, EdgeKind.INSTANTIATES}
    )
    out = [graph.get_node(e.source_id) for e in edges]
    return tuple(n for n in out if n is not None)


def get_callees(graph: RepoGraph, node_id: str) -> tuple[GraphNode, ...]:
    edges = graph.outgoing(
        node_id, kinds={EdgeKind.CALLS, EdgeKind.INDIRECT_CALL, EdgeKind.INSTANTIATES}
    )
    out = [graph.get_node(e.target_id) for e in edges]
    return tuple(n for n in out if n is not None)


def get_importers(graph: RepoGraph, node_id: str) -> tuple[GraphNode, ...]:
    edges = graph.incoming(
        node_id, kinds={EdgeKind.IMPORTS, EdgeKind.IMPORTS_FROM, EdgeKind.RE_EXPORTS}
    )
    out = [graph.get_node(e.source_id) for e in edges]
    return tuple(n for n in out if n is not None)


def get_tests_for_node(graph: RepoGraph, node_id: str) -> tuple[GraphNode, ...]:
    """Return test files/functions connected to *node_id* or its enclosing file."""
    found: dict[str, GraphNode] = {}
    node = graph.get_node(node_id)
    check_ids = [node_id]
    if node and node.file_path:
        for fn in graph.nodes_in_file(node.file_path):
            if fn.kind == NodeKind.FILE:
                check_ids.append(fn.node_id)
    for cid in check_ids:
        for e in graph.incoming(cid, kinds={EdgeKind.TESTS, EdgeKind.CALLS, EdgeKind.IMPORTS}):
            src = graph.get_node(e.source_id)
            if src is not None and (
                src.kind == NodeKind.TEST
                or e.kind == EdgeKind.TESTS
                or bool(src.meta_dict().get("is_test"))
            ):
                found[src.node_id] = src
    return tuple(found.values())


def get_neighbors(
    graph: RepoGraph,
    node_id: str,
    *,
    policy: str | None = None,
    max_neighbors: int = 25,
) -> list[dict[str, Any]]:
    """Return bounded, hub-controlled outgoing and incoming neighbors for *node_id*."""
    allowed = TASK_TRAVERSAL_POLICIES.get(policy) if policy else None
    items: list[dict[str, Any]] = []
    for e in graph.outgoing(node_id, kinds=allowed):
        tgt = graph.get_node(e.target_id)
        if tgt is not None:
            items.append(
                {
                    "direction": "outgoing",
                    "edge_kind": e.kind.value,
                    "evidence_type": e.evidence_type.value,
                    "node_id": tgt.node_id,
                    "qualified_name": tgt.qualified_name,
                    "kind": tgt.kind.value,
                    "file_path": tgt.file_path,
                    "line_no": e.line_no,
                }
            )
    for e in graph.incoming(node_id, kinds=allowed):
        src = graph.get_node(e.source_id)
        if src is not None:
            items.append(
                {
                    "direction": "incoming",
                    "edge_kind": e.kind.value,
                    "evidence_type": e.evidence_type.value,
                    "node_id": src.node_id,
                    "qualified_name": src.qualified_name,
                    "kind": src.kind.value,
                    "file_path": src.file_path,
                    "line_no": e.line_no,
                }
            )
    return items[:max_neighbors]


def shortest_path(
    graph: RepoGraph,
    source_id: str,
    target_id: str,
    *,
    max_depth: int = 8,
) -> list[dict[str, Any]] | None:
    """BFS shortest undirected/directed dependency path between two nodes."""
    if source_id == target_id:
        n = graph.get_node(source_id)
        return [{"node_id": source_id, "qualified_name": n.qualified_name if n else source_id}]
    if graph.get_node(source_id) is None or graph.get_node(target_id) is None:
        return None

    queue: deque[tuple[str, list[dict[str, Any]]]] = deque(
        [(source_id, [{"node_id": source_id, "via_edge": None}])]
    )
    visited: set[str] = {source_id}

    while queue:
        cur, path = queue.popleft()
        if len(path) - 1 >= max_depth:
            continue
        neighbors: list[tuple[str, str]] = []
        for e in graph.outgoing(cur):
            neighbors.append((e.target_id, f"->{e.kind.value}"))
        for e in graph.incoming(cur):
            neighbors.append((e.source_id, f"<-{e.kind.value}"))
        for nb, edge_lbl in neighbors:
            if nb in visited:
                continue
            nb_node = graph.get_node(nb)
            next_path = [
                *path,
                {
                    "node_id": nb,
                    "qualified_name": nb_node.qualified_name if nb_node else nb,
                    "file_path": nb_node.file_path if nb_node else None,
                    "via_edge": edge_lbl,
                },
            ]
            if nb == target_id:
                src_node = graph.get_node(source_id)
                next_path[0]["qualified_name"] = src_node.qualified_name if src_node else source_id
                next_path[0]["file_path"] = src_node.file_path if src_node else None
                return next_path
            visited.add(nb)
            queue.append((nb, next_path))
    return None


def affected_nodes(
    graph: RepoGraph,
    seed_id: str,
    *,
    max_depth: int = 3,
    max_results: int = 50,
) -> tuple[AffectedNodeHit, ...]:
    """Transitive reverse impact analysis (callers, importers, subclasses, overrides, tests)."""
    impact_edges = {
        EdgeKind.CALLS,
        EdgeKind.INDIRECT_CALL,
        EdgeKind.INSTANTIATES,
        EdgeKind.IMPORTS,
        EdgeKind.IMPORTS_FROM,
        EdgeKind.RE_EXPORTS,
        EdgeKind.INHERITS,
        EdgeKind.IMPLEMENTS,
        EdgeKind.OVERRIDES,
        EdgeKind.TESTS,
    }
    visited: set[str] = {seed_id}
    queue: deque[tuple[str, int]] = deque([(seed_id, 0)])
    hits: list[AffectedNodeHit] = []

    while queue and len(hits) < max_results:
        cur, depth = queue.popleft()
        if depth >= max_depth:
            continue
        for e in graph.incoming(cur, kinds=impact_edges):
            src_id = e.source_id
            if src_id in visited:
                continue
            src = graph.get_node(src_id)
            if src is None:
                continue
            visited.add(src_id)
            hits.append(
                AffectedNodeHit(
                    node_id=src.node_id,
                    qualified_name=src.qualified_name,
                    kind=src.kind.value,
                    file_path=src.file_path,
                    start_line=src.start_line,
                    depth=depth + 1,
                    via_edge_kind=e.kind.value,
                )
            )
            queue.append((src_id, depth + 1))

    return tuple(hits)
