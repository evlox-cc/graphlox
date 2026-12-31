"""Unified Polyglot Repository Intelligence & Source-Grounded Context Engine (v2.2.0).

Combines:
- Polyglot 14-language indexing & cross-file resolution (`IncrementalSyncEngine`).
- Task Understanding (`TaskUnderstandingEngine`) + multi-channel polyglot node discovery.
- Task-policy graph expansion (`TASK_TRAVERSAL_POLICIES`), `shortest_path`, `affected_nodes`.
- Exact disk-verified verbatim source extraction with 1-based line numbers & SHA-256 freshness.
- Exact `TiktokenTokenizer` token-budget enforcement.
- Thread-safe concurrent access for CLI and MCP servers.
"""

from __future__ import annotations

import hashlib
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from graphlox.optimization.tokenizer import TiktokenTokenizer
from graphlox.product.graph_model import EdgeKind, GraphNode, NodeKind, RepoGraph
from graphlox.product.security import redact_secrets
from graphlox.product.sync import IncrementalSyncEngine, SyncResult
from graphlox.product.task_understanding import TaskIntent, TaskSpec, TaskUnderstandingEngine, split_identifier
from graphlox.product.traversal import (
    TASK_TRAVERSAL_POLICIES,
    affected_nodes,
    get_callees,
    get_callers,
    get_importers,
    get_neighbors,
    get_tests_for_node,
    resolve_node_query,
    shortest_path,
)

REPO_INTEL_VERSION = "2.6.0-repo-intel"
CONTEXT_CONTRACT_VERSION = "2.6.0"


@dataclass(frozen=True, slots=True)
class VerifiedSourceSnippet:
    """Exact disk-verified source code snippet for any supported language."""

    node_id: str
    qualified_name: str
    kind: str
    language: str
    file_path: str
    start_line: int
    end_line: int
    context_start_line: int
    context_end_line: int
    source_text: str
    line_numbered_source: str
    file_sha256: str
    is_fresh: bool
    reason: str
    score: float

    def render(self) -> str:
        return (
            f"FILE: {self.file_path} ({self.language})\n"
            f"SYMBOL: {self.qualified_name}\n"
            f"TYPE: {self.kind}\n"
            f"LINES: {self.start_line}-{self.end_line} "
            f"(context: {self.context_start_line}-{self.context_end_line})\n"
            f"PROVENANCE: disk_verified | FRESH: {self.is_fresh} | SHA256: {self.file_sha256}\n"
            f"REASON: {self.reason}\n"
            f"SOURCE:\n{self.line_numbered_source}"
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "node_id": self.node_id,
            "qualified_name": self.qualified_name,
            "kind": self.kind,
            "language": self.language,
            "file_path": self.file_path,
            "start_line": self.start_line,
            "end_line": self.end_line,
            "context_start_line": self.context_start_line,
            "context_end_line": self.context_end_line,
            "file_sha256": self.file_sha256,
            "is_fresh": self.is_fresh,
            "reason": self.reason,
            "score": round(self.score, 4),
        }


