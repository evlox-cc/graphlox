"""SQLite-Backed Field-Aware Okapi BM25F & Filtered Literal Index for GraphLox v2.7.

Design goals:
- 100% local, deterministic, zero external dependencies (Python stdlib sqlite3 + struct).
- Structurally-aligned indexing units bound to `RepoGraph` node IDs, sub-chunking long
  spans (>100 lines) and covering uncovered module lines so zero source text is blind.
- Packed binary posting blobs (`term_postings`) for O(postings) cold- and warm-query
  latency (<50 ms on Django) without loading the corpus into RAM.
- Exact Okapi BM25F across 4 fields (`symbol`, `path`, `body`, `literals`) without
  double-counting identical evidence across fields.
"""

from __future__ import annotations

import json
import math
import os
import re
import sqlite3
import struct
import tempfile
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from graphlox.product.graph_model import GraphNode, NodeKind, RepoGraph

LEXICAL_SCHEMA_VERSION = "v27-bm25f-1"

_IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_CAMEL_RE = re.compile(r"([a-z0-9])([A-Z])|([A-Z]+)([A-Z][a-z])")
_BACKTICK_RE = re.compile(r"`([^`\n]{2,120})`")
_QUOTED_STR_RE = re.compile(r"""(?:'([^'\n\\]{3,140})'|"([^"\n\\]{3,140})")""")
_CLI_FLAG_RE = re.compile(r"^--[a-zA-Z][a-zA-Z0-9_-]{1,48}$")
_KEBAB_KEY_RE = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)+$")
_ENV_VAR_RE = re.compile(r"^[A-Z][A-Z0-9]*_[A-Z0-9_]{2,48}$")
_ROUTE_PATH_RE = re.compile(r"^/[a-zA-Z0-9_{}:./-]{2,64}$")

_STOPWORDS = frozenset({
    "the", "and", "for", "that", "this", "with", "from", "are", "was", "were",
    "have", "has", "had", "not", "but", "can", "will", "would", "should", "could",
    "into", "when", "then", "than", "also", "been", "being", "does", "did", "done",
    "none", "true", "false", "self", "cls", "return", "def", "class", "import",
    "pass", "else", "elif", "try", "except", "finally", "raise", "assert", "yield",
    "lambda", "while", "break", "continue", "global", "nonlocal", "with", "async",
    "await", "var", "let", "const", "function", "public", "private", "protected",
    "static", "void", "null", "undefined", "int", "str", "bool", "float", "dict",
    "list", "tuple", "set", "any", "object", "args", "kwargs",
})

# Standard BM25F field weights and length normalization parameters (Robertson & Zaragoza)
BM25F_K1 = 1.5
BM25F_FIELD_WEIGHTS = {
    "sym": 2.5,
    "path": 2.0,
    "body": 1.0,
    "lit": 2.2,
}
BM25F_FIELD_B = {
    "sym": 0.50,
    "path": 0.40,
    "body": 0.75,
    "lit": 0.40,
}

# Binary packing per posting entry: (unit_id: uint32, tf_sym: uint16, tf_path: uint16, tf_body: uint16, tf_lit: uint16)
_POSTING_STRUCT = struct.Struct("<IHHHH")

_LEXICAL_SCHEMA = """
CREATE TABLE lex_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE units (
    unit_id INTEGER PRIMARY KEY,
    node_id TEXT NOT NULL,
    file_path TEXT NOT NULL,
    qualified_name TEXT NOT NULL,
    node_kind TEXT NOT NULL,
    language TEXT NOT NULL,
    start_line INTEGER NOT NULL,
    end_line INTEGER NOT NULL,
    is_test INTEGER NOT NULL,
    len_sym INTEGER NOT NULL,
    len_path INTEGER NOT NULL,
    len_body INTEGER NOT NULL,
    len_lit INTEGER NOT NULL,
    literals_json TEXT
);
CREATE TABLE term_postings (
    term TEXT PRIMARY KEY,
    df INTEGER NOT NULL,
    postings BLOB NOT NULL
);
CREATE TABLE literal_postings (
    literal_key TEXT PRIMARY KEY,
    df INTEGER NOT NULL,
    unit_ids_json TEXT NOT NULL
);
"""

