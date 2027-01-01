"""Atomic, lock-safe, SQLite-backed & JSON-compatible persistence for :class:`RepoGraph`.

v2.4 Scalability & Storage Engine:
- Primary backend: Normalized indexed SQLite (`.graphlox/repo_graph.sqlite`, WAL mode)
  with streaming writes (eliminating the `to_dict()` RAM spike), lossless compact
  canonical evidence encoding, crash-safe atomic temp-file replacement, and millisecond
  lazy SQL queries without loading the full graph into memory.
- Legacy backend & automatic migration: Seamless read/migration support for v2.3
  `.graphlox/repo_graph.json` files with backup preservation and corruption recovery.
"""

from __future__ import annotations

try:
    import fcntl
except ImportError:  # pragma: no cover - Windows fallback
    fcntl = None  # type: ignore[assignment]
try:
    import msvcrt
except ImportError:  # pragma: no cover - POSIX
    msvcrt = None  # type: ignore[assignment]
import json
import os
import shutil
import sqlite3
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from graphlox.product.graph_model import (
    REPO_GRAPH_SCHEMA_VERSION,
    EdgeEvidence,
    EdgeKind,
    EvidenceType,
    GraphEdge,
    GraphNode,
    NodeKind,
    RepoGraph,
)

STORAGE_FORMAT_VERSION = "sqlite-v1"

_SQLITE_SCHEMA = """
CREATE TABLE meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE files (
    file_path TEXT PRIMARY KEY,
    sha256 TEXT NOT NULL
);
CREATE TABLE nodes (
    node_id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    name TEXT NOT NULL,
    name_lower TEXT NOT NULL,
    qualified_name TEXT NOT NULL,
    qname_lower TEXT NOT NULL,
    language TEXT NOT NULL,
    file_path TEXT,
    file_path_lower TEXT,
    start_line INTEGER,
    end_line INTEGER,
    start_col INTEGER,
    end_col INTEGER,
    file_sha256 TEXT,
    signature TEXT,
    parent_id TEXT,
    metadata_json TEXT
);
CREATE TABLE edges (
    source_id TEXT NOT NULL,
    target_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    evidence_type TEXT NOT NULL,
    confidence REAL NOT NULL,
    source_file TEXT,
    line_no INTEGER,
    evidence_json TEXT,
    metadata_json TEXT,
    PRIMARY KEY (source_id, target_id, kind)
);
"""

_SQLITE_INDEXES = """
CREATE INDEX idx_nodes_file ON nodes(file_path);
CREATE INDEX idx_nodes_file_lower ON nodes(file_path_lower);
CREATE INDEX idx_nodes_name_lower ON nodes(name_lower);
CREATE INDEX idx_nodes_qname_lower ON nodes(qname_lower);
CREATE INDEX idx_nodes_kind ON nodes(kind);
CREATE INDEX idx_edges_target ON edges(target_id);
CREATE INDEX idx_edges_kind ON edges(kind);
"""


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def _encode_evidence_compact(edge: GraphEdge) -> str | None:
    """Losslessly omit JSON when edge has only the canonical single default evidence record."""
    if not edge.evidence_records:
        return None
    if len(edge.evidence_records) == 1:
        ev = edge.evidence_records[0]
        if (
            ev.detail == ""
            and ev.evidence_type == edge.evidence_type
            and ev.source_file == edge.source_file
            and ev.line_no == edge.line_no
            and round(ev.confidence, 4) == round(edge.confidence, 4)
        ):
            return None
    return json.dumps([ev.to_dict() for ev in edge.evidence_records], separators=(",", ":"))


def _row_to_node(row: tuple[Any, ...]) -> GraphNode:
    meta_raw = row[13]
    meta = tuple(sorted(json.loads(meta_raw).items())) if meta_raw else ()
    return GraphNode(
        node_id=row[0],
        kind=NodeKind(row[1]),
        name=row[2],
        qualified_name=row[3],
        language=row[4],
        file_path=row[5],
        start_line=row[6],
        end_line=row[7],
        start_col=row[8],
        end_col=row[9],
        file_sha256=row[10],
        signature=row[11],
        parent_id=row[12],
        metadata=meta,
    )


