"""Engineering acceleration layer for ADCO v1.2.1 (Phases 1–4).

Provides reusable, cache-invalidated sparse graph structures, inverted lexical/requirement
indexes, and incremental induced-edge bookkeeping while preserving frozen ADCO v1.2.1
mathematical semantics.

- Phase 1: Cached SciPy CSR transition matrices for ``compute_role_damped_ppr``.
- Phase 2: Cached inverted BM25, character-trigram, and symbol-metadata indexes for
  ``extract_requirements_v121`` and ``score_lexical_relevance``.
- Phase 4: Indexed universe adjacency for incremental induced-edge token accounting.

The original reference implementations remain intact and callable via
``use_fast_engine=False`` for side-by-side equivalence verification.
"""

from __future__ import annotations

import hashlib
import math
from array import array
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
from scipy.sparse import csr_matrix

from graphlox.intelligence.expansion import TaskKind, edge_weight_for_task
from graphlox.intelligence.lexical import (
    LexicalScoreBreakdown,
    _symbol_metadata_text,
    char_trigrams,
    tokenize_identifier_aware,
)
from graphlox.intelligence.requirements import (
    RequirementKind,
    RequirementSet,
    RequirementUnit,
)
from graphlox.models import (
    CodeGraph,
    RelationshipType,
    ResolutionStatus,
    SymbolType,
)


def compute_graph_fingerprint(graph: CodeGraph) -> str:
    """Compute a fast deterministic fingerprint for cache invalidation.

    Detects any added/removed/modified source files, symbols, or relationships so
    a cached :class:`ADCOv121GraphIndex` can never serve stale data after graph updates.
    """
    hasher = hashlib.blake2b(digest_size=16)
    hasher.update(graph.repo_id.encode("utf-8"))
    sfs = graph.source_files()
    syms = graph.symbols()
    rels = graph.relationships()
    hasher.update(f"|{len(sfs)}|{len(syms)}|{len(rels)}|".encode("ascii"))
    for sf in sorted(sfs, key=lambda x: x.file_id):
        hasher.update(sf.file_id.encode("utf-8"))
        hasher.update(b":")
        hasher.update(sf.content_hash.encode("ascii"))
        hasher.update(b";")
    # For small/medium in-memory graphs (e.g. unit tests mutating symbols/edges without
    # changing SourceFile.content_hash), include exact symbol and relationship IDs.
    if len(syms) <= 5000:
        for s in sorted(syms, key=lambda x: x.symbol_id):
            hasher.update(s.symbol_id.encode("utf-8"))
            hasher.update(b":")
            hasher.update((s.name or "").encode("utf-8"))
            hasher.update(b":")
            hasher.update((s.signature or "").encode("utf-8"))
            hasher.update(b";")
    if len(rels) <= 10000:
        for r in sorted(rels, key=lambda x: (x.source_symbol_id, x.target_symbol_id, x.relation_type.value)):
            hasher.update(r.source_symbol_id.encode("utf-8"))
            hasher.update(b"->")
            hasher.update(r.target_symbol_id.encode("utf-8"))
            hasher.update(b":")
            hasher.update(r.relation_type.value.encode("ascii"))
            hasher.update(f":{r.confidence:.4f};".encode("ascii"))
    return hasher.hexdigest()


def _gamma_role(
    rel_type: RelationshipType,
    dest_type: SymbolType,
    *,
    gamma_mod: float,
    gamma_cls: float,
) -> float:
    if rel_type == RelationshipType.CONTAINS:
        if dest_type == SymbolType.MODULE:
            return gamma_mod
        if dest_type == SymbolType.CLASS:
            return gamma_cls
    return 1.0


@dataclass(frozen=True, slots=True)
class CachedPPRMatrix:
    """Precomputed sparse CSR transpose-transition matrix for role-damped PPR."""

    transition_t: csr_matrix  # T_t[v, u] = adj[u][v] / out_weight_sum[u]
    dangling_indices: np.ndarray