class RepoIntelligenceEngine:
    """Thread-safe, model-agnostic repository intelligence & context delivery engine."""

    def __init__(self, repo_root: Path | str) -> None:
        self._root = Path(repo_root).resolve()
        self._sync_engine = IncrementalSyncEngine(self._root)
        self._task_engine = TaskUnderstandingEngine()
        self._tokenizer = TiktokenTokenizer()
        self._lock = threading.RLock()
        self._graph: RepoGraph | None = None

    @property
    def repo_root(self) -> Path:
        return self._root

    def init(self) -> dict[str, Any]:
        with self._lock:
            sdir = self._sync_engine.store.init()
            return {"status": "initialized", "repo_root": str(self._root), "state_dir": str(sdir)}

    def index(self, *, force_full: bool = False) -> SyncResult:
        with self._lock:
            res = self._sync_engine.sync(force_full=force_full, persist=True)
            self._graph = res.graph
            return res

    def sync(self) -> SyncResult:
        return self.index(force_full=False)

    def _ensure_graph(self) -> RepoGraph:
        with self._lock:
            if self._graph is not None:
                return self._graph
            if self._sync_engine.store.exists():
                self._graph = self._sync_engine.store.load()
                return self._graph
            return self.index(force_full=True).graph

    def status(self) -> dict[str, Any]:
        with self._lock:
            persisted = self._sync_engine.store.exists()
            if not persisted and self._graph is None:
                return {
                    "version": REPO_INTEL_VERSION,
                    "repo_root": str(self._root),
                    "indexed": False,
                    "graph_path": str(self._sync_engine.store.graph_path),
                }
            if self._graph is None and self._sync_engine.store.is_sqlite_ready():
                try:
                    lazy_stats = self._sync_engine.store.get_stats_lazy()
                    return {
                        "version": REPO_INTEL_VERSION,
                        "indexed": True,
                        "corrupted": False,
                        "graph_path": str(self._sync_engine.store.graph_path),
                        **lazy_stats,
                    }
                except Exception as exc:  # noqa: BLE001
                    return {
                        "version": REPO_INTEL_VERSION,
                        "repo_root": str(self._root),
                        "indexed": True,
                        "corrupted": True,
                        "integrity_ok": False,
                        "error": str(exc),
                        "graph_path": str(self._sync_engine.store.graph_path),
                    }
            try:
                g = self._ensure_graph()
            except Exception as exc:  # noqa: BLE001
                return {
                    "version": REPO_INTEL_VERSION,
                    "repo_root": str(self._root),
                    "indexed": True,
                    "corrupted": True,
                    "integrity_ok": False,
                    "error": str(exc),
                    "graph_path": str(self._sync_engine.store.graph_path),
                }
            errs = g.validate_integrity()
            return {
                "version": REPO_INTEL_VERSION,
                "indexed": True,
                "corrupted": False,
                "graph_path": str(self._sync_engine.store.graph_path),
                "integrity_ok": len(errs) == 0,
                "integrity_errors": errs[:10],
                **g.stats(),
            }

    def query(self, query_text: str, *, top_k: int = 15) -> list[dict[str, Any]]:
        """Score and return top matching structural nodes for *query_text*."""
        with self._lock:
            g = self._ensure_graph()
            spec = self._task_engine.understand(query_text)
            q_terms = set(spec.search_terms) | set(split_identifier(query_text))
            scored: list[tuple[float, GraphNode, str]] = []

            for n in g.nodes():
                if n.kind in (NodeKind.REPOSITORY, NodeKind.DIRECTORY, NodeKind.EXTERNAL_DEPENDENCY):
                    continue
                ntoks = set(split_identifier(n.name)) | set(split_identifier(n.qualified_name))
                if n.file_path:
                    ntoks |= set(split_identifier(n.file_path))
                overlap = q_terms & ntoks
                if not overlap:
                    continue
                exact = 1.0 if n.name.lower() in q_terms or n.qualified_name.lower() == query_text.lower() else 0.0
                score = 0.55 * exact + 0.45 * min(1.0, len(overlap) / max(1.0, min(4.0, len(q_terms))))
                if n.kind in (NodeKind.FUNCTION, NodeKind.METHOD, NodeKind.CLASS, NodeKind.INTERFACE):
                    score += 0.08
                scored.append((score, n, f"Matched terms: {', '.join(sorted(overlap)[:5])}"))

            scored.sort(key=lambda x: (-x[0], x[1].file_path or "", x[1].qualified_name))
            return [
                {
                    "node_id": n.node_id,
                    "qualified_name": n.qualified_name,
                    "kind": n.kind.value,
                    "language": n.language,
                    "file_path": n.file_path,
                    "start_line": n.start_line,
                    "end_line": n.end_line,
                    "score": round(sc, 4),
                    "reason": reason,
                }
                for sc, n, reason in scored[:top_k]
            ]

    def _extract_verified_snippet(
        self,
        node: GraphNode,
        *,
        surrounding_lines: int,
        reason: str,
        score: float,
    ) -> VerifiedSourceSnippet | None:
        if not node.file_path:
            return None
        disk_path = (self._root / node.file_path).resolve()
        try:
            disk_path.relative_to(self._root)
        except ValueError:
            return None  # Reject path traversal outside repository root
        if not disk_path.is_file():
            return None
        raw = disk_path.read_bytes()
        live_sha = hashlib.sha256(raw).hexdigest()
        is_fresh = (node.file_sha256 is None) or (live_sha == node.file_sha256)
        if not is_fresh:
            return None  # Never silently return stale source!
        lines = raw.decode("utf-8", errors="replace").splitlines()
        if not lines:
            return None
        s_ln = max(1, min(node.start_line or 1, len(lines)))
        e_ln = max(s_ln, min(node.end_line or min(len(lines), s_ln + 40), len(lines)))
        ctx_s = max(1, s_ln - surrounding_lines)
        ctx_e = min(len(lines), e_ln + surrounding_lines)
        exact_slice = lines[ctx_s - 1 : ctx_e]
        safe_slice = [redact_secrets(txt) for txt in exact_slice]
        numbered = "\n".join(f"{ln:4d} | {txt}" for ln, txt in enumerate(safe_slice, start=ctx_s))
        return VerifiedSourceSnippet(
            node_id=node.node_id,
            qualified_name=node.qualified_name,
            kind=node.kind.value,
            language=node.language,
            file_path=node.file_path,
            start_line=s_ln,
            end_line=e_ln,
            context_start_line=ctx_s,
            context_end_line=ctx_e,
            source_text="\n".join(safe_slice),
            line_numbered_source=numbered,
            file_sha256=live_sha,
            is_fresh=True,
            reason=reason,
            score=score,
        )

    def context(
        self,
        task_description: str,
        *,
        token_budget: int = 4000,
        surrounding_lines: int = 3,
    ) -> dict[str, Any]:
        """Build exact disk-verified, token-budgeted polyglot context for *task_description*."""
        t0 = time.perf_counter()
        with self._lock:
            g = self._ensure_graph()
            spec: TaskSpec = self._task_engine.understand(task_description)
            policy_key = (
                "bug_fix"
                if spec.intent == TaskIntent.BUG_FIX
                else ("refactor" if spec.intent == TaskIntent.REFACTOR else "feature")
            )
            allowed_edges = TASK_TRAVERSAL_POLICIES[policy_key]

            hits = self.query(task_description, top_k=20)
            ordered_cands: list[tuple[float, GraphNode, str]] = []
            seen_ids: set[str] = set()

            for h in hits:
                node = g.get_node(h["node_id"])
                if node is None or node.node_id in seen_ids:
                    continue
                seen_ids.add(node.node_id)
                ordered_cands.append((float(h["score"]), node, str(h["reason"])))

            # Task-policy 1-hop expansion from top seeds
            for sc, seed_node, _ in list(ordered_cands[:6]):
                for e in g.outgoing(seed_node.node_id, kinds=allowed_edges):
                    tgt = g.get_node(e.target_id)
                    if tgt and tgt.node_id not in seen_ids and tgt.file_path and tgt.kind != NodeKind.EXTERNAL_DEPENDENCY:
                        seen_ids.add(tgt.node_id)
                        ordered_cands.append(
                            (sc * 0.72, tgt, f"Dependency ({e.kind.value}) from {seed_node.qualified_name}")
                        )
                for e in g.incoming(seed_node.node_id, kinds=allowed_edges):
                    src = g.get_node(e.source_id)
                    if src and src.node_id not in seen_ids and src.file_path:
                        seen_ids.add(src.node_id)
                        ordered_cands.append(
                            (sc * 0.65, src, f"Caller/dependent ({e.kind.value}) of {seed_node.qualified_name}")
                        )

            ordered_cands.sort(key=lambda x: (-x[0], x[1].file_path or "", x[1].qualified_name))

            selected: list[VerifiedSourceSnippet] = []
            omitted: list[dict[str, Any]] = []
            rendered_parts: list[str] = []
            used_tokens = 0
            covered_files: dict[str, list[tuple[int, int]]] = {}

            for sc, node, reason in ordered_cands:
                if node.start_line is not None and node.end_line is not None and node.file_path:
                    if any(
                        s <= node.start_line and node.end_line <= e
                        for s, e in covered_files.get(node.file_path, ())
                    ):
                        omitted.append({"node_id": node.node_id, "qualified_name": node.qualified_name, "reason": "duplicate_span_covered"})
                        continue
                snip = self._extract_verified_snippet(
                    node, surrounding_lines=surrounding_lines, reason=reason, score=sc
                )
                if snip is None:
                    omitted.append({"node_id": node.node_id, "qualified_name": node.qualified_name, "reason": "stale_or_unavailable"})
                    continue
                block_txt = snip.render()
                btoks = self._tokenizer.count_tokens(block_txt) + 3
                if used_tokens + btoks <= token_budget:
                    selected.append(snip)
                    rendered_parts.append(block_txt)
                    used_tokens += btoks
                    covered_files.setdefault(snip.file_path, []).append(
                        (snip.context_start_line, snip.context_end_line)
                    )
                else:
                    omitted.append({"node_id": node.node_id, "qualified_name": node.qualified_name, "reason": "budget_exceeded"})

            rendered = "\n---\n".join(rendered_parts)
            exact_tokens = self._tokenizer.count_tokens(rendered) if rendered else 0
            selected_ids = {s.node_id for s in selected}
            rel_edges: list[dict[str, Any]] = []
            seen_rel_keys: set[tuple[str, str, str]] = set()
            ambiguous_edges: list[dict[str, Any]] = []
            for sid in selected_ids:
                for e in g.outgoing(sid):
                    if e.target_id in selected_ids or e.kind in allowed_edges:
                        rkey = (e.source_id, e.target_id, e.kind.value)
                        if rkey in seen_rel_keys:
                            continue
                        seen_rel_keys.add(rkey)
                        rec = {
                            "source_id": e.source_id,
                            "target_id": e.target_id,
                            "kind": e.kind.value,
                            "evidence_type": e.evidence_type.value,
                            "confidence": round(e.confidence, 4),
                            "source_file": e.source_file,
                            "line_no": e.line_no,
                        }
                        if e.target_id in selected_ids:
                            rel_edges.append(rec)
                        if e.evidence_type.value in ("AMBIGUOUS", "UNRESOLVED"):
                            ambiguous_edges.append(rec)

            stale_count = sum(1 for o in omitted if o.get("reason") == "stale_or_unavailable")
            return {
                "contract_version": CONTEXT_CONTRACT_VERSION,
                "version": REPO_INTEL_VERSION,
                "task_spec": spec.to_dict(),
                "traversal_policy": policy_key,
                "token_budget": token_budget,
                "tokens_used": exact_tokens,
                "remaining_budget": max(0, token_budget - exact_tokens),
                "selected_files": sorted({s.file_path for s in selected}),
                "selected_snippets": [s.to_dict() for s in selected],
                "relationships": rel_edges[:100],
                "omitted": omitted,
                "uncertainties": {
                    "task_uncertainties": list(spec.unresolved_ambiguity) + list(spec.unknown_information),
                    "ambiguous_relationships": ambiguous_edges[:25],
                    "stale_omitted_count": stale_count,
                },
                "freshness": {
                    "all_fresh": stale_count == 0,
                    "stale_omitted_count": stale_count,
                    "indexed_at_utc": g.built_at_utc,
                },
                "rendered_context": rendered,
                "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            }

    # Direct graph inspection & traversal methods (used by CLI & MCP)
    def get_node(self, node_query: str) -> dict[str, Any] | None:
        with self._lock:
            if self._graph is None and self._sync_engine.store.is_sqlite_ready():
                n = self._sync_engine.store.resolve_node_lazy(node_query)
                return n.to_dict() if n is not None else None
            g = self._ensure_graph()
            n = resolve_node_query(g, node_query)
            return n.to_dict() if n is not None else None

    def get_neighbors(self, node_query: str, *, policy: str | None = None, max_neighbors: int = 25) -> dict[str, Any]:
        with self._lock:
            if self._graph is None and self._sync_engine.store.is_sqlite_ready():
                n = self._sync_engine.store.resolve_node_lazy(node_query)
                if n is None:
                    return {"found": False, "query": node_query, "neighbors": []}
                allowed = TASK_TRAVERSAL_POLICIES.get(policy) if policy else None
                return {
                    "found": True,
                    "node": n.to_dict(),
                    "neighbors": self._sync_engine.store.get_neighbors_lazy(
                        n.node_id, kinds=allowed, max_neighbors=max_neighbors
                    ),
                }
            g = self._ensure_graph()
            n = resolve_node_query(g, node_query)
            if n is None:
                return {"found": False, "query": node_query, "neighbors": []}
            return {
                "found": True,
                "node": n.to_dict(),
                "neighbors": get_neighbors(g, n.node_id, policy=policy, max_neighbors=max_neighbors),
            }

    def callers(self, node_query: str) -> dict[str, Any]:
        with self._lock:
            if self._graph is None and self._sync_engine.store.is_sqlite_ready():
                n = self._sync_engine.store.resolve_node_lazy(node_query)
                if n is None:
                    return {"found": False, "query": node_query, "callers": []}
                res = self._sync_engine.store.get_related_nodes_lazy(
                    n.node_id,
                    direction="incoming",
                    kinds={EdgeKind.CALLS, EdgeKind.INDIRECT_CALL, EdgeKind.INSTANTIATES},
                )
                return {"found": True, "node_id": n.node_id, "callers": [c.to_dict() for c in res]}
            g = self._ensure_graph()
            n = resolve_node_query(g, node_query)
            if n is None:
                return {"found": False, "query": node_query, "callers": []}
            return {"found": True, "node_id": n.node_id, "callers": [c.to_dict() for c in get_callers(g, n.node_id)]}

    def callees(self, node_query: str) -> dict[str, Any]:
        with self._lock:
            if self._graph is None and self._sync_engine.store.is_sqlite_ready():
                n = self._sync_engine.store.resolve_node_lazy(node_query)
                if n is None:
                    return {"found": False, "query": node_query, "callees": []}
                res = self._sync_engine.store.get_related_nodes_lazy(
                    n.node_id,
                    direction="outgoing",
                    kinds={EdgeKind.CALLS, EdgeKind.INDIRECT_CALL, EdgeKind.INSTANTIATES},
                )
                return {"found": True, "node_id": n.node_id, "callees": [c.to_dict() for c in res]}
            g = self._ensure_graph()
            n = resolve_node_query(g, node_query)
            if n is None:
                return {"found": False, "query": node_query, "callees": []}
            return {"found": True, "node_id": n.node_id, "callees": [c.to_dict() for c in get_callees(g, n.node_id)]}

    def importers(self, node_query: str) -> dict[str, Any]:
        with self._lock:
            if self._graph is None and self._sync_engine.store.is_sqlite_ready():
                n = self._sync_engine.store.resolve_node_lazy(node_query)
                if n is None:
                    return {"found": False, "query": node_query, "importers": []}
                res = self._sync_engine.store.get_related_nodes_lazy(
                    n.node_id,
                    direction="incoming",
                    kinds={EdgeKind.IMPORTS, EdgeKind.IMPORTS_FROM, EdgeKind.RE_EXPORTS},
                )
                return {"found": True, "node_id": n.node_id, "importers": [c.to_dict() for c in res]}
            g = self._ensure_graph()
            n = resolve_node_query(g, node_query)
            if n is None:
                return {"found": False, "query": node_query, "importers": []}
            return {"found": True, "node_id": n.node_id, "importers": [c.to_dict() for c in get_importers(g, n.node_id)]}

    def tests(self, node_query: str) -> dict[str, Any]:
        with self._lock:
            g = self._ensure_graph()
            n = resolve_node_query(g, node_query)
            if n is None:
                return {"found": False, "query": node_query, "tests": []}
            return {"found": True, "node_id": n.node_id, "tests": [c.to_dict() for c in get_tests_for_node(g, n.node_id)]}

    def path(self, source_query: str, target_query: str, *, max_depth: int = 8) -> dict[str, Any]:
        with self._lock:
            g = self._ensure_graph()
            s = resolve_node_query(g, source_query)
            t = resolve_node_query(g, target_query)
            if s is None or t is None:
                return {"found": False, "path": None}
            p = shortest_path(g, s.node_id, t.node_id, max_depth=max_depth)
            return {"found": p is not None, "path": p}

    def affected(self, node_query: str, *, max_depth: int = 3) -> dict[str, Any]:
        with self._lock:
            g = self._ensure_graph()
            n = resolve_node_query(g, node_query)
            if n is None:
                return {"found": False, "query": node_query, "affected": []}
            hits = affected_nodes(g, n.node_id, max_depth=max_depth)
            return {
                "found": True,
                "seed_node": n.to_dict(),
                "affected_count": len(hits),
                "affected": [h.to_dict() for h in hits],
            }