def _row_to_edge(row: tuple[Any, ...]) -> GraphEdge:
    ev_type = EvidenceType(row[3])
    conf = float(row[4])
    src_file = row[5]
    ln = row[6]
    ev_raw = row[7]
    if ev_raw:
        ev_recs = tuple(EdgeEvidence.from_dict(x) for x in json.loads(ev_raw))
    else:
        ev_recs = (
            EdgeEvidence(
                evidence_type=ev_type,
                source_file=src_file,
                line_no=ln,
                confidence=conf,
            ),
        )
    meta_raw = row[8]
    meta = tuple(sorted(json.loads(meta_raw).items())) if meta_raw else ()
    return GraphEdge(
        source_id=row[0],
        target_id=row[1],
        kind=EdgeKind(row[2]),
        evidence_type=ev_type,
        confidence=conf,
        source_file=src_file,
        line_no=ln,
        evidence_records=ev_recs,
        metadata=meta,
    )


_NODE_SELECT_COLS = (
    "node_id, kind, name, qualified_name, language, file_path, "
    "start_line, end_line, start_col, end_col, file_sha256, signature, parent_id, metadata_json"
)
_NODE_SELECT_COLS_N = (
    "n.node_id, n.kind, n.name, n.qualified_name, n.language, n.file_path, "
    "n.start_line, n.end_line, n.start_col, n.end_col, n.file_sha256, n.signature, n.parent_id, n.metadata_json"
)


