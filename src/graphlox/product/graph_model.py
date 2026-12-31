"""Unified, versioned polyglot Repository Knowledge Graph data model (schema v2.0.0).

Database-independent, deterministic, line-independent node identities, multi-evidence
edge folding, 5-level evidence model, referential integrity validation, and safe JSON
serialization/deserialization.
"""

from __future__ import annotations

import hashlib
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

REPO_GRAPH_SCHEMA_VERSION = "2.0.0"


class NodeKind(StrEnum):
    """Canonical structural node types across all supported languages."""

    REPOSITORY = "repository"
    PACKAGE = "package"
    DIRECTORY = "directory"
    FILE = "file"
    MODULE = "module"
    CLASS = "class"
    INTERFACE = "interface"
    FUNCTION = "function"
    METHOD = "method"
    CONSTRUCTOR = "constructor"
    PROPERTY = "property"
    FIELD = "field"
    ENUM = "enum"
    TYPE_ALIAS = "type_alias"
    CONSTANT = "constant"
    VARIABLE = "variable"
    CONFIGURATION = "configuration"
    ROUTE = "route"
    TEST = "test"
    EXTERNAL_DEPENDENCY = "external_dependency"


class EdgeKind(StrEnum):
    """Canonical directed relationship types with defensible semantics."""

    CONTAINS = "contains"
    DEFINES = "defines"
    IMPORTS = "imports"
    IMPORTS_FROM = "imports_from"
    EXPORTS = "exports"
    RE_EXPORTS = "re_exports"
    CALLS = "calls"
    INDIRECT_CALL = "indirect_call"
    REFERENCES = "references"
    USES = "uses"
    INHERITS = "inherits"
    IMPLEMENTS = "implements"
    OVERRIDES = "overrides"
    INSTANTIATES = "instantiates"
    TESTS = "tests"
    CONFIGURES = "configures"
    DEPENDS_ON = "depends_on"
    DECLARES_ROUTE = "declares_route"
    REGISTERED_BY = "registered_by"


class EvidenceType(StrEnum):
    """Explicit 5-level evidence provenance separating certainty from retrieval relevance."""

    EXTRACTED = "EXTRACTED"
    RESOLVED = "RESOLVED"
    INFERRED = "INFERRED"
    AMBIGUOUS = "AMBIGUOUS"
    UNRESOLVED = "UNRESOLVED"


_EVIDENCE_RANK: dict[EvidenceType, int] = {
    EvidenceType.UNRESOLVED: 0,
    EvidenceType.AMBIGUOUS: 1,
    EvidenceType.INFERRED: 2,
    EvidenceType.EXTRACTED: 3,
    EvidenceType.RESOLVED: 4,
}


def normalize_identifier_nfkc(text: str) -> str:
    """Fixpoint NFKC + casefold normalization for stable, idempotent identity keys."""
    cur = text.strip()
    for _ in range(3):
        nxt = unicodedata.normalize("NFKC", cur.casefold())
        if nxt == cur:
            break
        cur = nxt
    return cur


def make_node_id(
    file_path: str,
    kind: NodeKind,
    qualified_name: str,
    *,
    salt: str = "",
) -> str:
    """Deterministic, line-number-independent SHA-256 node ID with collision salt."""
    norm_path = file_path.replace("\\", "/").lstrip("./")
    raw = f"{norm_path}|{kind.value}|{normalize_identifier_nfkc(qualified_name)}|{salt}"
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
    return f"{kind.value}_{digest}"


@dataclass(frozen=True, slots=True)
class EdgeEvidence:
    """One auditable source-level evidence record supporting a graph edge."""

    evidence_type: EvidenceType
    source_file: str | None = None
    line_no: int | None = None
    detail: str = ""
    confidence: float = 1.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "evidence_type": self.evidence_type.value,
            "source_file": self.source_file,
            "line_no": self.line_no,
            "detail": self.detail,
            "confidence": round(self.confidence, 4),
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> EdgeEvidence:
        return cls(
            evidence_type=EvidenceType(str(d["evidence_type"])),
            source_file=d.get("source_file"),
            line_no=int(d["line_no"]) if d.get("line_no") is not None else None,
            detail=str(d.get("detail", "")),
            confidence=float(d.get("confidence", 1.0)),
        )