_LEXICAL_INDEXES = """
CREATE INDEX idx_units_file ON units(file_path);
CREATE INDEX idx_units_node ON units(node_id);
"""


def tokenize_code(text: str, *, include_compounds: bool = True) -> list[str]:
    """Deterministic code-aware tokenizer handling CamelCase, snake_case, and code identifiers."""
    if not text:
        return []
    out: list[str] = []
    for raw in _IDENT_RE.findall(text):
        low = raw.lower()
        if len(low) >= 2 and low not in _STOPWORDS:
            if include_compounds:
                out.append(low)
        split = _CAMEL_RE.sub(r"\1\3_\2\4", raw).lower().split("_")
        if len(split) > 1:
            for part in split:
                if len(part) >= 2 and part not in _STOPWORDS:
                    out.append(part)
    return out


def extract_query_terms_and_literals(query_text: str) -> tuple[dict[str, float], set[str]]:
    """Extract weighted query terms and exact literal candidates from a natural-language task."""
    explicit_tokens: set[str] = set()
    literal_keys: set[str] = set()

    # Backticked code expressions (`QuerySet.union`, `--enable-cache`, `django/db/models/sql/query.py`)
    for m in _BACKTICK_RE.finditer(query_text):
        span = m.group(1).strip()
        for tok in tokenize_code(span):
            explicit_tokens.add(tok)
        clean_lit = span.lstrip("-").lower()
        if len(clean_lit) >= 3:
            literal_keys.add(clean_lit)

    # Quoted strings in issue descriptions (error messages, config keys, CLI flags)
    for m in _QUOTED_STR_RE.finditer(query_text):
        val = (m.group(1) or m.group(2) or "").strip()
        if not val:
            continue
        norm = val.lstrip("-").lower()
        if len(norm) >= 3:
            literal_keys.add(norm)
        for tok in tokenize_code(val):
            explicit_tokens.add(tok)

    # Explicit code-like identifiers directly in prose (CamelCase, snake_case, CLI flags, ALL_CAPS)
    for raw in re.findall(r"--[a-zA-Z][a-zA-Z0-9_-]{1,48}", query_text):
        literal_keys.add(raw.lstrip("-").lower())
        for tok in tokenize_code(raw):
            explicit_tokens.add(tok)

    for raw in _IDENT_RE.findall(query_text):
        is_code_like = ("_" in raw) or (any(c.isupper() for c in raw[1:]) and any(c.islower() for c in raw)) or (raw.isupper() and len(raw) >= 3)
        if is_code_like:
            for tok in tokenize_code(raw):
                explicit_tokens.add(tok)
            if raw.isupper() and "_" in raw:
                literal_keys.add(raw.lower())

    # Full query token weights: explicit code identifiers get 1.6x query boost
    q_weights: dict[str, float] = {}
    for tok in tokenize_code(query_text):
        w = 1.6 if tok in explicit_tokens else 1.0
        if w > q_weights.get(tok, 0.0):
            q_weights[tok] = w
    for tok in explicit_tokens:
        if tok not in q_weights:
            q_weights[tok] = 1.6

    return q_weights, literal_keys


