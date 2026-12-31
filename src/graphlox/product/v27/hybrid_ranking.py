"""Evidence-Aware, Hub-Damped Hybrid Graph + Lexical Ranker for GraphLox v2.7.

Combines:
- Field-aware BM25F lexical scores (`LexicalHit`).
- Filtered exact string-literal hits (CLI flags, config keys, env vars, error messages).
- Bounded 1-hop evidence-weighted, hub-damped graph expansion over `RepoGraph` SQLite
  indexes (or in-memory `RepoGraph`), preserving the 5-level `EvidenceType` hierarchy
  (`RESOLVED > EXTRACTED > INFERRED > AMBIGUOUS > UNRESOLVED`).
- Contextual test-file relevance (never blindly banning tests; boosting tests linked
  to top implementation targets or explicitly requested by the task).
- Full per-candidate diagnostic provenance (`lex_score`, `graph_score`, `literal_score`,
  `matched_terms`, `graph_evidence`, `evidence_state`).
"""

from __future__ import annotations

import math
import sqlite3
from collections import defaultdict
from dataclasses import dataclass
from typing import Any

from graphlox.product.graph_model import EdgeKind, EvidenceType, GraphNode, NodeKind, RepoGraph
from graphlox.product.storage import RepoGraphStore
from graphlox.product.task_understanding.models import TaskIntent, TaskSpec
from graphlox.product.v27.lexical_index import LexicalHit

EVIDENCE_WEIGHTS: dict[str, float] = {
    EvidenceType.RESOLVED.value: 1.00,
    EvidenceType.EXTRACTED.value: 0.90,
    EvidenceType.INFERRED.value: 0.55,
    EvidenceType.AMBIGUOUS.value: 0.25,
    EvidenceType.UNRESOLVED.value: 0.00,
}

EDGE_KIND_WEIGHTS: dict[str, float] = {
    EdgeKind.CALLS.value: 1.00,
    EdgeKind.INSTANTIATES.value: 1.00,
    EdgeKind.OVERRIDES.value: 1.00,
    EdgeKind.INHERITS.value: 0.95,
    EdgeKind.IMPLEMENTS.value: 0.95,
    EdgeKind.IMPORTS_FROM.value: 0.85,
    EdgeKind.RE_EXPORTS.value: 0.85,
    EdgeKind.INDIRECT_CALL.value: 0.75,
    EdgeKind.DECLARES_ROUTE.value: 0.70,
    EdgeKind.IMPORTS.value: 0.65,
    EdgeKind.TESTS.value: 0.75,
}

# Hybrid ranking combination weights (principled, transparent, ablatable)
W_LEXICAL = 0.72
W_GRAPH = 0.28
W_LITERAL_BONUS = 0.08
MAX_GRAPH_SCORE = 0.65


@dataclass(frozen=True, slots=True)
class GraphEdgeSignal:
    """One auditable graph relationship contributing to a candidate's score."""

    source_id: str
    target_id: str
    direction: str  # "outgoing" | "incoming"
    edge_kind: str
    evidence_type: str
    confidence: float
    source_file: str | None
    line_no: int | None
    seed_qname: str
    contribution: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_id": self.source_id,
            "target_id": self.target_id,
            "direction": self.direction,
            "edge_kind": self.edge_kind,
            "evidence_type": self.evidence_type,
            "confidence": round(self.confidence, 4),
            "source_file": self.source_file,
            "line_no": self.line_no,
            "seed_qname": self.seed_qname,
            "contribution": round(self.contribution, 4),
        }


@dataclass(frozen=True, slots=True)
class HybridCandidate:
    """One ranked structural/source candidate with full explainable score decomposition."""

    node_id: str
    file_path: str
    qualified_name: str
    node_kind: str
    language: str
    start_line: int | None
    end_line: int | None
    is_test: bool
    final_score: float
    lex_score: float
    graph_score: float
    literal_score: float
    contextual_test_factor: float
    retrieval_source: str  # "hybrid" | "lexical" | "graph_expansion"
    evidence_state: str  # strongest evidence state ("LEXICAL_EXACT", "RESOLVED", "INFERRED", "AMBIGUOUS", ...)
    matched_terms: tuple[str, ...]
    matched_literals: tuple[str, ...]
    graph_signals: tuple[GraphEdgeSignal, ...]
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "node_id": self.node_id,
            "file_path": self.file_path,
            "qualified_name": self.qualified_name,
            "node_kind": self.node_kind,
            "language": self.language,
            "start_line": self.start_line,
            "end_line": self.end_line,
            "is_test": self.is_test,
            "final_score": round(self.final_score, 4),
            "score_components": {
                "lex_score": round(self.lex_score, 4),
                "graph_score": round(self.graph_score, 4),
                "literal_score": round(self.literal_score, 4),
                "contextual_test_factor": round(self.contextual_test_factor, 4),
            },
            "retrieval_source": self.retrieval_source,
            "evidence_state": self.evidence_state,
            "matched_terms": list(self.matched_terms),
            "matched_literals": list(self.matched_literals),
            "graph_signals": [g.to_dict() for g in self.graph_signals[:5]],
            "reason": self.reason,
        }