@dataclass(frozen=True, slots=True)
class GraphNode:
    """One structural entity in a :class:`RepoGraph`."""

    node_id: str
    kind: NodeKind
    name: str
    qualified_name: str
    language: str
    file_path: str | None = None
    start_line: int | None = None
    end_line: int | None = None
    start_col: int | None = None
    end_col: int | None = None
    file_sha256: str | None = None
    signature: str | None = None
    parent_id: str | None = None
    metadata: tuple[tuple[str, Any], ...] = ()

    def meta_dict(self) -> dict[str, Any]:
        return dict(self.metadata)

    def to_dict(self) -> dict[str, Any]:
        return {
            "node_id": self.node_id,
            "kind": self.kind.value,
            "name": self.name,
            "qualified_name": self.qualified_name,
            "language": self.language,
            "file_path": self.file_path,
            "start_line": self.start_line,
            "end_line": self.end_line,
            "start_col": self.start_col,
            "end_col": self.end_col,
            "file_sha256": self.file_sha256,
            "signature": self.signature,
            "parent_id": self.parent_id,
            "metadata": dict(self.metadata),
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> GraphNode:
        meta = d.get("metadata") or {}
        return cls(
            node_id=str(d["node_id"]),
            kind=NodeKind(str(d["kind"])),
            name=str(d["name"]),
            qualified_name=str(d["qualified_name"]),
            language=str(d["language"]),
            file_path=d.get("file_path"),
            start_line=int(d["start_line"]) if d.get("start_line") is not None else None,
            end_line=int(d["end_line"]) if d.get("end_line") is not None else None,
            start_col=int(d["start_col"]) if d.get("start_col") is not None else None,
            end_col=int(d["end_col"]) if d.get("end_col") is not None else None,
            file_sha256=d.get("file_sha256"),
            signature=d.get("signature"),
            parent_id=d.get("parent_id"),
            metadata=tuple(sorted(meta.items())),
        )


@dataclass(frozen=True, slots=True)
class GraphEdge:
    """Directed relationship with deduplicated multi-evidence provenance."""

    source_id: str
    target_id: str
    kind: EdgeKind
    evidence_type: EvidenceType
    confidence: float = 1.0
    source_file: str | None = None
    line_no: int | None = None
    evidence_records: tuple[EdgeEvidence, ...] = ()
    metadata: tuple[tuple[str, Any], ...] = ()

    @property
    def edge_key(self) -> tuple[str, str, EdgeKind]:
        return (self.source_id, self.target_id, self.kind)

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_id": self.source_id,
            "target_id": self.target_id,
            "kind": self.kind.value,
            "evidence_type": self.evidence_type.value,
            "confidence": round(self.confidence, 4),
            "source_file": self.source_file,
            "line_no": self.line_no,
            "evidence_records": [e.to_dict() for e in self.evidence_records],
            "metadata": dict(self.metadata),
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> GraphEdge:
        meta = d.get("metadata") or {}
        return cls(
            source_id=str(d["source_id"]),
            target_id=str(d["target_id"]),
            kind=EdgeKind(str(d["kind"])),
            evidence_type=EvidenceType(str(d["evidence_type"])),
            confidence=float(d.get("confidence", 1.0)),
            source_file=d.get("source_file"),
            line_no=int(d["line_no"]) if d.get("line_no") is not None else None,
            evidence_records=tuple(EdgeEvidence.from_dict(x) for x in d.get("evidence_records", ())),
            metadata=tuple(sorted(meta.items())),
        )


@dataclass
class RepoGraph:
    """In-memory indexed, schema-versioned repository knowledge graph."""

    repo_root: str
    schema_version: str = REPO_GRAPH_SCHEMA_VERSION
    built_at_utc: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    file_hashes: dict[str, str] = field(default_factory=dict)
    build_metadata: dict[str, Any] = field(default_factory=dict)
    _nodes: dict[str, GraphNode] = field(default_factory=dict)
    _edges: dict[tuple[str, str, EdgeKind], GraphEdge] = field(default_factory=dict)
    _out_adj: dict[str, list[tuple[str, str, EdgeKind]]] = field(default_factory=lambda: defaultdict(list))
    _in_adj: dict[str, list[tuple[str, str, EdgeKind]]] = field(default_factory=lambda: defaultdict(list))
    _by_file: dict[str, list[str]] = field(default_factory=lambda: defaultdict(list))
    _by_name: dict[str, list[str]] = field(default_factory=lambda: defaultdict(list))

    def add_node(self, node: GraphNode) -> GraphNode:
        """Insert or deterministically deduplicate *node*."""
        existing = self._nodes.get(node.node_id)
        if existing is not None:
            # Prefer richer span/signature if upgrading a stub node
            if existing.start_line is None and node.start_line is not None:
                self._nodes[node.node_id] = node
            return self._nodes[node.node_id]
        self._nodes[node.node_id] = node
        if node.file_path:
            self._by_file[node.file_path].append(node.node_id)
        self._by_name[node.name.lower()].append(node.node_id)
        return node

    def add_edge(self, edge: GraphEdge) -> GraphEdge:
        """Insert edge or fold new evidence records into an existing identical edge."""
        key = edge.edge_key
        existing = self._edges.get(key)
        if existing is None:
            records = edge.evidence_records or (
                EdgeEvidence(
                    evidence_type=edge.evidence_type,
                    source_file=edge.source_file,
                    line_no=edge.line_no,
                    confidence=edge.confidence,
                ),
            )
            stored = GraphEdge(
                source_id=edge.source_id,
                target_id=edge.target_id,
                kind=edge.kind,
                evidence_type=edge.evidence_type,
                confidence=edge.confidence,
                source_file=edge.source_file,
                line_no=edge.line_no,
                evidence_records=records,
                metadata=edge.metadata,
            )
            self._edges[key] = stored
            self._out_adj[edge.source_id].append(key)
            self._in_adj[edge.target_id].append(key)
            return stored

        # Fold multiple evidence records and retain strongest evidence_type/confidence
        merged_ev = list(existing.evidence_records)
        new_evs = edge.evidence_records or (
            EdgeEvidence(
                evidence_type=edge.evidence_type,
                source_file=edge.source_file,
                line_no=edge.line_no,
                confidence=edge.confidence,
            ),
        )
        for ev in new_evs:
            if ev not in merged_ev:
                merged_ev.append(ev)
        best_type = (
            edge.evidence_type
            if _EVIDENCE_RANK[edge.evidence_type] > _EVIDENCE_RANK[existing.evidence_type]
            else existing.evidence_type
        )
        merged = GraphEdge(
            source_id=existing.source_id,
            target_id=existing.target_id,
            kind=existing.kind,
            evidence_type=best_type,
            confidence=max(existing.confidence, edge.confidence),
            source_file=existing.source_file or edge.source_file,
            line_no=existing.line_no if existing.line_no is not None else edge.line_no,
            evidence_records=tuple(merged_ev),
            metadata=existing.metadata or edge.metadata,
        )
        self._edges[key] = merged
        return merged

    def get_node(self, node_id: str) -> GraphNode | None:
        return self._nodes.get(node_id)

    def nodes(self) -> tuple[GraphNode, ...]:
        return tuple(self._nodes.values())

    def edges(self) -> tuple[GraphEdge, ...]:
        return tuple(self._edges.values())

    def outgoing(self, node_id: str, *, kinds: set[EdgeKind] | None = None) -> tuple[GraphEdge, ...]:
        out = [self._edges[k] for k in self._out_adj.get(node_id, ()) if k in self._edges]
        if kinds is not None:
            out = [e for e in out if e.kind in kinds]
        return tuple(out)

    def incoming(self, node_id: str, *, kinds: set[EdgeKind] | None = None) -> tuple[GraphEdge, ...]:
        inc = [self._edges[k] for k in self._in_adj.get(node_id, ()) if k in self._edges]
        if kinds is not None:
            inc = [e for e in inc if e.kind in kinds]
        return tuple(inc)

    def nodes_in_file(self, file_path: str) -> tuple[GraphNode, ...]:
        return tuple(self._nodes[nid] for nid in self._by_file.get(file_path, ()) if nid in self._nodes)

    def find_by_name(self, name: str) -> tuple[GraphNode, ...]:
        return tuple(self._nodes[nid] for nid in self._by_name.get(name.lower(), ()) if nid in self._nodes)

    def validate_integrity(self) -> list[str]:
        """Verify referential integrity, valid line ranges, and valid edge endpoints."""
        errors: list[str] = []
        for nid, node in self._nodes.items():
            if not nid or node.node_id != nid:
                errors.append(f"Mismatched node_id key {nid!r}")
            if node.start_line is not None and node.end_line is not None:
                if node.start_line < 1 or node.end_line < node.start_line:
                    errors.append(
                        f"Invalid line range on {nid}: {node.start_line}-{node.end_line}"
                    )
        for key, edge in self._edges.items():
            if edge.source_id not in self._nodes:
                errors.append(f"Dangling edge source {edge.source_id!r} in {key}")
            if edge.target_id not in self._nodes:
                errors.append(f"Dangling edge target {edge.target_id!r} in {key}")
            if edge.kind == EdgeKind.CONTAINS and edge.source_id == edge.target_id:
                errors.append(f"Self-loop CONTAINS edge on {edge.source_id!r}")
        return errors

    def stats(self) -> dict[str, Any]:
        node_counts: dict[str, int] = defaultdict(int)
        lang_counts: dict[str, int] = defaultdict(int)
        for n in self._nodes.values():
            node_counts[n.kind.value] += 1
            if n.kind == NodeKind.FILE:
                lang_counts[n.language] += 1
        edge_counts: dict[str, int] = defaultdict(int)
        ev_counts: dict[str, int] = defaultdict(int)
        for e in self._edges.values():
            edge_counts[e.kind.value] += 1
            ev_counts[e.evidence_type.value] += 1
        return {
            "schema_version": self.schema_version,
            "repo_root": self.repo_root,
            "built_at_utc": self.built_at_utc,
            "file_count": len(self.file_hashes),
            "node_count": len(self._nodes),
            "edge_count": len(self._edges),
            "languages": dict(sorted(lang_counts.items())),
            "nodes_by_kind": dict(sorted(node_counts.items())),
            "edges_by_kind": dict(sorted(edge_counts.items())),
            "edges_by_evidence": dict(sorted(ev_counts.items())),
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "repo_root": self.repo_root,
            "built_at_utc": self.built_at_utc,
            "file_hashes": dict(sorted(self.file_hashes.items())),
            "build_metadata": self.build_metadata,
            "nodes": [n.to_dict() for n in sorted(self._nodes.values(), key=lambda x: x.node_id)],
            "edges": [
                e.to_dict()
                for e in sorted(
                    self._edges.values(), key=lambda x: (x.source_id, x.target_id, x.kind.value)
                )
            ],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RepoGraph:
        g = cls(
            repo_root=str(data["repo_root"]),
            schema_version=str(data.get("schema_version", REPO_GRAPH_SCHEMA_VERSION)),
            built_at_utc=str(data.get("built_at_utc", "")),
            file_hashes={str(k): str(v) for k, v in (data.get("file_hashes") or {}).items()},
            build_metadata=dict(data.get("build_metadata") or {}),
        )
        for nd in data.get("nodes", ()):
            g.add_node(GraphNode.from_dict(nd))
        for ed in data.get("edges", ()):
            g.add_edge(GraphEdge.from_dict(ed))
        return g