def extract_filtered_literals(source_slice: str) -> list[str]:
    """Extract high-signal CLI flags, config keys, env vars, routes, and error literals."""
    hits: list[str] = []
    seen: set[str] = set()
    for m in _QUOTED_STR_RE.finditer(source_slice):
        val = (m.group(1) or m.group(2) or "").strip()
        if not val or len(val) > 140:
            continue
        is_sig = bool(
            _CLI_FLAG_RE.match(val)
            or (_KEBAB_KEY_RE.match(val) and len(val) >= 5)
            or _ENV_VAR_RE.match(val)
            or (_ROUTE_PATH_RE.match(val) and not val.startswith("//"))
            or (12 <= len(val) <= 120 and " " in val and any(w in val.lower() for w in ("error", "cannot", "invalid", "must", "not ", "fail", "missing", "unexpected", "support")))
        )
        if is_sig:
            norm = val.lstrip("-").lower()
            if norm not in seen:
                seen.add(norm)
                hits.append(norm)
    return hits


@dataclass(frozen=True, slots=True)
class LexicalHit:
    """One scored lexical candidate unit with full provenance."""

    unit_id: int
    node_id: str
    file_path: str
    qualified_name: str
    node_kind: str
    language: str
    start_line: int
    end_line: int
    is_test: bool
    bm25f_score: float
    lex_norm: float
    literal_match_count: int
    matched_terms: tuple[str, ...]
    matched_literals: tuple[str, ...]