def _query_graph_neighbors_sqlite(
    store: RepoGraphStore,
    seed_ids: list[str],
    allowed_kinds: set[str],
) -> tuple[list[tuple[Any, ...]], dict[str, int]]:
    """Fetch bounded 1-hop outgoing & incoming edges for *seed_ids* directly from SQLite."""
    if not seed_ids or not store.is_sqlite_ready():
        return [], {}
    conn = sqlite3.connect(f"file:{store.sqlite_path}?mode=ro", uri=True, timeout=10.0)
    try:
        ph_s = ",".join("?" for _ in seed_ids)
        ph_k = ",".join("?" for _ in allowed_kinds)
        k_list = sorted(allowed_kinds)
        rows: list[tuple[Any, ...]] = []

        # Outgoing edges from seeds
        for r in conn.execute(
            "SELECT e.source_id, e.target_id, 'outgoing', e.kind, e.evidence_type, e.confidence, "
            "e.source_file, e.line_no, n.node_id, n.file_path, n.qualified_name, n.kind, n.language, "
            "n.start_line, n.end_line, n.metadata_json "
            f"FROM edges e JOIN nodes n ON e.target_id = n.node_id "
            f"WHERE e.source_id IN ({ph_s}) AND e.kind IN ({ph_k}) "
            "AND n.file_path IS NOT NULL AND n.kind != 'external_dependency' LIMIT 400",
            [*seed_ids, *k_list],
        ):
            rows.append(r)

        # Incoming edges into seeds
        for r in conn.execute(
            "SELECT e.source_id, e.target_id, 'incoming', e.kind, e.evidence_type, e.confidence, "
            "e.source_file, e.line_no, n.node_id, n.file_path, n.qualified_name, n.kind, n.language, "
            "n.start_line, n.end_line, n.metadata_json "
            f"FROM edges e JOIN nodes n ON e.source_id = n.node_id "
            f"WHERE e.target_id IN ({ph_s}) AND e.kind IN ({ph_k}) "
            "AND n.file_path IS NOT NULL AND n.kind != 'external_dependency' LIMIT 400",
            [*seed_ids, *k_list],
        ):
            rows.append(r)

        # Compute in-degree for discovered neighbor nodes (hub damping)
        nb_ids = sorted({r[8] for r in rows})
        deg_map: dict[str, int] = {}
        for i in range(0, len(nb_ids), 900):
            batch = nb_ids[i : i + 900]
            ph_b = ",".join("?" for _ in batch)
            for nid, cnt in conn.execute(
                f"SELECT target_id, COUNT(*) FROM edges WHERE target_id IN ({ph_b}) GROUP BY target_id",
                batch,
            ):
                deg_map[nid] = int(cnt)
        return rows, deg_map
    finally:
        conn.close()


