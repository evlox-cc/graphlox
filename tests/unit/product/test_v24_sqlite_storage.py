"""v2.4 Scalability & SQLite Storage Regression Tests.

Verifies:
1. Lossless SQLite round-trip (nodes, edges, multi-evidence records, metadata).
2. Lazy SQLite queries (status, get_node, neighbors, callers, callees, importers)
   matching in-memory RepoGraph without loading the full graph into RAM.
3. Legacy JSON -> SQLite backward compatibility and backup-preserving migration.
4. Corrupted SQLite recovery in status() and sync().
5. Concurrent WAL readers + warm no-op sync short-circuit.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from graphlox.product.graph_model import (
    EdgeEvidence,
    EdgeKind,
    EvidenceType,
    GraphEdge,
    GraphNode,
    NodeKind,
    RepoGraph,
    make_node_id,
)
from graphlox.product.repo_intel import RepoIntelligenceEngine
from graphlox.product.storage import RepoGraphStore


def _make_sample_repo(root: Path) -> None:
    (root / "pkg").mkdir(parents=True, exist_ok=True)
    (root / "pkg" / "__init__.py").write_text("from .core import process_order\n", encoding="utf-8")
    (root / "pkg" / "core.py").write_text(
        "def validate(x):\n    return x > 0\n\n"
        "def process_order(x):\n    return validate(x)\n",
        encoding="utf-8",
    )
    (root / "pkg" / "api.py").write_text(
        "from pkg.core import process_order\n\n"
        "def handle_request(x):\n    return process_order(x)\n",
        encoding="utf-8",
    )


def test_sqlite_lossless_roundtrip_and_compact_evidence(tmp_path: Path) -> None:
    g = RepoGraph(repo_root=str(tmp_path), file_hashes={"a.py": "h1", "b.py": "h2"})
    n1 = GraphNode(
        make_node_id("a.py", NodeKind.FUNCTION, "a.f"),
        NodeKind.FUNCTION,
        "f",
        "a.f",
        "python",
        "a.py",
        1,
        5,
        metadata=(("async", False),),
    )
    n2 = GraphNode(
        make_node_id("b.py", NodeKind.FUNCTION, "b.g"),
        NodeKind.FUNCTION,
        "g",
        "b.g",
        "python",
        "b.py",
        1,
        5,
    )
    g.add_node(n1)
    g.add_node(n2)
    # Single default evidence (encoded compactly as NULL in SQLite)
    g.add_edge(GraphEdge(n1.node_id, n2.node_id, EdgeKind.CALLS, EvidenceType.RESOLVED, 1.0, "a.py", 3))
    # Multi-evidence edge (encoded as compact JSON)
    g.add_edge(
        GraphEdge(
            n2.node_id,
            n1.node_id,
            EdgeKind.REFERENCES,
            EvidenceType.INFERRED,
            0.8,
            "b.py",
            2,
            evidence_records=(
                EdgeEvidence(EvidenceType.INFERRED, "b.py", 2, "ref1", 0.8),
                EdgeEvidence(EvidenceType.RESOLVED, "b.py", 4, "ref2", 0.95),
            ),
        )
    )

    store = RepoGraphStore(tmp_path, backend="sqlite")
    saved = store.save(g)
    assert saved.name == "repo_graph.sqlite"
    assert saved.is_file()

    loaded = store.load()
    assert loaded.validate_integrity() == []
    assert loaded.to_dict() == g.to_dict()


def test_lazy_sqlite_queries_do_not_load_full_graph(tmp_path: Path) -> None:
    _make_sample_repo(tmp_path)
    eng = RepoIntelligenceEngine(tmp_path)
    eng.index(force_full=True)

    # Fresh engine instance -> _graph is None; queries must use lazy SQLite path
    eng2 = RepoIntelligenceEngine(tmp_path)
    assert eng2._graph is None

    st = eng2.status()
    assert eng2._graph is None  # Did NOT load full graph!
    assert st["indexed"] is True
    assert st["corrupted"] is False
    assert st["integrity_ok"] is True
    assert st["storage_format"] == "sqlite-v1"
    assert st["file_count"] == 3

    node = eng2.get_node("process_order")
    assert eng2._graph is None
    assert node is not None
    assert node["name"] == "process_order"

    callers = eng2.callers("process_order")
    callees = eng2.callees("process_order")
    neighbors = eng2.get_neighbors("process_order")
    assert eng2._graph is None
    assert callers["found"] is True
    assert any(c["name"] == "handle_request" for c in callers["callers"])
    assert callees["found"] is True
    assert any(c["name"] == "validate" for c in callees["callees"])
    assert neighbors["found"] is True
    assert len(neighbors["neighbors"]) >= 2


def test_legacy_json_migration_and_backup(tmp_path: Path) -> None:
    _make_sample_repo(tmp_path)
    # Build graph and persist using legacy JSON backend
    eng = RepoIntelligenceEngine(tmp_path)
    res = eng.index(force_full=True)
    # Remove sqlite and save as legacy JSON only
    store_sql = RepoGraphStore(tmp_path, backend="sqlite")
    store_sql.sqlite_path.unlink()
    for suf in ("-wal", "-shm"):
        Path(f"{store_sql.sqlite_path}{suf}").unlink(missing_ok=True)
    RepoGraphStore(tmp_path, backend="json").save(res.graph)
    assert store_sql.json_path.is_file()
    assert not store_sql.sqlite_path.is_file()

    # Load seamlessly from legacy JSON
    loaded_from_json = store_sql.load()
    assert loaded_from_json.stats()["node_count"] == res.graph.stats()["node_count"]

    # Migrate JSON -> SQLite with backup
    migrated = store_sql.migrate_json_to_sqlite(keep_backup=True)
    assert migrated == store_sql.sqlite_path
    assert migrated.is_file()
    assert (store_sql.state_dir / "repo_graph.json.bak").is_file()
    assert not store_sql.json_path.is_file()
    assert store_sql.load().to_dict() == res.graph.to_dict()


def test_corrupted_sqlite_recovery_and_concurrent_readers(tmp_path: Path) -> None:
    _make_sample_repo(tmp_path)
    eng = RepoIntelligenceEngine(tmp_path)
    eng.index(force_full=True)

    # Warm no-op sync short-circuits with 0 reparsed files
    noop = eng.sync()
    assert noop.full_rebuild is False
    assert noop.files_reparsed == 0
    assert noop.files_reused_from_cache == 3

    # Concurrent WAL readers succeed cleanly
    def _reader(_: int) -> bool:
        e = RepoIntelligenceEngine(tmp_path)
        return e.status()["integrity_ok"] and e.get_node("process_order") is not None

    with ThreadPoolExecutor(max_workers=6) as pool:
        assert all(pool.map(_reader, range(12)))

    # Corrupt SQLite DB -> status() reports structured error; sync() recovers
    store = RepoGraphStore(tmp_path)
    store.sqlite_path.write_bytes(b"NOT_A_VALID_SQLITE_DATABASE_HEADER_0000")
    eng_bad = RepoIntelligenceEngine(tmp_path)
    st = eng_bad.status()
    assert st["corrupted"] is True
    assert st["integrity_ok"] is False

    rec = eng_bad.sync()
    assert rec.full_rebuild is True
    assert rec.integrity_errors == ()
    assert RepoIntelligenceEngine(tmp_path).status()["integrity_ok"] is True