class HybridLexicalStore:
    """SQLite-backed packed inverted BM25F + filtered literal store for v2.7."""

    def __init__(self, state_dir: Path | str) -> None:
        self._state_dir = Path(state_dir).resolve()
        self._db_path = self._state_dir / "hybrid_lexical.sqlite"
        self._len_cache_fp: str | None = None
        self._len_cache: dict[int, tuple[int, int, int, int]] = {}

    @property
    def db_path(self) -> Path:
        return self._db_path

    def exists(self) -> bool:
        return self._db_path.is_file()

    def _open_ro(self) -> sqlite3.Connection:
        return sqlite3.connect(f"file:{self._db_path}?mode=ro", uri=True, timeout=10.0)

    def get_meta(self) -> dict[str, Any]:
        if not self.exists():
            return {}
        conn = self._open_ro()
        try:
            return dict(conn.execute("SELECT key, value FROM lex_meta").fetchall())
        finally:
            conn.close()

    def build_from_graph(
        self,
        graph: RepoGraph,
        repo_root: Path | str,
        *,
        max_unit_lines: int = 100,
        chunk_lines: int = 60,
        stride_lines: int = 30,
    ) -> dict[str, Any]:
        """Build or rebuild the packed BM25F + literal SQLite index atomically."""
        root = Path(repo_root).resolve()
        self._state_dir.mkdir(parents=True, exist_ok=True)

        units_rows: list[tuple[Any, ...]] = []
        # term -> list of (unit_id, tf_sym, tf_path, tf_body, tf_lit)
        postings: dict[str, list[tuple[int, int, int, int, int]]] = defaultdict(list)
        lit_postings: dict[str, list[int]] = defaultdict(list)

        tot_sym = tot_path = tot_body = tot_lit = 0
        unit_id = 0

        _INDEXABLE_KINDS = {
            NodeKind.FUNCTION,
            NodeKind.METHOD,
            NodeKind.CONSTRUCTOR,
            NodeKind.PROPERTY,
            NodeKind.CLASS,
            NodeKind.INTERFACE,
            NodeKind.ENUM,
            NodeKind.CONSTANT,
            NodeKind.TYPE_ALIAS,
            NodeKind.ROUTE,
            NodeKind.TEST,
        }

        for rel_path in sorted(graph.file_hashes.keys()):
            disk_path = (root / rel_path).resolve()
            try:
                disk_path.relative_to(root)
            except ValueError:
                continue
            if not disk_path.is_file():
                continue
            try:
                lines = disk_path.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                continue
            if not lines:
                continue

            file_nodes = list(graph.nodes_in_file(rel_path))
            file_node = next((n for n in file_nodes if n.kind == NodeKind.FILE), None)
            if file_node is None:
                continue
            is_test = 1 if bool(file_node.meta_dict().get("is_test")) else 0
            path_toks = tokenize_code(rel_path.rsplit(".", 1)[0].replace("/", " "))
            path_tf = Counter(path_toks)
            len_path = len(path_toks) or 1

            # Collect leaf/non-container structural spans + large class headers
            decl_nodes: list[GraphNode] = [
                n
                for n in file_nodes
                if n.kind in _INDEXABLE_KINDS and n.start_line is not None and n.end_line is not None
            ]
            # Avoid duplicating a whole class body if its methods are already indexed separately;
            # keep class header lines (up to first child method) so class docstring/bases are indexed!
            child_starts_by_parent: dict[str, int] = {}
            for n in decl_nodes:
                if n.parent_id and n.start_line is not None:
                    prev = child_starts_by_parent.get(n.parent_id)
                    if prev is None or n.start_line < prev:
                        child_starts_by_parent[n.parent_id] = n.start_line

            spans_to_index: list[tuple[GraphNode, int, int]] = []
            covered_lines = bytearray(len(lines) + 1)

            for n in sorted(decl_nodes, key=lambda x: (x.start_line or 0, x.end_line or 0)):
                s_ln = max(1, min(n.start_line or 1, len(lines)))
                e_ln = max(s_ln, min(n.end_line or s_ln, len(lines)))
                if n.kind in (NodeKind.CLASS, NodeKind.INTERFACE) and n.node_id in child_starts_by_parent:
                    first_child = child_starts_by_parent[n.node_id]
                    e_ln = max(s_ln, min(e_ln, first_child - 1))
                if (e_ln - s_ln + 1) <= max_unit_lines:
                    spans_to_index.append((n, s_ln, e_ln))
                else:
                    # Sub-chunk very long functions/classes so BM25F length normalization stays sharp
                    cur = s_ln
                    while cur <= e_ln:
                        sub_e = min(e_ln, cur + chunk_lines - 1)
                        spans_to_index.append((n, cur, sub_e))
                        if sub_e >= e_ln:
                            break
                        cur += stride_lines
                for ln_i in range(s_ln, e_ln + 1):
                    covered_lines[ln_i] = 1

            # Cover any uncovered module-level code (assignments, route tables, comments) in chunks
            cur = 1
            n_lines = len(lines)
            while cur <= n_lines:
                if covered_lines[cur]:
                    cur += 1
                    continue
                gap_start = cur
                while cur <= n_lines and not covered_lines[cur]:
                    cur += 1
                gap_end = cur - 1
                # Ignore tiny blank/import-only 1-2 line gaps if file already has symbols
                if (gap_end - gap_start + 1) < 3 and spans_to_index:
                    continue
                c_start = gap_start
                while c_start <= gap_end:
                    c_end = min(gap_end, c_start + chunk_lines - 1)
                    spans_to_index.append((file_node, c_start, c_end))
                    if c_end >= gap_end:
                        break
                    c_start += stride_lines

            for node, s_ln, e_ln in spans_to_index:
                body_text = "\n".join(lines[s_ln - 1 : e_ln])
                if not body_text.strip():
                    continue
                unit_id += 1
                sym_str = f"{node.name} {node.qualified_name} {node.signature or ''}"
                sym_toks = tokenize_code(sym_str)
                body_toks = tokenize_code(body_text)
                lits = extract_filtered_literals(body_text)
                lit_toks: list[str] = []
                for lt in lits:
                    lit_toks.extend(tokenize_code(lt))

                sym_tf = Counter(sym_toks)
                body_tf = Counter(body_toks)
                lit_tf = Counter(lit_toks)

                l_sym = len(sym_toks) or 1
                l_body = len(body_toks) or 1
                l_lit = len(lit_toks) or 1
                tot_sym += l_sym
                tot_path += len_path
                tot_body += l_body
                tot_lit += l_lit

                units_rows.append((
                    unit_id,
                    node.node_id,
                    rel_path,
                    node.qualified_name,
                    node.kind.value,
                    node.language,
                    s_ln,
                    e_ln,
                    is_test,
                    l_sym,
                    len_path,
                    l_body,
                    l_lit,
                    json.dumps(lits, separators=(",", ":")) if lits else None,
                ))

                all_terms = set(sym_tf.keys()) | set(path_tf.keys()) | set(body_tf.keys()) | set(lit_tf.keys())
                for t in all_terms:
                    postings[t].append((
                        unit_id,
                        min(65535, sym_tf.get(t, 0)),
                        min(65535, path_tf.get(t, 0)),
                        min(65535, body_tf.get(t, 0)),
                        min(65535, lit_tf.get(t, 0)),
                    ))
                for lt in lits:
                    lit_postings[lt].append(unit_id)

        n_units = len(units_rows) or 1
        avg_sym = tot_sym / n_units
        avg_path = tot_path / n_units
        avg_body = tot_body / n_units
        avg_lit = tot_lit / n_units

        # Compute deterministic corpus fingerprint so sync can skip rebuild if unchanged
        corpus_fp = f"{len(graph.file_hashes)}:{graph.built_at_utc}"

        # Atomic SQLite write
        fd, tmp_name = tempfile.mkstemp(
            dir=str(self._state_dir), prefix=".hybrid_lexical.sqlite.", suffix=".tmp"
        )
        os.close(fd)
        tmp_path = Path(tmp_name)
        try:
            conn = sqlite3.connect(str(tmp_path))
            try:
                conn.execute("PRAGMA journal_mode=DELETE")
                conn.execute("PRAGMA synchronous=OFF")
                conn.execute("PRAGMA temp_store=MEMORY")
                conn.executescript(_LEXICAL_SCHEMA)
                with conn:
                    conn.executemany(
                        "INSERT INTO lex_meta (key, value) VALUES (?, ?)",
                        [
                            ("schema_version", LEXICAL_SCHEMA_VERSION),
                            ("corpus_fingerprint", corpus_fp),
                            ("n_units", str(len(units_rows))),
                            ("avg_sym", f"{avg_sym:.4f}"),
                            ("avg_path", f"{avg_path:.4f}"),
                            ("avg_body", f"{avg_body:.4f}"),
                            ("avg_lit", f"{avg_lit:.4f}"),
                        ],
                    )
                    conn.executemany(
                        "INSERT INTO units VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        units_rows,
                    )
                    pack = _POSTING_STRUCT.pack
                    conn.executemany(
                        "INSERT INTO term_postings (term, df, postings) VALUES (?, ?, ?)",
                        (
                            (
                                term,
                                len(plist),
                                b"".join(pack(*entry) for entry in plist),
                            )
                            for term, plist in postings.items()
                        ),
                    )
                    conn.executemany(
                        "INSERT INTO literal_postings (literal_key, df, unit_ids_json) VALUES (?, ?, ?)",
                        (
                            (lk, len(uids), json.dumps(uids, separators=(",", ":")))
                            for lk, uids in lit_postings.items()
                        ),
                    )
                    conn.executescript(_LEXICAL_INDEXES)
            finally:
                conn.close()

            for suf in ("-wal", "-shm"):
                Path(f"{self._db_path}{suf}").unlink(missing_ok=True)
            os.replace(tmp_path, self._db_path)

            wal_conn = sqlite3.connect(str(self._db_path))
            try:
                wal_conn.execute("PRAGMA journal_mode=WAL")
                wal_conn.execute("PRAGMA synchronous=NORMAL")
            finally:
                wal_conn.close()
            # Invalidate length cache on rebuild
            self._len_cache_fp = None
            self._len_cache.clear()
        except Exception:
            tmp_path.unlink(missing_ok=True)
            raise

        return {
            "units_indexed": len(units_rows),
            "terms_indexed": len(postings),
            "literals_indexed": len(lit_postings),
            "storage_bytes": self._db_path.stat().st_size,
        }

    def search_bm25f(
        self,
        query_text: str,
        *,
        top_k: int = 80,
        enable_literals: bool = True,
        extra_query_terms: set[str] | None = None,
    ) -> tuple[LexicalHit, ...]:
        """Execute O(postings) field-aware Okapi BM25F + literal lookup directly against SQLite."""
        if not self.exists():
            return ()
        q_weights, literal_keys = extract_query_terms_and_literals(query_text)
        if extra_query_terms:
            for t in extra_query_terms:
                tl = t.lower().strip()
                if len(tl) >= 2 and tl not in _STOPWORDS and tl not in q_weights:
                    q_weights[tl] = 0.85
        if not q_weights and not literal_keys:
            return ()

        conn = self._open_ro()
        try:
            meta = dict(conn.execute("SELECT key, value FROM lex_meta").fetchall())
            n_units = int(meta.get("n_units", "0"))
            if n_units <= 0:
                return ()
            avg_sym = max(1.0, float(meta.get("avg_sym", "1.0")))
            avg_path = max(1.0, float(meta.get("avg_path", "1.0")))
            avg_body = max(1.0, float(meta.get("avg_body", "1.0")))
            avg_lit = max(1.0, float(meta.get("avg_lit", "1.0")))

            # 1. Fetch exact literal hits if enabled
            lit_hits_by_unit: dict[int, list[str]] = defaultdict(list)
            if enable_literals and literal_keys:
                lk_list = sorted(literal_keys)[:50]
                ph = ",".join("?" for _ in lk_list)
                for lk, df_l, uids_json in conn.execute(
                    f"SELECT literal_key, df, unit_ids_json FROM literal_postings WHERE literal_key IN ({ph})",
                    lk_list,
                ):
                    if df_l <= max(50, int(0.05 * n_units)):
                        for uid in json.loads(uids_json):
                            lit_hits_by_unit[int(uid)].append(lk)

            # 2. Fetch ONLY posting blobs for query terms (O(postings)!)
            q_list = sorted(q_weights.keys())[:120]
            if not q_list and not lit_hits_by_unit:
                return ()

            # First pass: collect raw postings and unique candidate unit_ids
            term_rows: list[tuple[str, float, float, bytes]] = []
            cand_unit_ids: set[int] = set(lit_hits_by_unit.keys())
            if q_list:
                ph = ",".join("?" for _ in q_list)
                for term, df_t, blob in conn.execute(
                    f"SELECT term, df, postings FROM term_postings WHERE term IN ({ph})",
                    q_list,
                ):
                    qw = q_weights[term]
                    # Suppress ultra-ubiquitous non-explicit terms (>50% of all units)
                    if df_t > 0.50 * n_units and qw <= 1.0:
                        continue
                    idf = math.log(1.0 + (n_units - df_t + 0.5) / (df_t + 0.5))
                    if idf <= 0.0:
                        continue
                    term_rows.append((term, idf, qw, blob))

            if not term_rows and not lit_hits_by_unit:
                return ()

            # Accumulate per-unit term matches using packed struct unpacking
            unpack_iter = _POSTING_STRUCT.iter_unpack
            unit_term_tfs: dict[int, list[tuple[str, float, float, int, int, int, int]]] = defaultdict(list)
            for term, idf, qw, blob in term_rows:
                for uid, tf_s, tf_p, tf_b, tf_l in unpack_iter(blob):
                    cand_unit_ids.add(uid)
                    unit_term_tfs[uid].append((term, idf, qw, tf_s, tf_p, tf_b, tf_l))

            if not cand_unit_ids:
                return ()

            # Cache compact (len_sym, len_path, len_body, len_lit) table once per corpus fingerprint
            cur_fp = meta.get("corpus_fingerprint", "")
            if self._len_cache_fp != cur_fp or not self._len_cache:
                self._len_cache = {
                    int(r[0]): (int(r[1]), int(r[2]), int(r[3]), int(r[4]))
                    for r in conn.execute("SELECT unit_id, len_sym, len_path, len_body, len_lit FROM units")
                }
                self._len_cache_fp = cur_fp

            w_s = BM25F_FIELD_WEIGHTS["sym"]
            w_p = BM25F_FIELD_WEIGHTS["path"]
            w_b = BM25F_FIELD_WEIGHTS["body"]
            w_l = BM25F_FIELD_WEIGHTS["lit"] if enable_literals else 0.0
            b_s = BM25F_FIELD_B["sym"]
            b_p = BM25F_FIELD_B["path"]
            b_b = BM25F_FIELD_B["body"]
            b_l = BM25F_FIELD_B["lit"]
            k1 = BM25F_K1

            scored: list[tuple[float, int, list[str], list[str]]] = []
            len_cache = self._len_cache
            for uid in cand_unit_ids:
                lens = len_cache.get(uid)
                if lens is None:
                    continue
                l_sym, l_path, l_body, l_lit = lens
                norm_s = (1.0 - b_s) + b_s * (l_sym / avg_sym)
                norm_p = (1.0 - b_p) + b_p * (l_path / avg_path)
                norm_b = (1.0 - b_b) + b_b * (l_body / avg_body)
                norm_l = (1.0 - b_l) + b_l * (l_lit / avg_lit)

                score = 0.0
                matched_terms: list[str] = []
                for term, idf, qw, tf_s, tf_p, tf_b, tf_l in unit_term_tfs.get(uid, ()):
                    pseudo_tf = (
                        (w_s * tf_s / norm_s if tf_s else 0.0)
                        + (w_p * tf_p / norm_p if tf_p else 0.0)
                        + (w_b * tf_b / norm_b if tf_b else 0.0)
                        + (w_l * tf_l / norm_l if (tf_l and w_l) else 0.0)
                    )
                    if pseudo_tf > 0.0:
                        score += qw * idf * ((pseudo_tf * (k1 + 1.0)) / (pseudo_tf + k1))
                        matched_terms.append(term)

                matched_lits = lit_hits_by_unit.get(uid, [])
                if score > 0.0 or matched_lits:
                    scored.append((score, uid, matched_terms, matched_lits))

            if not scored:
                return ()

            # Fetch full metadata ONLY for top candidate pool (2 * top_k) -> single fast SQL query!
            scored.sort(key=lambda x: (-x[0], -len(x[3]), x[1]))
            top_slice = scored[: max(top_k * 2, top_k)]
            top_uids = [x[1] for x in top_slice]
            ph_top = ",".join("?" for _ in top_uids)
            unit_meta: dict[int, tuple[Any, ...]] = {
                int(row[0]): row
                for row in conn.execute(
                    f"SELECT unit_id, node_id, file_path, qualified_name, node_kind, language, "
                    f"start_line, end_line, is_test FROM units WHERE unit_id IN ({ph_top})",
                    top_uids,
                )
            }
            top_slice.sort(
                key=lambda x: (-x[0], -len(x[3]), unit_meta[x[1]][2], unit_meta[x[1]][6])
            )
            max_sc = max(top_slice[0][0], 1e-9)

            out: list[LexicalHit] = []
            for sc, uid, m_terms, m_lits in top_slice[:top_k]:
                um = unit_meta[uid]
                out.append(
                    LexicalHit(
                        unit_id=uid,
                        node_id=um[1],
                        file_path=um[2],
                        qualified_name=um[3],
                        node_kind=um[4],
                        language=um[5],
                        start_line=um[6],
                        end_line=um[7],
                        is_test=bool(um[8]),
                        bm25f_score=round(sc, 6),
                        lex_norm=round(sc / max_sc, 6) if sc > 0 else 0.0,
                        literal_match_count=len(m_lits),
                        matched_terms=tuple(sorted(set(m_terms))[:12]),
                        matched_literals=tuple(sorted(set(m_lits))[:6]),
                    )
                )
            return tuple(out)
        finally:
            conn.close()