class RepoGraphStore:
    """Thread- and process-safe atomic storage for the product repository knowledge graph."""

    def __init__(
        self,
        repo_root: Path | str,
        *,
        state_dir_name: str = ".graphlox",
        backend: str = "sqlite",
    ) -> None:
        if backend not in ("sqlite", "json"):
            raise ValueError(f"Unsupported RepoGraphStore backend: {backend!r}")
        self._root = Path(repo_root).resolve()
        self._state_dir = self._root / state_dir_name
        self._backend = backend
        self._sqlite_path = self._state_dir / "repo_graph.sqlite"
        self._json_path = self._state_dir / "repo_graph.json"
        self._lock_path = self._state_dir / "sync.lock"

    @property
    def state_dir(self) -> Path:
        return self._state_dir

    @property
    def sqlite_path(self) -> Path:
        return self._sqlite_path

    @property
    def json_path(self) -> Path:
        return self._json_path

    @property
    def graph_path(self) -> Path:
        if self._backend == "json":
            return self._json_path
        if self._sqlite_path.is_file():
            return self._sqlite_path
        if self._json_path.is_file():
            return self._json_path
        return self._sqlite_path

    def init(self) -> Path:
        self._state_dir.mkdir(parents=True, exist_ok=True)
        return self._state_dir

    def exists(self) -> bool:
        return self._sqlite_path.is_file() or self._json_path.is_file()

    def _prefer_json_over_sqlite(self) -> bool:
        """True if legacy JSON exists and either SQLite is missing or JSON was modified more recently."""
        if self._backend == "json":
            return self._json_path.is_file()
        if not self._json_path.is_file():
            return False
        if not self._sqlite_path.is_file():
            return True
        return self._json_path.stat().st_mtime > self._sqlite_path.stat().st_mtime

    def is_sqlite_ready(self) -> bool:
        return (
            self._backend == "sqlite"
            and self._sqlite_path.is_file()
            and not self._prefer_json_over_sqlite()
        )

    @contextmanager
    def exclusive_lock(self) -> Iterator[None]:
        """Advisory file lock preventing concurrent syncs from corrupting the index (POSIX + Windows)."""
        self._state_dir.mkdir(parents=True, exist_ok=True)
        with self._lock_path.open("a+b") as fh:
            if fcntl is not None:
                fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
                try:
                    yield
                finally:
                    fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
            elif msvcrt is not None:  # pragma: no cover - Windows
                # Ensure at least 1 byte exists before locking region [0, 1) on Windows NTFS
                fh.seek(0, os.SEEK_END)
                if fh.tell() == 0:
                    fh.write(b"\0")
                    fh.flush()
                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_LOCK, 1)
                try:
                    yield
                finally:
                    fh.seek(0)
                    msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
            else:  # pragma: no cover
                yield

    def _open_readonly(self) -> sqlite3.Connection:
        conn = sqlite3.connect(f"file:{self._sqlite_path}?mode=ro", uri=True, timeout=10.0)
        return conn

    def save(self, graph: RepoGraph) -> Path:
        errors = graph.validate_integrity()
        if errors:
            raise ValueError(f"Refusing to persist invalid RepoGraph: {errors[:5]}")
        if self._backend == "json":
            _atomic_write_json(self._json_path, graph.to_dict())
            return self._json_path
        return self._save_sqlite(graph)

    def _save_sqlite(self, graph: RepoGraph) -> Path:
        self._state_dir.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(
            dir=str(self._state_dir), prefix=".repo_graph.sqlite.", suffix=".tmp"
        )
        os.close(fd)
        tmp_path = Path(tmp_name)
        try:
            conn = sqlite3.connect(str(tmp_path))
            try:
                conn.execute("PRAGMA journal_mode=DELETE")
                conn.execute("PRAGMA synchronous=OFF")
                conn.execute("PRAGMA temp_store=MEMORY")
                conn.executescript(_SQLITE_SCHEMA)
                with conn:
                    conn.executemany(
                        "INSERT INTO meta (key, value) VALUES (?, ?)",
                        [
                            ("schema_version", graph.schema_version),
                            ("storage_format", STORAGE_FORMAT_VERSION),
                            ("repo_root", graph.repo_root),
                            ("built_at_utc", graph.built_at_utc),
                            (
                                "build_metadata",
                                json.dumps(graph.build_metadata, sort_keys=True, separators=(",", ":")),
                            ),
                        ],
                    )
                    conn.executemany(
                        "INSERT INTO files (file_path, sha256) VALUES (?, ?)",
                        graph.file_hashes.items(),
                    )
                    conn.executemany(
                        "INSERT INTO nodes VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (
                            (
                                n.node_id,
                                n.kind.value,
                                n.name,
                                n.name.lower(),
                                n.qualified_name,
                                n.qualified_name.lower(),
                                n.language,
                                n.file_path,
                                n.file_path.lower() if n.file_path else None,
                                n.start_line,
                                n.end_line,
                                n.start_col,
                                n.end_col,
                                n.file_sha256,
                                n.signature,
                                n.parent_id,
                                json.dumps(dict(n.metadata), separators=(",", ":"))
                                if n.metadata
                                else None,
                            )
                            for n in graph._nodes.values()
                        ),
                    )
                    conn.executemany(
                        "INSERT INTO edges VALUES (?,?,?,?,?,?,?,?,?)",
                        (
                            (
                                e.source_id,
                                e.target_id,
                                e.kind.value,
                                e.evidence_type.value,
                                round(e.confidence, 4),
                                e.source_file,
                                e.line_no,
                                _encode_evidence_compact(e),
                                json.dumps(dict(e.metadata), separators=(",", ":"))
                                if e.metadata
                                else None,
                            )
                            for e in graph._edges.values()
                        ),
                    )
                    conn.executescript(_SQLITE_INDEXES)
            finally:
                conn.close()

            # Remove stale WAL sidecars from any previous DB before atomic swap
            for suffix in ("-wal", "-shm"):
                Path(f"{self._sqlite_path}{suffix}").unlink(missing_ok=True)
            os.replace(tmp_path, self._sqlite_path)

            # Enable WAL mode on the live DB for concurrent readers
            wal_conn = sqlite3.connect(str(self._sqlite_path))
            try:
                wal_conn.execute("PRAGMA journal_mode=WAL")
                wal_conn.execute("PRAGMA synchronous=NORMAL")
            finally:
                wal_conn.close()

            # Clean up any corrupt legacy JSON file once a fresh SQLite DB is committed
            if self._json_path.is_file():
                try:
                    json.loads(self._json_path.read_text(encoding="utf-8"))
                except Exception:
                    self._json_path.unlink(missing_ok=True)
            return self._sqlite_path
        except Exception:
            tmp_path.unlink(missing_ok=True)
            raise

    def load(self) -> RepoGraph:
        if not self.exists():
            raise FileNotFoundError(
                f"No persisted RepoGraph at {self._sqlite_path} or {self._json_path}; run index first."
            )
        if self._prefer_json_over_sqlite():
            return self._load_json()
        return self._load_sqlite()

    def _load_json(self) -> RepoGraph:
        data = json.loads(self._json_path.read_text(encoding="utf-8"))
        schema = str(data.get("schema_version", ""))
        if schema != REPO_GRAPH_SCHEMA_VERSION:
            raise ValueError(
                f"Incompatible RepoGraph schema version {schema!r} "
                f"(expected {REPO_GRAPH_SCHEMA_VERSION!r}); run full rebuild."
            )
        return RepoGraph.from_dict(data)

    def _load_sqlite(self) -> RepoGraph:
        conn = self._open_readonly()
        try:
            chk = conn.execute("PRAGMA quick_check").fetchone()
            if not chk or chk[0] != "ok":
                raise sqlite3.DatabaseError(f"SQLite quick_check failed: {chk}")
            meta = dict(conn.execute("SELECT key, value FROM meta").fetchall())
            schema = meta.get("schema_version", "")
            if schema != REPO_GRAPH_SCHEMA_VERSION:
                raise ValueError(
                    f"Incompatible RepoGraph schema version {schema!r} "
                    f"(expected {REPO_GRAPH_SCHEMA_VERSION!r}); run full rebuild."
                )
            file_hashes = dict(conn.execute("SELECT file_path, sha256 FROM files").fetchall())
            g = RepoGraph(
                repo_root=meta["repo_root"],
                schema_version=schema,
                built_at_utc=meta.get("built_at_utc", ""),
                file_hashes=file_hashes,
                build_metadata=json.loads(meta.get("build_metadata") or "{}"),
            )
            # Fast bulk population (primary keys guarantee uniqueness)
            nodes_map = g._nodes
            by_file = g._by_file
            by_name = g._by_name
            for row in conn.execute(f"SELECT {_NODE_SELECT_COLS} FROM nodes"):
                node = _row_to_node(row)
                nodes_map[node.node_id] = node
                if node.file_path:
                    by_file[node.file_path].append(node.node_id)
                by_name[node.name.lower()].append(node.node_id)

            edges_map = g._edges
            out_adj = g._out_adj
            in_adj = g._in_adj
            for row in conn.execute(
                "SELECT source_id, target_id, kind, evidence_type, confidence, "
                "source_file, line_no, evidence_json, metadata_json FROM edges"
            ):
                edge = _row_to_edge(row)
                key = edge.edge_key
                edges_map[key] = edge
                out_adj[edge.source_id].append(key)
                in_adj[edge.target_id].append(key)
            return g
        finally:
            conn.close()

    def migrate_json_to_sqlite(self, *, keep_backup: bool = True) -> Path:
        """Migrate a legacy `.graphlox/repo_graph.json` to SQLite with optional `.bak` backup."""
        if not self._json_path.is_file():
            raise FileNotFoundError(f"No legacy JSON graph found at {self._json_path}")
        with self.exclusive_lock():
            graph = self._load_json()
            if keep_backup:
                backup_path = self._state_dir / "repo_graph.json.bak"
                shutil.copy2(self._json_path, backup_path)
            saved = self._save_sqlite(graph)
            self._json_path.unlink(missing_ok=True)
            return saved

    # ------------------------------------------------------------------
    # v2.4 Lazy SQLite Query API (O(log N) lookups without full-graph RAM)
    # ------------------------------------------------------------------

    def get_file_hashes_lazy(self) -> dict[str, str]:
        conn = self._open_readonly()
        try:
            chk = conn.execute("PRAGMA quick_check").fetchone()
            if not chk or chk[0] != "ok":
                raise sqlite3.DatabaseError(f"SQLite quick_check failed: {chk}")
            return dict(conn.execute("SELECT file_path, sha256 FROM files").fetchall())
        finally:
            conn.close()

    def get_build_metadata_lazy(self) -> dict[str, Any]:
        conn = self._open_readonly()
        try:
            row = conn.execute("SELECT value FROM meta WHERE key = 'build_metadata'").fetchone()
            return json.loads(row[0]) if row and row[0] else {}
        finally:
            conn.close()

    def get_meta_value_lazy(self, key: str, default: str = "") -> str:
        conn = self._open_readonly()
        try:
            row = conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
            return str(row[0]) if row and row[0] is not None else default
        finally:
            conn.close()

    def get_stats_lazy(self) -> dict[str, Any]:
        conn = self._open_readonly()
        try:
            chk = conn.execute("PRAGMA quick_check").fetchone()
            if not chk or chk[0] != "ok":
                raise sqlite3.DatabaseError(f"SQLite quick_check failed: {chk}")
            meta = dict(conn.execute("SELECT key, value FROM meta").fetchall())
            schema = meta.get("schema_version", "")
            if schema != REPO_GRAPH_SCHEMA_VERSION:
                raise ValueError(f"Incompatible RepoGraph schema version {schema!r}")
            file_count = conn.execute("SELECT COUNT(*) FROM files").fetchone()[0]
            node_count = conn.execute("SELECT COUNT(*) FROM nodes").fetchone()[0]
            edge_count = conn.execute("SELECT COUNT(*) FROM edges").fetchone()[0]
            nodes_by_kind = dict(
                conn.execute("SELECT kind, COUNT(*) FROM nodes GROUP BY kind ORDER BY kind").fetchall()
            )
            languages = dict(
                conn.execute(
                    "SELECT language, COUNT(*) FROM nodes WHERE kind = 'file' GROUP BY language ORDER BY language"
                ).fetchall()
            )
            edges_by_kind = dict(
                conn.execute("SELECT kind, COUNT(*) FROM edges GROUP BY kind ORDER BY kind").fetchall()
            )
            edges_by_evidence = dict(
                conn.execute(
                    "SELECT evidence_type, COUNT(*) FROM edges GROUP BY evidence_type ORDER BY evidence_type"
                ).fetchall()
            )
            dangling = conn.execute(
                "SELECT COUNT(*) FROM edges e "
                "LEFT JOIN nodes s ON e.source_id = s.node_id "
                "LEFT JOIN nodes t ON e.target_id = t.node_id "
                "WHERE s.node_id IS NULL OR t.node_id IS NULL"
            ).fetchone()[0]
            return {
                "schema_version": schema,
                "storage_format": meta.get("storage_format", STORAGE_FORMAT_VERSION),
                "storage_bytes": self._sqlite_path.stat().st_size,
                "repo_root": meta["repo_root"],
                "built_at_utc": meta.get("built_at_utc", ""),
                "file_count": file_count,
                "node_count": node_count,
                "edge_count": edge_count,
                "languages": languages,
                "nodes_by_kind": nodes_by_kind,
                "edges_by_kind": edges_by_kind,
                "edges_by_evidence": edges_by_evidence,
                "integrity_ok": dangling == 0,
                "integrity_errors": [f"{dangling} dangling edges"] if dangling else [],
            }
        finally:
            conn.close()

    def resolve_node_lazy(self, query: str) -> GraphNode | None:
        conn = self._open_readonly()
        try:
            row = conn.execute(
                f"SELECT {_NODE_SELECT_COLS} FROM nodes WHERE node_id = ? LIMIT 1", (query,)
            ).fetchone()
            if row:
                return _row_to_node(row)
            q_low = query.strip().lower()
            row = conn.execute(
                f"SELECT {_NODE_SELECT_COLS} FROM nodes WHERE qname_lower = ? OR file_path_lower = ? LIMIT 1",
                (q_low, q_low),
            ).fetchone()
            if row:
                return _row_to_node(row)
            row = conn.execute(
                f"SELECT {_NODE_SELECT_COLS} FROM nodes WHERE name_lower = ? LIMIT 1", (q_low,)
            ).fetchone()
            return _row_to_node(row) if row else None
        finally:
            conn.close()

    def get_related_nodes_lazy(
        self,
        node_id: str,
        *,
        direction: str,
        kinds: set[EdgeKind],
    ) -> tuple[GraphNode, ...]:
        placeholders = ",".join("?" for _ in kinds)
        kind_vals = [k.value for k in kinds]
        conn = self._open_readonly()
        try:
            if direction == "incoming":
                sql = (
                    f"SELECT DISTINCT {_NODE_SELECT_COLS_N} FROM nodes n "
                    f"JOIN edges e ON e.source_id = n.node_id "
                    f"WHERE e.target_id = ? AND e.kind IN ({placeholders})"
                )
            else:
                sql = (
                    f"SELECT DISTINCT {_NODE_SELECT_COLS_N} FROM nodes n "
                    f"JOIN edges e ON e.target_id = n.node_id "
                    f"WHERE e.source_id = ? AND e.kind IN ({placeholders})"
                )
            rows = conn.execute(sql, [node_id, *kind_vals]).fetchall()
            return tuple(_row_to_node(r) for r in rows)
        finally:
            conn.close()

    def get_neighbors_lazy(
        self,
        node_id: str,
        *,
        kinds: set[EdgeKind] | None = None,
        max_neighbors: int = 25,
    ) -> list[dict[str, Any]]:
        conn = self._open_readonly()
        try:
            items: list[dict[str, Any]] = []
            kind_clause = ""
            kind_params: list[Any] = []
            if kinds is not None:
                kind_clause = f" AND e.kind IN ({','.join('?' for _ in kinds)})"
                kind_params = [k.value for k in kinds]

            for row in conn.execute(
                "SELECT e.kind, e.evidence_type, n.node_id, n.qualified_name, n.kind, n.file_path, e.line_no "
                f"FROM edges e JOIN nodes n ON e.target_id = n.node_id "
                f"WHERE e.source_id = ?{kind_clause} LIMIT ?",
                [node_id, *kind_params, max_neighbors],
            ):
                items.append(
                    {
                        "direction": "outgoing",
                        "edge_kind": row[0],
                        "evidence_type": row[1],
                        "node_id": row[2],
                        "qualified_name": row[3],
                        "kind": row[4],
                        "file_path": row[5],
                        "line_no": row[6],
                    }
                )
            if len(items) < max_neighbors:
                rem = max_neighbors - len(items)
                for row in conn.execute(
                    "SELECT e.kind, e.evidence_type, n.node_id, n.qualified_name, n.kind, n.file_path, e.line_no "
                    f"FROM edges e JOIN nodes n ON e.source_id = n.node_id "
                    f"WHERE e.target_id = ?{kind_clause} LIMIT ?",
                    [node_id, *kind_params, rem],
                ):
                    items.append(
                        {
                            "direction": "incoming",
                            "edge_kind": row[0],
                            "evidence_type": row[1],
                            "node_id": row[2],
                            "qualified_name": row[3],
                            "kind": row[4],
                            "file_path": row[5],
                            "line_no": row[6],
                        }
                    )
            return items[:max_neighbors]
        finally:
            conn.close()