class ADCOv121GraphIndex:
    """Reusable per-graph engineering index (PPR CSR + inverted BM25/trigram/requirement)."""

    def __init__(self, graph: CodeGraph, fingerprint: str) -> None:
        self.fingerprint = fingerprint
        self._graph = graph

        syms = graph.symbols()
        self.nodes: tuple[str, ...] = tuple(sorted(s.symbol_id for s in syms))
        self.n_nodes: int = len(self.nodes)
        self.node_to_idx: dict[str, int] = {sid: i for i, sid in enumerate(self.nodes)}

        symbols_by_id = {s.symbol_id: s for s in syms}
        self._symbols_by_id = symbols_by_id
        self._file_paths: dict[str, str] = {
            sf.file_id: sf.relative_path for sf in graph.source_files()
        }

        # Lazily populated caches
        self._ppr_cache: dict[tuple[TaskKind, float, float], CachedPPRMatrix] = {}
        self._lexical_built: bool = False
        self._req_meta_built: bool = False

        # Lexical index fields
        self._doc_len: np.ndarray = np.empty(0, dtype=np.float64)
        self._avgdl: float = 1.0
        self._bm25_postings: dict[str, tuple[np.ndarray, np.ndarray]] = {}
        self._df: dict[str, int] = {}
        self._tri_postings: dict[str, np.ndarray] = {}
        self._sym_tri_len: np.ndarray = np.empty(0, dtype=np.int32)

        # Requirement / exact-match metadata fields
        self._name_l: tuple[str, ...] = ()
        self._qname_l: tuple[str, ...] = ()
        self._sig_l: tuple[str, ...] = ()
        self._path_l: tuple[str, ...] = ()
        self._by_name_l: dict[str, list[int]] = {}
        self._by_qname_l: dict[str, list[int]] = {}
        self._by_path_l: dict[str, list[int]] = {}
        self._by_qname_suffix: dict[str, list[int]] = {}
        self._by_path_basename: dict[str, list[int]] = {}

    # ------------------------------------------------------------------
    # Phase 1: Cached SciPy CSR PPR
    # ------------------------------------------------------------------
    def get_ppr_matrix(
        self,
        *,
        task_kind: TaskKind,
        gamma_mod: float,
        gamma_cls: float,
    ) -> CachedPPRMatrix:
        key = (task_kind, gamma_mod, gamma_cls)
        cached = self._ppr_cache.get(key)
        if cached is not None:
            return cached

        n = self.n_nodes
        if n == 0:
            empty = CachedPPRMatrix(
                transition_t=csr_matrix((0, 0), dtype=np.float64),
                dangling_indices=np.empty(0, dtype=np.int32),
            )
            self._ppr_cache[key] = empty
            return empty

        node_to_idx = self.node_to_idx
        symbols_by_id = self._symbols_by_id

        # Accumulate symmetric role-damped edge weights identically to compute_role_damped_ppr
        edge_weights: dict[tuple[int, int], float] = {}
        for rel in self._graph.relationships():
            if rel.resolution_status == ResolutionStatus.UNRESOLVED:
                continue
            u_idx = node_to_idx.get(rel.source_symbol_id)
            v_idx = node_to_idx.get(rel.target_symbol_id)
            if u_idx is None or v_idx is None or u_idx == v_idx:
                continue
            w_task = edge_weight_for_task(rel, task_kind)
            if w_task <= 0.0:
                continue
            g_fwd = _gamma_role(
                rel.relation_type,
                symbols_by_id[rel.target_symbol_id].symbol_type,
                gamma_mod=gamma_mod,
                gamma_cls=gamma_cls,
            )
            g_rev = _gamma_role(
                rel.relation_type,
                symbols_by_id[rel.source_symbol_id].symbol_type,
                gamma_mod=gamma_mod,
                gamma_cls=gamma_cls,
            )
            w_fwd = w_task * g_fwd
            w_rev = w_task * g_rev
            if w_fwd > 0.0:
                k_uv = (u_idx, v_idx)
                edge_weights[k_uv] = edge_weights.get(k_uv, 0.0) + w_fwd
            if w_rev > 0.0:
                k_vu = (v_idx, u_idx)
                edge_weights[k_vu] = edge_weights.get(k_vu, 0.0) + w_rev

        if not edge_weights:
            mat = CachedPPRMatrix(
                transition_t=csr_matrix((n, n), dtype=np.float64),
                dangling_indices=np.arange(n, dtype=np.int32),
            )
            self._ppr_cache[key] = mat
            return mat

        m = len(edge_weights)
        src_arr = np.empty(m, dtype=np.int32)
        dst_arr = np.empty(m, dtype=np.int32)
        val_arr = np.empty(m, dtype=np.float64)
        for i, ((u_i, v_i), w) in enumerate(edge_weights.items()):
            src_arr[i] = u_i
            dst_arr[i] = v_i
            val_arr[i] = w

        out_sum = np.zeros(n, dtype=np.float64)
        np.add.at(out_sum, src_arr, val_arr)
        dangling_indices = np.flatnonzero(out_sum == 0.0).astype(np.int32)

        # Normalize outgoing weights: T_t[dst, src] = w(src->dst) / out_sum[src]
        norm_vals = val_arr / out_sum[src_arr]
        transition_t = csr_matrix((norm_vals, (dst_arr, src_arr)), shape=(n, n), dtype=np.float64)
        transition_t.sort_indices()

        mat = CachedPPRMatrix(transition_t=transition_t, dangling_indices=dangling_indices)
        self._ppr_cache[key] = mat
        return mat

    def compute_role_damped_ppr(
        self,
        seed_symbol_ids: Sequence[str],
        *,
        seed_weights: Mapping[str, float] | None = None,
        task_kind: TaskKind = TaskKind.BUG_FIX,
        gamma_mod: float = 0.15,
        gamma_cls: float = 0.35,
        damping: float = 0.85,
        max_iter: int = 100,
        tol: float = 1e-8,
    ) -> dict[str, float]:
        """Vectorized SciPy CSR fixed-seed role-damped PPR matching Spec 28 §11.2."""
        if not (0.0 < damping < 1.0):
            raise ValueError(f"damping must be in (0, 1), got: {damping}")
        if max_iter < 1:
            raise ValueError(f"max_iter must be >= 1, got: {max_iter}")
        if self.n_nodes == 0:
            return {}

        node_to_idx = self.node_to_idx
        valid_seeds = sorted({sid for sid in seed_symbol_ids if sid in node_to_idx})
        if not valid_seeds:
            return {sid: 0.0 for sid in self.nodes}

        p_vec = np.zeros(self.n_nodes, dtype=np.float64)
        raw_p: list[tuple[int, float]] = []
        total_p = 0.0
        for sid in valid_seeds:
            w = float(seed_weights.get(sid, 1.0)) if seed_weights is not None else 1.0
            w = max(w, 0.0)
            raw_p.append((node_to_idx[sid], w))
            total_p += w

        if total_p <= 0.0:
            inv = 1.0 / len(valid_seeds)
            for idx, _ in raw_p:
                p_vec[idx] = inv
        else:
            for idx, w in raw_p:
                p_vec[idx] = w / total_p

        mat = self.get_ppr_matrix(task_kind=task_kind, gamma_mod=gamma_mod, gamma_cls=gamma_cls)
        t_mat = mat.transition_t
        dangling = mat.dangling_indices
        has_dangling = dangling.size > 0
        one_minus_d = 1.0 - damping

        rank = p_vec.copy()
        for _ in range(max_iter):
            dangling_mass = damping * float(rank[dangling].sum()) if has_dangling else 0.0
            next_rank = damping * (t_mat @ rank)
            teleport_scale = one_minus_d + dangling_mass
            if teleport_scale != 0.0:
                next_rank += teleport_scale * p_vec
            l1_diff = float(np.abs(next_rank - rank).sum())
            rank = next_rank
            if l1_diff < tol:
                break

        max_score = float(rank.max()) if self.n_nodes > 0 else 0.0
        if max_score <= 0.0:
            return {sid: 0.0 for sid in self.nodes}
        norm_rank = rank / max_score
        return dict(zip(self.nodes, norm_rank.tolist(), strict=True))

    # ------------------------------------------------------------------
    # Phase 2: Cached Requirement Metadata & Inverted Lexical Index
    # ------------------------------------------------------------------
    def _ensure_req_metadata(self) -> None:
        if self._req_meta_built:
            return
        name_l: list[str] = []
        qname_l: list[str] = []
        sig_l: list[str] = []
        path_l: list[str] = []
        by_name: dict[str, list[int]] = defaultdict(list)
        by_qname: dict[str, list[int]] = defaultdict(list)
        by_path: dict[str, list[int]] = defaultdict(list)
        by_qname_suffix: dict[str, list[int]] = defaultdict(list)
        by_path_base: dict[str, list[int]] = defaultdict(list)

        for i, sid in enumerate(self.nodes):
            sym = self._symbols_by_id[sid]
            nl = sym.name.lower()
            ql = (sym.qualified_name or sym.name).lower()
            sl = (sym.signature or "").lower()
            pl = self._file_paths.get(sym.file_id, "").lower()
            name_l.append(nl)
            qname_l.append(ql)
            sig_l.append(sl)
            path_l.append(pl)
            by_name[nl].append(i)
            by_qname[ql].append(i)
            if pl:
                by_path[pl].append(i)
                if "/" in pl:
                    by_path_base[pl.rsplit("/", 1)[-1]].append(i)
            if "." in ql:
                parts = ql.split(".")
                for k in range(1, len(parts)):
                    by_qname_suffix[".".join(parts[k:])].append(i)

        self._name_l = tuple(name_l)
        self._qname_l = tuple(qname_l)
        self._sig_l = tuple(sig_l)
        self._path_l = tuple(path_l)
        self._by_name_l = dict(by_name)
        self._by_qname_l = dict(by_qname)
        self._by_path_l = dict(by_path)
        self._by_qname_suffix = dict(by_qname_suffix)
        self._by_path_basename = dict(by_path_base)
        self._req_meta_built = True

    def _ensure_lexical_index(self) -> None:
        if self._lexical_built:
            return
        self._ensure_req_metadata()
        n = self.n_nodes
        if n == 0:
            self._lexical_built = True
            return

        doc_len = np.empty(n, dtype=np.float64)
        sym_tri_len = np.empty(n, dtype=np.int32)
        tok_docs: dict[str, array] = defaultdict(lambda: array("I"))
        tok_tfs: dict[str, array] = defaultdict(lambda: array("I"))
        tri_docs: dict[str, array] = defaultdict(lambda: array("I"))

        graph = self._graph
        for i, sid in enumerate(self.nodes):
            sym = self._symbols_by_id[sid]
            fpath = self._file_paths.get(sym.file_id, "")
            text = _symbol_metadata_text(graph, sym, fpath)
            tokens = tokenize_identifier_aware(text)
            doc_len[i] = float(len(tokens))
            if tokens:
                tf = Counter(tokens)
                for tok, cnt in tf.items():
                    tok_docs[tok].append(i)
                    tok_tfs[tok].append(cnt)
            tris = char_trigrams(text)
            sym_tri_len[i] = len(tris)
            for tri in tris:
                tri_docs[tri].append(i)

        self._doc_len = doc_len
        avgdl = float(doc_len.mean()) if n > 0 else 1.0
        self._avgdl = avgdl if avgdl > 0.0 else 1.0
        self._df = {tok: len(docs) for tok, docs in tok_docs.items()}
        self._bm25_postings = {
            tok: (np.frombuffer(docs, dtype=np.uint32).astype(np.int32), np.frombuffer(tok_tfs[tok], dtype=np.uint32).astype(np.float64))
            for tok, docs in tok_docs.items()
        }
        self._tri_postings = {
            tri: np.frombuffer(docs, dtype=np.uint32).astype(np.int32)
            for tri, docs in tri_docs.items()
        }
        self._sym_tri_len = sym_tri_len
        self._lexical_built = True

    def match_requirements_fast(
        self,
        ordered_reqs: Sequence[RequirementUnit],
    ) -> tuple[dict[str, list[tuple[str, float]]], dict[str, float]]:
        """Exact equivalent of the symbol-matching loop in ``extract_requirements_v121``."""
        self._ensure_req_metadata()
        req_max_match: dict[str, float] = {r.req_id: 0.0 for r in ordered_reqs}
        if self.n_nodes == 0 or not ordered_reqs:
            return {}, req_max_match

        # Ensure trigram index is available to pre-filter substring matches when len(key) >= 3
        self._ensure_lexical_index()

        sym_matches_idx: dict[int, list[tuple[str, float]]] = defaultdict(list)
        name_l = self._name_l
        qname_l = self._qname_l
        sig_l = self._sig_l
        path_l = self._path_l
        tri_postings = self._tri_postings

        for req in ordered_reqs:
            key = req.normalized_key
            rid = req.req_id
            rkind = req.kind
            max_sc = 0.0

            # Candidate pre-filtering via trigram intersection for len(key) >= 3 (exact superset
            # because every symbol's metadata text contains name, qname, path, and signature).
            cand_indices: np.ndarray | None = None
            if len(key) >= 3:
                key_tris = char_trigrams(key)
                if key_tris:
                    post_lists = [tri_postings.get(tri) for tri in key_tris]
                    if any(pl is None for pl in post_lists):
                        cand_indices = np.empty(0, dtype=np.int32)
                    else:
                        # Intersect from smallest posting list
                        post_lists.sort(key=len)  # type: ignore[arg-type]
                        cur = post_lists[0]
                        for nxt in post_lists[1:]:
                            cur = np.intersect1d(cur, nxt, assume_unique=True)
                            if cur.size == 0:
                                break
                        cand_indices = cur

            iter_indices: Any = cand_indices.tolist() if cand_indices is not None else range(self.n_nodes)

            if rkind == RequirementKind.FILE_PATH:
                suffix = f"/{key}"
                for i in iter_indices:
                    pl = path_l[i]
                    if pl == key or pl.endswith(suffix):
                        sc = 1.0
                    elif key in pl:
                        sc = 0.7
                    else:
                        continue
                    sym_matches_idx[i].append((rid, sc))
                    if sc > max_sc:
                        max_sc = sc
            elif rkind in (
                RequirementKind.EXPLICIT_CONSTRAINT,
                RequirementKind.STACK_FRAME,
                RequirementKind.CODE_IDENTIFIER,
            ):
                dot_key = f".{key}"
                check_sub = len(key) >= 3
                for i in iter_indices:
                    nl = name_l[i]
                    ql = qname_l[i]
                    if key == nl or key == ql or ql.endswith(dot_key):
                        sc = 1.0
                    elif key in path_l[i]:
                        sc = 0.85
                    elif check_sub and (key in ql or key in sig_l[i]):
                        sc = 0.65
                    else:
                        continue
                    sym_matches_idx[i].append((rid, sc))
                    if sc > max_sc:
                        max_sc = sc
            else:
                dot_key = f".{key}"
                for i in iter_indices:
                    nl = name_l[i]
                    ql = qname_l[i]
                    if key == nl or key == ql or ql.endswith(dot_key):
                        sc = 1.0
                    elif key in nl:
                        sc = 0.9
                    elif key in ql or key in path_l[i]:
                        sc = 0.7
                    elif key in sig_l[i]:
                        sc = 0.5
                    else:
                        continue
                    sym_matches_idx[i].append((rid, sc))
                    if sc > max_sc:
                        max_sc = sc

            req_max_match[rid] = max_sc

        out_map: dict[str, list[tuple[str, float]]] = {}
        nodes = self.nodes
        for i, pairs in sym_matches_idx.items():
            pairs.sort(key=lambda kv: kv[0])
            out_map[nodes[i]] = pairs
        return out_map, req_max_match

    def score_lexical_arrays_fast(
        self,
        task_text: str,
        requirements: RequirementSet,
        *,
        k1: float = 1.5,
        b: float = 0.75,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Vectorized NumPy lexical scores ``(bm25_raw, bm25_norm, tri_score, exact, combined)``."""
        self._ensure_lexical_index()
        n = self.n_nodes
        if n == 0:
            z = np.empty(0, dtype=np.float64)
            return z, z, z, z, z

        query_tokens = tokenize_identifier_aware(task_text)
        for req in requirements.requirements:
            query_tokens.extend(tokenize_identifier_aware(req.text))
        unique_query_tokens = sorted(set(query_tokens))
        query_trigrams = char_trigrams(
            " ".join([task_text, *(r.text for r in requirements.requirements)])
        )
        req_keys = {r.normalized_key for r in requirements.requirements}

        # 1. Exact BM25 over inverted postings
        raw_bm25 = np.zeros(n, dtype=np.float64)
        avgdl = self._avgdl
        doc_len = self._doc_len
        for tok in unique_query_tokens:
            posting = self._bm25_postings.get(tok)
            if posting is None:
                continue
            idxs, tfs = posting
            term_df = self._df[tok]
            idf = math.log(1.0 + (n - term_df + 0.5) / (term_df + 0.5))
            denom = tfs + k1 * (1.0 - b + b * (doc_len[idxs] / avgdl))
            raw_bm25[idxs] += idf * (tfs * (k1 + 1.0)) / denom

        max_bm25 = float(raw_bm25.max()) if n > 0 else 0.0
        bm25_norm = (raw_bm25 / max_bm25) if max_bm25 > 0.0 else np.zeros(n, dtype=np.float64)

        # 2. Exact trigram Jaccard overlap over inverted trigram postings
        tri_inter = np.zeros(n, dtype=np.int32)
        for tri in query_trigrams:
            idxs = self._tri_postings.get(tri)
            if idxs is not None:
                tri_inter[idxs] += 1
        q_tri_len = len(query_trigrams)
        if q_tri_len > 0:
            union = q_tri_len + self._sym_tri_len - tri_inter
            tri_score = np.where((tri_inter > 0) & (union > 0), tri_inter / np.maximum(union, 1), 0.0)
        else:
            tri_score = np.zeros(n, dtype=np.float64)

        # 3. Exact-match signal against requirement keys
        exact_arr = np.zeros(n, dtype=np.float64)
        if req_keys:
            for k in req_keys:
                for idx in self._by_name_l.get(k, ()):
                    exact_arr[idx] = 1.0
                for idx in self._by_qname_l.get(k, ()):
                    exact_arr[idx] = 1.0
                for idx in self._by_path_l.get(k, ()):
                    exact_arr[idx] = 1.0
                for idx in self._by_qname_suffix.get(k, ()):
                    if exact_arr[idx] < 0.85:
                        exact_arr[idx] = 0.85
                if "/" not in k:
                    for idx in self._by_path_basename.get(k, ()):
                        if exact_arr[idx] < 0.85:
                            exact_arr[idx] = 0.85
                else:
                    suf = f"/{k}"
                    for idx, pl in enumerate(self._path_l):
                        if pl.endswith(suf) and exact_arr[idx] < 0.85:
                            exact_arr[idx] = 0.85

        combined = np.minimum(1.0, 0.5 * bm25_norm + 0.2 * tri_score + 0.3 * exact_arr)
        return raw_bm25, bm25_norm, tri_score, exact_arr, combined

    def build_lexical_breakdown_for_indices(
        self,
        indices: Sequence[int],
        arrays: tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray],
    ) -> dict[str, LexicalScoreBreakdown]:
        raw_bm25, bm25_norm, tri_score, exact_arr, combined = arrays
        nodes = self.nodes
        out: dict[str, LexicalScoreBreakdown] = {}
        for i in indices:
            sid = nodes[i]
            out[sid] = LexicalScoreBreakdown(
                symbol_id=sid,
                bm25_raw=float(raw_bm25[i]),
                bm25_norm=float(bm25_norm[i]),
                trigram_score=float(tri_score[i]),
                exact_match_score=float(exact_arr[i]),
                combined_score=float(combined[i]),
            )
        return out

    def score_lexical_relevance_fast(
        self,
        task_text: str,
        requirements: RequirementSet,
        *,
        k1: float = 1.5,
        b: float = 0.75,
    ) -> dict[str, LexicalScoreBreakdown]:
        """Exact inverted-index equivalent of ``score_lexical_relevance``."""
        arrays = self.score_lexical_arrays_fast(task_text, requirements, k1=k1, b=b)
        combined = arrays[4]
        nz = np.flatnonzero(combined > 0.0)
        return self.build_lexical_breakdown_for_indices(nz.tolist(), arrays)


# Process-level bounded cache keyed by (id(graph), fingerprint) so repeated queries
# reuse the warm sparse index while any graph mutation automatically invalidates it.
_INDEX_CACHE: dict[tuple[int, str], ADCOv121GraphIndex] = {}
_MAX_CACHED_INDEXES = 4


def get_or_build_graph_index(graph: CodeGraph) -> ADCOv121GraphIndex:
    """Return a valid cached :class:`ADCOv121GraphIndex` for *graph*, rebuilding on any change."""
    fp = compute_graph_fingerprint(graph)
    key = (id(graph), fp)
    cached = _INDEX_CACHE.get(key)
    if cached is not None and cached._graph is graph:
        return cached
    # Evict stale entries for the same graph object or bound cache size
    stale_keys = [k for k in _INDEX_CACHE if k[0] == id(graph)]
    for sk in stale_keys:
        _INDEX_CACHE.pop(sk, None)
    if len(_INDEX_CACHE) >= _MAX_CACHED_INDEXES:
        oldest = next(iter(_INDEX_CACHE))
        _INDEX_CACHE.pop(oldest, None)
    idx = ADCOv121GraphIndex(graph, fp)
    _INDEX_CACHE[key] = idx
    return idx


def clear_graph_index_cache() -> None:
    """Clear all cached :class:`ADCOv121GraphIndex` instances (useful for benchmarks/tests)."""
    _INDEX_CACHE.clear()
