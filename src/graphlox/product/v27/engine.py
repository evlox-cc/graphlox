"""GraphLox v2.7 Hybrid Repository Intelligence Engine (`v2.7.0-hybrid`).

Preserves GraphLox v2.6 (`RepoIntelligenceEngine`) completely untouched while providing
a separately versioned, fast, evidence-aware hybrid engine combining:
- Polyglot `IncrementalSyncEngine` + normalized SQLite `RepoGraphStore` (`sqlite-v1`)
- Packed SQLite BM25F + filtered literal store (`HybridLexicalStore`, O(postings) query)
- Evidence-weighted, hub-damped 1-hop graph expansion (`HybridGraphRanker`)
- File-coherent, contiguous, patch-ready context packing (`FileCoherentContextPacker`)
- Full Model-Agnostic Context Contract v2.6.0 compatibility + rich v2.7 diagnostics.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from graphlox.optimization.tokenizer import TiktokenTokenizer
from graphlox.product.graph_model import EdgeKind, RepoGraph
from graphlox.product.repo_intel import CONTEXT_CONTRACT_VERSION
from graphlox.product.storage import RepoGraphStore
from graphlox.product.sync import IncrementalSyncEngine, SyncResult
from graphlox.product.task_understanding import TaskIntent, TaskSpec, TaskUnderstandingEngine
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
from graphlox.product.v27.context_packer import FileCoherentContextPacker
from graphlox.product.v27.hybrid_ranking import HybridGraphRanker
from graphlox.product.v27.lexical_index import HybridLexicalStore

HYBRID_ENGINE_VERSION = "2.7.0-hybrid"


@dataclass(frozen=True, slots=True)
class HybridConfig:
    """Explicit ablation and behaviour toggles for GraphLox v2.7."""

    enable_graph_expansion: bool = True
    enable_literals: bool = True
    enable_evidence_weighting: bool = True
    enable_diversity_packing: bool = True
    surrounding_lines: int = 10
    lexical_top_k: int = 80
    max_seeds_to_expand: int = 8


class HybridRepoIntelligenceEngine:
    """Thread-safe, model-agnostic v2.7 Hybrid Repository Intelligence Engine."""

    def __init__(
        self,
        repo_root: Path | str,
        *,
        state_dir: Path | str | None = None,
        config: HybridConfig | None = None,
    ) -> None:
        self._root = Path(repo_root).resolve()
        self._config = config or HybridConfig()
        store = RepoGraphStore(self._root, backend="sqlite")
        if state_dir is not None:
            sd = Path(state_dir).resolve()
            store._state_dir = sd
            store._sqlite_path = sd / "repo_graph.sqlite"
            store._json_path = sd / "repo_graph.json"
            store._lock_path = sd / "sync.lock"
        self._sync_engine = IncrementalSyncEngine(self._root, store=store)
        self._lexical_store = HybridLexicalStore(store.state_dir)
        self._task_engine = TaskUnderstandingEngine()
        self._ranker = HybridGraphRanker()
        self._tokenizer = TiktokenTokenizer()
        self._packer = FileCoherentContextPacker(self._root, tokenizer=self._tokenizer)
        self._lock = threading.RLock()
        self._graph: RepoGraph | None = None

    @property
    def repo_root(self) -> Path:
        return self._root

    @property
    def config(self) -> HybridConfig:
        return self._config

    @property
    def store(self) -> RepoGraphStore:
        return self._sync_engine.store

    @property
    def lexical_store(self) -> HybridLexicalStore:
        return self._lexical_store

    def init(self) -> dict[str, Any]:
        with self._lock:
            sdir = self._sync_engine.store.init()
            return {
                "status": "initialized",
                "version": HYBRID_ENGINE_VERSION,
                "repo_root": str(self._root),
                "state_dir": str(sdir),
            }

    def index(self, *, force_full: bool = False) -> SyncResult:
        with self._lock:
            res = self._sync_engine.sync(force_full=force_full, persist=True)
            self._graph = res.graph
            corpus_fp = f"{len(res.graph.file_hashes)}:{res.graph.built_at_utc}"
            lex_meta = self._lexical_store.get_meta()
            if force_full or not self._lexical_store.exists() or lex_meta.get("corpus_fingerprint") != corpus_fp:
                self._lexical_store.build_from_graph(res.graph, self._root)
            return res

    def sync(self) -> SyncResult:
        return self.index(force_full=False)

    def _ensure_indexed(self) -> None:
        if not self._sync_engine.store.exists() or not self._lexical_store.exists():
            self.index(force_full=not self._sync_engine.store.exists())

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
            if not self._sync_engine.store.exists() and self._graph is None:
                return {
                    "version": HYBRID_ENGINE_VERSION,
                    "repo_root": str(self._root),
                    "indexed": False,
                    "graph_path": str(self._sync_engine.store.graph_path),
                    "lexical_indexed": self._lexical_store.exists(),
                }
            if self._graph is None and self._sync_engine.store.is_sqlite_ready():
                try:
                    lazy_stats = self._sync_engine.store.get_stats_lazy()
                    lex_meta = self._lexical_store.get_meta()
                    return {
                        "version": HYBRID_ENGINE_VERSION,
                        "indexed": True,
                        "corrupted": False,
                        "graph_path": str(self._sync_engine.store.graph_path),
                        "lexical_indexed": self._lexical_store.exists(),
                        "lexical_units": int(lex_meta.get("n_units", "0")) if lex_meta else 0,
                        **lazy_stats,
                    }
                except Exception as exc:  # noqa: BLE001
                    return {
                        "version": HYBRID_ENGINE_VERSION,
                        "repo_root": str(self._root),
                        "indexed": True,
                        "corrupted": True,
                        "integrity_ok": False,
                        "error": str(exc),
                        "graph_path": str(self._sync_engine.store.graph_path),
                    }
            g = self._ensure_graph()
            errs = g.validate_integrity()
            return {
                "version": HYBRID_ENGINE_VERSION,
                "indexed": True,
                "corrupted": False,
                "graph_path": str(self._sync_engine.store.graph_path),
                "lexical_indexed": self._lexical_store.exists(),
                "integrity_ok": len(errs) == 0,
                "integrity_errors": errs[:10],
                **g.stats(),
            }

    def query(
        self,
        query_text: str,
        *,
        top_k: int = 15,
        config_override: HybridConfig | None = None,
    ) -> list[dict[str, Any]]:
        """Run O(postings) BM25F + evidence-aware graph ranking and return top results."""
        cfg = config_override or self._config
        with self._lock:
            self._ensure_indexed()
            spec = self._task_engine.understand(query_text)
            extra_terms = set(spec.entities) | set(spec.symbol_candidates)
            lex_hits = self._lexical_store.search_bm25f(
                query_text,
                top_k=cfg.lexical_top_k,
                enable_literals=cfg.enable_literals,
                extra_query_terms=extra_terms,
            )
            ranked, _ = self._ranker.rank(
                lexical_hits=lex_hits,
                task_spec=spec,
                store=self._sync_engine.store,
                graph=self._graph,
                enable_graph_expansion=cfg.enable_graph_expansion,
                enable_evidence_weighting=cfg.enable_evidence_weighting,
                max_seeds_to_expand=cfg.max_seeds_to_expand,
            )
            return [c.to_dict() for c in ranked[:top_k]]

    def context(
        self,
        task_description: str,
        *,
        token_budget: int = 4000,
        surrounding_lines: int | None = None,
        config_override: HybridConfig | None = None,
    ) -> dict[str, Any]:
        """Build file-coherent, disk-verified, token-budgeted context using GraphLox v2.7."""
        t0 = time.perf_counter()
        cfg = config_override or self._config
        surr = cfg.surrounding_lines if surrounding_lines is None else surrounding_lines

        with self._lock:
            self._ensure_indexed()
            t_u0 = time.perf_counter()
            spec: TaskSpec = self._task_engine.understand(task_description)
            t_und_ms = (time.perf_counter() - t_u0) * 1000.0

            policy_key = (
                "bug_fix"
                if spec.intent == TaskIntent.BUG_FIX
                else ("refactor" if spec.intent == TaskIntent.REFACTOR else "feature")
            )

            t_l0 = time.perf_counter()
            extra_terms = set(spec.entities) | set(spec.symbol_candidates)
            lex_hits = self._lexical_store.search_bm25f(
                task_description,
                top_k=cfg.lexical_top_k,
                enable_literals=cfg.enable_literals,
                extra_query_terms=extra_terms,
            )
            t_lex_ms = (time.perf_counter() - t_l0) * 1000.0

            t_r0 = time.perf_counter()
            ranked, ambig_edges = self._ranker.rank(
                lexical_hits=lex_hits,
                task_spec=spec,
                store=self._sync_engine.store,
                graph=self._graph,
                enable_graph_expansion=cfg.enable_graph_expansion,
                enable_evidence_weighting=cfg.enable_evidence_weighting,
                max_seeds_to_expand=cfg.max_seeds_to_expand,
            )
            t_rank_ms = (time.perf_counter() - t_r0) * 1000.0

            # Lazy file hashes without forcing full RepoGraph deserialization!
            if self._graph is not None:
                file_hashes = self._graph.file_hashes
                built_at = self._graph.built_at_utc
            else:
                file_hashes = self._sync_engine.store.get_file_hashes_lazy()
                built_at = self._sync_engine.store.get_meta_value_lazy("built_at_utc", "")

            t_p0 = time.perf_counter()
            packed = self._packer.pack(
                candidates=ranked,
                file_hashes=file_hashes,
                token_budget=token_budget,
                surrounding_lines=surr,
                enable_diversity_packing=cfg.enable_diversity_packing,
            )
            t_pack_ms = (time.perf_counter() - t_p0) * 1000.0

            # Collect auditable relationships connecting selected files/nodes
            selected_file_set = set(packed["selected_files"])
            relationships: list[dict[str, Any]] = []
            seen_rel: set[tuple[str, str, str]] = set()
            for c in ranked:
                if c.file_path not in selected_file_set:
                    continue
                for sig in c.graph_signals:
                    rkey = (sig.source_id, sig.target_id, sig.edge_kind)
                    if rkey not in seen_rel:
                        seen_rel.add(rkey)
                        relationships.append(sig.to_dict())

            stale_count = sum(1 for o in packed["omitted"] if o.get("reason") == "stale_or_unavailable")
            elapsed_ms = (time.perf_counter() - t0) * 1000.0

            return {
                "contract_version": CONTEXT_CONTRACT_VERSION,
                "version": HYBRID_ENGINE_VERSION,
                "task_spec": spec.to_dict(),
                "traversal_policy": policy_key,
                "token_budget": token_budget,
                "tokens_used": packed["tokens_used"],
                "remaining_budget": packed["remaining_budget"],
                "selected_files": packed["selected_files"],
                "selected_snippets": packed["selected_snippets"],
                "relationships": relationships[:100],
                "omitted": packed["omitted"],
                "uncertainties": {
                    "task_uncertainties": list(spec.unresolved_ambiguity) + list(spec.unknown_information),
                    "ambiguous_relationships": ambig_edges,
                    "stale_omitted_count": stale_count,
                },
                "freshness": {
                    "all_fresh": stale_count == 0,
                    "stale_omitted_count": stale_count,
                    "indexed_at_utc": built_at,
                },
                "diagnostics": {
                    "lexical_candidates_count": len(lex_hits),
                    "ranked_candidates_count": len(ranked),
                    "top_ranked_candidates": [c.to_dict() for c in ranked[:15]],
                    "stage_timings_ms": {
                        "understand_ms": round(t_und_ms, 2),
                        "lexical_bm25f_ms": round(t_lex_ms, 2),
                        "graph_rank_ms": round(t_rank_ms, 2),
                        "context_pack_ms": round(t_pack_ms, 2),
                        "total_ms": round(elapsed_ms, 2),
                    },
                },
                "rendered_context": packed["rendered_context"],
                "elapsed_ms": round(elapsed_ms, 2),
            }

    # Graph inspection & traversal compatibility (delegates lazily to SQLite when unloaded)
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
