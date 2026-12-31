"""Hybrid Candidate Discovery for GraphLox Product Engine (v2.0.0-task-aware).

Combines BM25, exact symbol search, character trigram search, repository vocabulary/concept
matching, file/module path relevance, and bounded graph-connectivity signals — while
preserving per-channel provenance and avoiding ubiquitous common-word noise via IDF.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from graphlox.models import CodeGraph, Symbol, SymbolType
from graphlox.product.task_understanding.engine import split_identifier
from graphlox.product.task_understanding.models import TaskIntent, TaskSpec

if TYPE_CHECKING:
    from graphlox.product.literal_index import FilteredLiteralIndex

# Documented, transparent default discovery channel weights
DISCOVERY_WEIGHTS: dict[str, float] = {
    "exact_symbol": 0.26,
    "bm25": 0.22,
    "string_literal": 0.16,
    "concept_vocab": 0.15,
    "file_path": 0.11,
    "trigram": 0.06,
    "graph_signal": 0.04,
}
_NOISE_DIRS = frozenset({"examples", "example", "docs", "doc", "benchmarks"})


def is_test_path(relative_path: str) -> bool:
    """Return True if *relative_path* belongs to a test module or test directory."""
    low = relative_path.replace("\\", "/").lower()
    parts = low.split("/")
    fname = parts[-1] if parts else low
    return (
        "tests" in parts
        or "test" in parts
        or fname.startswith("test_")
        or fname.endswith("_test.py")
        or fname == "conftest.py"
    )


def _trigrams(text: str) -> set[str]:
    clean = f"  {text.lower().strip()}  "
    if len(clean) < 3:
        return set()
    return {clean[i : i + 3] for i in range(len(clean) - 2)}


@dataclass(frozen=True, slots=True)
class DiscoveryMatch:
    """One transparently scored candidate symbol from :class:`HybridCandidateDiscovery`."""

    symbol_id: str
    file_id: str
    relative_path: str
    symbol_name: str
    qualified_name: str
    symbol_type: str
    score: float
    channel_scores: tuple[tuple[str, float], ...]
    matched_methods: tuple[str, ...]
    evidence: tuple[str, ...]
    is_test_file: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "symbol_id": self.symbol_id,
            "file_id": self.file_id,
            "relative_path": self.relative_path,
            "symbol_name": self.symbol_name,
            "qualified_name": self.qualified_name,
            "symbol_type": self.symbol_type,
            "score": round(self.score, 6),
            "channel_scores": {k: round(v, 6) for k, v in self.channel_scores},
            "matched_methods": list(self.matched_methods),
            "evidence": list(self.evidence),
            "is_test_file": self.is_test_file,
        }


class HybridCandidateDiscovery:
    """Multi-channel candidate discovery over an indexed :class:`CodeGraph`."""

    def __init__(self, *, weights: dict[str, float] | None = None) -> None:
        self._weights = dict(weights or DISCOVERY_WEIGHTS)

    def discover(
        self,
        graph: CodeGraph,
        task_spec: TaskSpec,
        *,
        top_k: int = 40,
        max_per_file: int = 6,
        include_tests: bool | None = None,
        literal_index: FilteredLiteralIndex | None = None,
    ) -> tuple[DiscoveryMatch, ...]:
        """Discover and transparently rank candidate symbols for *task_spec*."""
        symbols = list(graph.symbols())
        if not symbols:
            return ()

        # Build lightweight per-symbol token documents and IDF table
        docs: dict[str, Counter[str]] = {}
        doc_len: dict[str, int] = {}
        df: Counter[str] = Counter()
        path_tokens_by_file: dict[str, set[str]] = {}
        file_path_map: dict[str, str] = {}

        for sf in graph.source_files():
            file_path_map[sf.file_id] = sf.relative_path
            path_tokens_by_file[sf.file_id] = set(split_identifier(sf.relative_path)) - {"py"}

        for sym in symbols:
            fpath = file_path_map.get(sym.file_id, "")
            qname = sym.qualified_name or sym.name
            toks = list(split_identifier(sym.name)) * 2 + list(split_identifier(qname))
            if sym.signature:
                toks.extend(split_identifier(sym.signature)[:20])
            toks.extend(path_tokens_by_file.get(sym.file_id, ()))
            cnt = Counter(toks)
            docs[sym.symbol_id] = cnt
            doc_len[sym.symbol_id] = sum(cnt.values()) or 1
            for t in cnt:
                df[t] += 1

        n_docs = len(symbols)
        avgdl = sum(doc_len.values()) / max(1, n_docs)

        # Query terms & IDF filtering (avoid ubiquitous words matching >45% of all symbols)
        query_terms = list(task_spec.search_terms)
        explicit_set = set(task_spec.entities) | set(task_spec.actions)
        exact_targets = {s.lower() for s in task_spec.symbol_candidates}
        exact_targets.update(e.lower() for e in task_spec.entities)
        explicit_file_set = {f.lower() for f in task_spec.file_candidates}

        concept_weights: dict[str, float] = {}
        for c in task_spec.technical_concepts:
            for st in split_identifier(c.name):
                w = c.confidence * (1.2 if c.origin in ("explicit", "repo_grounded") else 0.75)
                concept_weights[st] = max(concept_weights.get(st, 0.0), w)

        # Precompute query trigrams from top entities/symbol candidates
        query_trigrams: set[str] = set()
        for term in list(task_spec.symbol_candidates[:8]) + list(task_spec.entities[:8]):
            query_trigrams.update(_trigrams(term))

        # Precompute degree map for bounded graph signal
        deg_map: dict[str, int] = {}
        max_deg = 1
        for sym in symbols:
            d = len(graph.outgoing_relationships(sym.symbol_id)) + len(
                graph.incoming_relationships(sym.symbol_id)
            )
            deg_map[sym.symbol_id] = d
            if d > max_deg:
                max_deg = d

        # Precompute BM25 raw scores so we can normalize cleanly to [0, 1]
        k1 = 1.5
        b = 0.75
        raw_bm25: dict[str, float] = {}
        max_bm25 = 1e-9

        for sym in symbols:
            if sym.symbol_type in (SymbolType.IMPORT, SymbolType.MODULE):
                continue
            sid = sym.symbol_id
            cnt = docs[sid]
            dl = doc_len[sid]
            score = 0.0
            for qt in query_terms:
                tf = cnt.get(qt, 0)
                if tf == 0:
                    continue
                doc_freq = df.get(qt, 0)
                if doc_freq > 0.45 * n_docs and qt not in explicit_set:
                    continue
                idf = math.log(1.0 + (n_docs - doc_freq + 0.5) / (doc_freq + 0.5))
                boost = 1.5 if qt in explicit_set else 1.0
                score += boost * idf * ((tf * (k1 + 1.0)) / (tf + k1 * (1.0 - b + b * dl / avgdl)))
            raw_bm25[sid] = score
            if score > max_bm25:
                max_bm25 = score

        allow_tests = (
            include_tests
            if include_tests is not None
            else (task_spec.intent in (TaskIntent.ADD_TESTS, TaskIntent.BUG_FIX))
        )

        # Precompute filtered string-literal / CLI / config / env / error-message hits per symbol
        literal_scores: dict[str, float] = defaultdict(float)
        literal_ev: dict[str, list[str]] = defaultdict(list)
        if literal_index is not None:
            for term in task_spec.search_terms:
                hits = literal_index.lookup_exact(term)
                if hits:
                    # Prefer rarer exact literal matches (e.g. --enable-cache, bad-names-rgxs)
                    rarity = 1.0 if len(hits) <= 5 else (0.7 if len(hits) <= 15 else 0.4)
                    for h in hits:
                        literal_scores[h.symbol_id] = max(literal_scores[h.symbol_id], rarity)
                        msg = f"Matched {h.kind} literal {h.value!r} at line {h.line_no}"
                        if msg not in literal_ev[h.symbol_id]:
                            literal_ev[h.symbol_id].append(msg)
                # Error-message token lookup for longer explicit words
                if len(term) >= 5 and term in explicit_set:
                    err_hits = literal_index.lookup_error_token(term)
                    if 0 < len(err_hits) <= 8:
                        for h in err_hits:
                            literal_scores[h.symbol_id] = max(literal_scores[h.symbol_id], 0.55)
                            msg = f"Matched error-message token {term!r} at line {h.line_no}"
                            if msg not in literal_ev[h.symbol_id]:
                                literal_ev[h.symbol_id].append(msg)

        candidates: list[DiscoveryMatch] = []
        for sym in symbols:
            if sym.symbol_type in (SymbolType.IMPORT, SymbolType.MODULE):
                continue
            sid = sym.symbol_id
            fpath = file_path_map.get(sym.file_id, "")
            if not fpath:
                continue
            qname = sym.qualified_name or sym.name
            test_flag = is_test_path(fpath)

            matched_methods: list[str] = []
            evidence: list[str] = []

            # 1. Exact symbol match
            s_exact = 0.0
            if sym.name.lower() in exact_targets or qname.lower() in exact_targets:
                s_exact = 1.0
                matched_methods.append("exact_symbol")
                evidence.append(f"Exact symbol match on {qname!r}")
            elif any(et in qname.lower() for et in exact_targets if len(et) >= 5):
                s_exact = 0.65
                matched_methods.append("exact_symbol")
                evidence.append(f"Qualified symbol substring match on {qname!r}")

            # 2. BM25 lexical score
            s_bm25 = raw_bm25[sid] / max_bm25 if raw_bm25[sid] > 0 else 0.0
            if s_bm25 >= 0.08:
                matched_methods.append("bm25")
                evidence.append(f"BM25 lexical relevance ({s_bm25:.2f})")

            # 3. Concept / repository vocabulary score
            sym_toks = set(docs[sid].keys())
            matched_concepts = [t for t in concept_weights if t in sym_toks]
            if matched_concepts:
                s_concept = min(1.0, sum(concept_weights[t] for t in matched_concepts) / max(1.0, min(4.0, len(concept_weights))))
                matched_methods.append("concept_vocab")
                evidence.append(f"Matched task concepts: {', '.join(sorted(matched_concepts)[:4])}")
            else:
                s_concept = 0.0

            # 4. File / module path relevance
            p_toks = path_tokens_by_file.get(sym.file_id, set())
            path_hits = [t for t in query_terms if t in p_toks]
            if fpath.lower() in explicit_file_set:
                s_path = 1.0
                matched_methods.append("file_path")
                evidence.append(f"Explicit/grounded file candidate {fpath!r}")
            elif path_hits:
                s_path = min(1.0, len(set(path_hits)) / max(1.0, min(3.0, len(query_terms))))
                matched_methods.append("file_path")
                evidence.append(f"File path matched terms: {', '.join(sorted(set(path_hits))[:3])}")
            else:
                s_path = 0.0

            # 5. Trigram similarity
            s_tri = 0.0
            if query_trigrams:
                sym_tri = _trigrams(sym.name) | _trigrams(fpath.rsplit("/", 1)[-1].removesuffix(".py"))
                if sym_tri:
                    inter = len(query_trigrams & sym_tri)
                    if inter > 0:
                        s_tri = (2.0 * inter) / (len(query_trigrams) + len(sym_tri))
                        if s_tri >= 0.12:
                            matched_methods.append("trigram")
                            evidence.append(f"Trigram similarity ({s_tri:.2f})")

            # 6. Filtered string-literal / CLI / config / env / error-message match
            s_lit = literal_scores.get(sid, 0.0)
            if s_lit > 0.0:
                matched_methods.append("string_literal")
                evidence.extend(literal_ev[sid][:3])

            # Skip candidates with zero lexical/concept/path/trigram/literal match
            if (
                s_exact == 0.0
                and s_bm25 == 0.0
                and s_concept == 0.0
                and s_path == 0.0
                and s_tri < 0.12
                and s_lit == 0.0
            ):
                continue

            # 7. Bounded graph connectivity signal
            s_graph = math.log1p(deg_map[sid]) / math.log1p(max_deg) if max_deg > 0 else 0.0
            if s_graph >= 0.25:
                matched_methods.append("graph_signal")

            total = (
                self._weights["exact_symbol"] * s_exact
                + self._weights["bm25"] * s_bm25
                + self._weights.get("string_literal", 0.16) * s_lit
                + self._weights["concept_vocab"] * s_concept
                + self._weights["file_path"] * s_path
                + self._weights["trigram"] * s_tri
                + self._weights["graph_signal"] * s_graph
            )

            # Deprioritize examples/docs scripts so core implementation files rank first
            if any(p in _NOISE_DIRS for p in fpath.lower().split("/")[:-1]):
                total *= 0.35

            # Deprioritize test files when tests are not the primary intent
            if test_flag and not allow_tests:
                total *= 0.45
                evidence.append("Test file deprioritized for non-test task intent")

            candidates.append(
                DiscoveryMatch(
                    symbol_id=sid,
                    file_id=sym.file_id,
                    relative_path=fpath,
                    symbol_name=sym.name,
                    qualified_name=qname,
                    symbol_type=sym.symbol_type.value,
                    score=total,
                    channel_scores=(
                        ("exact_symbol", s_exact),
                        ("bm25", s_bm25),
                        ("string_literal", s_lit),
                        ("concept_vocab", s_concept),
                        ("file_path", s_path),
                        ("trigram", s_tri),
                        ("graph_signal", s_graph),
                    ),
                    matched_methods=tuple(dict.fromkeys(matched_methods)),
                    evidence=tuple(evidence),
                    is_test_file=test_flag,
                )
            )

        candidates.sort(key=lambda c: (-c.score, c.relative_path, c.qualified_name, c.symbol_id))
        if max_per_file > 0:
            per_file_counts: dict[str, int] = defaultdict(int)
            diverse: list[DiscoveryMatch] = []
            for cand in candidates:
                if per_file_counts[cand.relative_path] >= max_per_file:
                    continue
                per_file_counts[cand.relative_path] += 1
                diverse.append(cand)
                if len(diverse) >= top_k:
                    break
            return tuple(diverse)
        return tuple(candidates[:top_k])