def _query_graph_neighbors_memory(
    graph: RepoGraph,
    seed_ids: list[str],
    allowed_kinds: set[str],
) -> tuple[list[tuple[Any, ...]], dict[str, int]]:
    allowed_enum = {EdgeKind(k) for k in allowed_kinds}
    rows: list[tuple[Any, ...]] = []
    deg_map: dict[str, int] = {}
    for sid in seed_ids:
        for e in graph.outgoing(sid, kinds=allowed_enum):
            nb = graph.get_node(e.target_id)
            if nb and nb.file_path and nb.kind != NodeKind.EXTERNAL_DEPENDENCY:
                rows.append((
                    e.source_id, e.target_id, "outgoing", e.kind.value, e.evidence_type.value,
                    e.confidence, e.source_file, e.line_no, nb.node_id, nb.file_path,
                    nb.qualified_name, nb.kind.value, nb.language, nb.start_line, nb.end_line,
                    '{"is_test": true}' if nb.meta_dict().get("is_test") else None,
                ))
                deg_map[nb.node_id] = len(graph.incoming(nb.node_id))
        for e in graph.incoming(sid, kinds=allowed_enum):
            nb = graph.get_node(e.source_id)
            if nb and nb.file_path and nb.kind != NodeKind.EXTERNAL_DEPENDENCY:
                rows.append((
                    e.source_id, e.target_id, "incoming", e.kind.value, e.evidence_type.value,
                    e.confidence, e.source_file, e.line_no, nb.node_id, nb.file_path,
                    nb.qualified_name, nb.kind.value, nb.language, nb.start_line, nb.end_line,
                    '{"is_test": true}' if nb.meta_dict().get("is_test") else None,
                ))
                deg_map[nb.node_id] = len(graph.incoming(nb.node_id))
    return rows[:800], deg_map


def _file_node_ids_sqlite(store: RepoGraphStore, file_paths: list[str]) -> dict[str, str]:
    if not file_paths or not store.is_sqlite_ready():
        return {}
    conn = sqlite3.connect(f"file:{store.sqlite_path}?mode=ro", uri=True, timeout=10.0)
    try:
        ph = ",".join("?" for _ in file_paths)
        return dict(
            conn.execute(
                f"SELECT file_path, node_id FROM nodes WHERE kind = 'file' AND file_path IN ({ph})",
                file_paths,
            ).fetchall()
        )
    finally:
        conn.close()


class HybridGraphRanker:
    """Combines BM25F lexical hits with evidence-weighted, hub-damped graph expansion."""

    def rank(
        self,
        *,
        lexical_hits: tuple[LexicalHit, ...],
        task_spec: TaskSpec,
        store: RepoGraphStore,
        graph: RepoGraph | None = None,
        enable_graph_expansion: bool = True,
        enable_evidence_weighting: bool = True,
        max_seeds_to_expand: int = 8,
    ) -> tuple[tuple[HybridCandidate, ...], list[dict[str, Any]]]:
        """Return ranked :class:`HybridCandidate` tuple + raw ambiguous edge diagnostics."""
        if not lexical_hits:
            return (), []

        # Track best lexical hit per (node_id, start_line, end_line) and per file
        lex_by_node: dict[str, LexicalHit] = {}
        all_units: list[LexicalHit] = list(lexical_hits)
        for h in lexical_hits:
            prev = lex_by_node.get(h.node_id)
            if prev is None or h.lex_norm > prev.lex_norm:
                lex_by_node[h.node_id] = h

        # Determine high-confidence lexical seeds for bounded graph expansion
        non_test_top_files: set[str] = set()
        seed_lex_score: dict[str, float] = {}
        seed_qname: dict[str, str] = {}
        seed_file_paths: list[str] = []

        for h in lexical_hits:
            if not h.is_test and len(non_test_top_files) < 5:
                non_test_top_files.add(h.file_path)
            if len(seed_lex_score) < max_seeds_to_expand and h.lex_norm >= 0.35:
                if h.node_id not in seed_lex_score:
                    seed_lex_score[h.node_id] = h.lex_norm
                    seed_qname[h.node_id] = h.qualified_name
                if h.file_path not in seed_file_paths and len(seed_file_paths) < 5:
                    seed_file_paths.append(h.file_path)

        # Also include FILE nodes of top 5 lexical seed files so file-level IMPORTS_FROM / TESTS edges participate
        if enable_graph_expansion and seed_file_paths:
            if graph is not None:
                for fp in seed_file_paths:
                    for fn in graph.nodes_in_file(fp):
                        if fn.kind == NodeKind.FILE and fn.node_id not in seed_lex_score:
                            best_fp = max(h.lex_norm for h in lexical_hits if h.file_path == fp)
                            seed_lex_score[fn.node_id] = best_fp * 0.85
                            seed_qname[fn.node_id] = fp
            else:
                fmap = _file_node_ids_sqlite(store, seed_file_paths)
                for fp, fnid in fmap.items():
                    if fnid not in seed_lex_score:
                        best_fp = max(h.lex_norm for h in lexical_hits if h.file_path == fp)
                        seed_lex_score[fnid] = best_fp * 0.85
                        seed_qname[fnid] = fp

        graph_scores_by_node: dict[str, float] = defaultdict(float)
        graph_scores_by_file: dict[str, float] = defaultdict(float)
        signals_by_node: dict[str, list[GraphEdgeSignal]] = defaultdict(list)
        signals_by_file: dict[str, list[GraphEdgeSignal]] = defaultdict(list)
        expanded_node_info: dict[str, tuple[Any, ...]] = {}
        linked_test_files: set[str] = set()
        ambiguous_diagnostics: list[dict[str, Any]] = []

        if enable_graph_expansion and seed_lex_score:
            allowed_kinds = set(EDGE_KIND_WEIGHTS.keys())
            seed_ids = list(seed_lex_score.keys())
            if graph is not None:
                edge_rows, deg_map = _query_graph_neighbors_memory(graph, seed_ids, allowed_kinds)
            else:
                edge_rows, deg_map = _query_graph_neighbors_sqlite(store, seed_ids, allowed_kinds)

            for r in edge_rows:
                src_id, tgt_id, direction, ekind, ev_type, conf, s_file, line_no = r[:8]
                nb_id, nb_fp, nb_qname, nb_kind, nb_lang, nb_s, nb_e, nb_meta = r[8:16]
                seed_id = src_id if direction == "outgoing" else tgt_id
                s_lex = seed_lex_score.get(seed_id, 0.0)
                if s_lex <= 0.0:
                    continue

                if ev_type in (EvidenceType.AMBIGUOUS.value, EvidenceType.UNRESOLVED.value):
                    ambiguous_diagnostics.append({
                        "source_id": src_id,
                        "target_id": tgt_id,
                        "edge_kind": ekind,
                        "evidence_type": ev_type,
                        "source_file": s_file,
                        "line_no": line_no,
                    })

                ev_w = EVIDENCE_WEIGHTS.get(ev_type, 0.5) if enable_evidence_weighting else 1.0
                if ev_w <= 0.0:
                    continue
                kind_w = EDGE_KIND_WEIGHTS.get(ekind, 0.6)
                if ekind == EdgeKind.TESTS.value and task_spec.intent not in (TaskIntent.ADD_TESTS, TaskIntent.BUG_FIX):
                    kind_w = 0.45
                deg = deg_map.get(nb_id, 1)
                hub_damp = 1.0 / math.log2(2.0 + max(1, deg))
                conf_w = float(conf) if enable_evidence_weighting else 1.0
                contrib = s_lex * ev_w * kind_w * conf_w * hub_damp

                sig = GraphEdgeSignal(
                    source_id=src_id,
                    target_id=tgt_id,
                    direction=direction,
                    edge_kind=ekind,
                    evidence_type=ev_type,
                    confidence=float(conf),
                    source_file=s_file,
                    line_no=line_no,
                    seed_qname=seed_qname.get(seed_id, seed_id),
                    contribution=contrib,
                )
                graph_scores_by_node[nb_id] = min(MAX_GRAPH_SCORE, graph_scores_by_node[nb_id] + contrib)
                graph_scores_by_file[nb_fp] = min(MAX_GRAPH_SCORE, graph_scores_by_file[nb_fp] + contrib * 0.65)
                signals_by_node[nb_id].append(sig)
                signals_by_file[nb_fp].append(sig)

                nb_is_test = bool(nb_meta and '"is_test": true' in str(nb_meta).lower()) or (
                    "/tests/" in f"/{nb_fp.lower()}" or nb_fp.lower().startswith("tests/")
                )
                if nb_is_test and seed_qname.get(seed_id, "").split(".")[0] != "tests":
                    linked_test_files.add(nb_fp)
                if nb_id not in expanded_node_info:
                    expanded_node_info[nb_id] = (nb_id, nb_fp, nb_qname, nb_kind, nb_lang, nb_s, nb_e, nb_is_test)

        # Contextual test relevance: only gently attenuate *unlinked* test files on non-test tasks
        explicit_test_task = (
            task_spec.intent == TaskIntent.ADD_TESTS
            or any("test" in f.lower() for f in task_spec.file_candidates)
        )

        def _test_factor(file_path: str, is_test: bool) -> float:
            if not is_test or explicit_test_task:
                return 1.0
            if file_path in linked_test_files:
                return 0.92
            return 0.72

        ranked: list[HybridCandidate] = []
        seen_span_keys: set[tuple[str, int | None, int | None, str]] = set()

        # 1. Score all lexical units (with direct node-level or file-level graph boost!)
        for h in all_units:
            skey = (h.file_path, h.start_line, h.end_line, h.node_id)
            if skey in seen_span_keys:
                continue
            seen_span_keys.add(skey)

            g_sc = max(graph_scores_by_node.get(h.node_id, 0.0), graph_scores_by_file.get(h.file_path, 0.0) * 0.7)
            g_sigs = tuple(
                sorted(
                    signals_by_node.get(h.node_id, []) or signals_by_file.get(h.file_path, []),
                    key=lambda x: -x.contribution,
                )[:5]
            )
            lit_sc = min(1.0, 0.7 + 0.15 * h.literal_match_count) if h.literal_match_count > 0 else 0.0
            tfac = _test_factor(h.file_path, h.is_test)
            raw_final = (W_LEXICAL * h.lex_norm) + (W_GRAPH * g_sc) + (W_LITERAL_BONUS * lit_sc)
            final_sc = raw_final * tfac

            source_lbl = "hybrid" if g_sc > 0.0 else "lexical"
            ev_state = g_sigs[0].evidence_type if g_sigs else ("LITERAL_EXACT" if h.literal_match_count > 0 else "LEXICAL_BM25F")
            parts = []
            if h.matched_terms:
                parts.append(f"BM25F[{', '.join(h.matched_terms[:5])}]")
            if h.matched_literals:
                parts.append(f"LIT[{', '.join(h.matched_literals[:3])}]")
            if g_sigs:
                top_g = g_sigs[0]
                parts.append(f"{top_g.evidence_type} {top_g.edge_kind} ({top_g.seed_qname})")
            ranked.append(
                HybridCandidate(
                    node_id=h.node_id,
                    file_path=h.file_path,
                    qualified_name=h.qualified_name,
                    node_kind=h.node_kind,
                    language=h.language,
                    start_line=h.start_line,
                    end_line=h.end_line,
                    is_test=h.is_test,
                    final_score=final_sc,
                    lex_score=h.lex_norm,
                    graph_score=g_sc,
                    literal_score=lit_sc,
                    contextual_test_factor=tfac,
                    retrieval_source=source_lbl,
                    evidence_state=ev_state,
                    matched_terms=h.matched_terms,
                    matched_literals=h.matched_literals,
                    graph_signals=g_sigs,
                    reason=" + ".join(parts) or "BM25F lexical match",
                )
            )

        # 2. Add pure graph-expanded neighbors not already in lexical hits (secondary dependency discovery!)
        for nb_id, g_sc in sorted(graph_scores_by_node.items(), key=lambda x: -x[1])[:40]:
            if nb_id in lex_by_node or g_sc < 0.05:
                continue
            info = expanded_node_info.get(nb_id)
            if info is None:
                continue
            _, nb_fp, nb_qname, nb_kind, nb_lang, nb_s, nb_e, nb_is_test = info
            skey = (nb_fp, nb_s, nb_e, nb_id)
            if skey in seen_span_keys:
                continue
            seen_span_keys.add(skey)
            g_sigs = tuple(sorted(signals_by_node.get(nb_id, []), key=lambda x: -x.contribution)[:5])
            tfac = _test_factor(nb_fp, nb_is_test)
            final_sc = (W_GRAPH * g_sc) * tfac
            top_g = g_sigs[0] if g_sigs else None
            reason = (
                f"{top_g.evidence_type} {top_g.edge_kind} from {top_g.seed_qname}"
                if top_g
                else "Graph neighbor"
            )
            ranked.append(
                HybridCandidate(
                    node_id=nb_id,
                    file_path=nb_fp,
                    qualified_name=nb_qname,
                    node_kind=nb_kind,
                    language=nb_lang,
                    start_line=nb_s,
                    end_line=nb_e,
                    is_test=nb_is_test,
                    final_score=final_sc,
                    lex_score=0.0,
                    graph_score=g_sc,
                    literal_score=0.0,
                    contextual_test_factor=tfac,
                    retrieval_source="graph_expansion",
                    evidence_state=top_g.evidence_type if top_g else "INFERRED",
                    matched_terms=(),
                    matched_literals=(),
                    graph_signals=g_sigs,
                    reason=reason,
                )
            )

        ranked.sort(
            key=lambda c: (-c.final_score, -c.lex_score, -c.graph_score, c.file_path, c.start_line or 0)
        )
        return tuple(ranked), ambiguous_diagnostics[:25]
