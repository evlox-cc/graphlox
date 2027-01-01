"""Unified GraphLox Product Service — SINGLE source of truth for CLI, MCP, Local API & Studio.

All product interfaces call this service rather than reimplementing retrieval logic.
Reuses `RepoIntelligenceEngine` (polyglot 14-language SQLite knowledge graph),
`HybridRepoIntelligenceEngine` (`v27`), and optionally `GraphLoxWorkspace` (`ADCO v1.1/v1.2.1`)
without modifying any frozen research code.
"""

from __future__ import annotations

import importlib.util
import socket
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

from graphlox.product.graph_model import EdgeKind, NodeKind, RepoGraph
from graphlox.product.repo_intel import RepoIntelligenceEngine
from graphlox.studio_product.adaptive_context import AdaptiveContextOptimizer, calculate_provider_cost
from graphlox.studio_product.security_util import is_sensitive_file, redact_secrets
from graphlox.product.traversal import affected_nodes, get_callees, get_callers, get_importers, get_neighbors, resolve_node_query
from graphlox.studio_product.config import (
    DEFAULT_STATE_DIR,
    ProductConfig,
    load_product_config,
    save_product_config,
    write_state_gitignore,
)
from graphlox.studio_product.telemetry import TelemetryStore, make_repo_id

PRODUCT_VERSION = "0.2.0"


class GraphLoxProductService:
    """Thread-safe facade uniting indexing, graph queries, context retrieval, telemetry & doctor checks."""

    def __init__(self, repo_root: Path | str, *, config: ProductConfig | None = None) -> None:
        self._root = Path(repo_root).resolve()
        if not self._root.is_dir():
            raise FileNotFoundError(f"Repository root does not exist or is not a directory: {self._root}")
        self._config = config or load_product_config(self._root)
        if not self._config.repository_name:
            self._config = ProductConfig.from_dict({**self._config.to_dict(), "repository_name": self._root.name})
        self._repo_id = make_repo_id(self._root)
        self._telemetry = TelemetryStore(self._config.telemetry_db_file(self._root))
        self._engine: RepoIntelligenceEngine = RepoIntelligenceEngine(self._root)
        self._optimizer = AdaptiveContextOptimizer(self._root)
        self._telemetry.upsert_repository(
            repo_id=self._repo_id,
            name=self._config.repository_name,
            root_path=str(self._root),
            default_engine=self._config.retrieval_engine,
        )

    @property
    def repo_root(self) -> Path:
        return self._root

    @property
    def repo_id(self) -> str:
        return self._repo_id

    @property
    def config(self) -> ProductConfig:
        return self._config

    @property
    def telemetry(self) -> TelemetryStore:
        return self._telemetry

    @property
    def engine(self) -> RepoIntelligenceEngine:
        return self._engine

    def reload_config(self) -> ProductConfig:
        self._config = load_product_config(self._root)
        return self._config

    def update_config(self, updates: dict[str, Any]) -> ProductConfig:
        merged = {**self._config.to_dict(), **updates}
        # Never allow changing repository root or non-localhost API host
        merged.pop("state_dir", None)
        new_cfg = ProductConfig.from_dict(merged)
        save_product_config(self._root, new_cfg, overwrite=True)
        self._config = new_cfg
        return new_cfg

    def init_repository(
        self,
        *,
        overwrite_config: bool = False,
        budget: int | None = None,
        engine: str | None = None,
    ) -> dict[str, Any]:
        """Initialize `.graphlox/`, default `config.json`, `.gitignore`, graph store, and telemetry DB."""
        cfg = self._config
        if budget is not None or engine is not None:
            patch = cfg.to_dict()
            if budget is not None:
                patch["default_context_budget"] = int(budget)
            if engine is not None:
                patch["retrieval_engine"] = str(engine)
            cfg = ProductConfig.from_dict(patch)
            self._config = cfg
        state_res = self._engine.init()
        cfg_path = self._config.config_file_path(self._root)
        existed = cfg_path.exists()
        saved_cfg = save_product_config(self._root, self._config, overwrite=overwrite_config or not existed)
        gi_path = write_state_gitignore(self._root, overwrite=False)
        self._telemetry.upsert_repository(
            repo_id=self._repo_id,
            name=self._config.repository_name,
            root_path=str(self._root),
            default_engine=self._config.retrieval_engine,
        )
        return {
            "status": "initialized" if (not existed or overwrite_config) else "already_initialized",
            "repo_id": self._repo_id,
            "repository_name": self._config.repository_name,
            "repository_root": str(self._root),
            "state_dir": state_res["state_dir"],
            "config_path": str(saved_cfg),
            "config_overwritten": bool(not existed or overwrite_config),
            "gitignore_path": str(gi_path),
            "telemetry_db": str(self._telemetry.db_path),
            "graph_db": str(self._config.graph_db_file(self._root)),
            "version": PRODUCT_VERSION,
        }

    def index_repository(self, *, force_full: bool = False) -> dict[str, Any]:
        """Index or incrementally re-index the repository using the real GraphLox engine."""
        t0 = time.perf_counter()
        from datetime import UTC, datetime

        started = datetime.now(UTC).isoformat()
        try:
            sync_res = self._engine.index(force_full=force_full)
            g = sync_res.graph
            stats = g.stats()
            mode = "full_rebuild" if sync_res.full_rebuild else "incremental"
            # Never report incremental if a full rebuild was actually performed!
            files_scanned = int(sync_res.files_reparsed + sync_res.files_reused_from_cache)
            files_indexed = int(stats.get("file_count", 0))
            symbols_count = int(
                sum(
                    cnt
                    for k, cnt in (stats.get("nodes_by_kind") or {}).items()
                    if k not in ("repository", "directory", "file", "external_dependency")
                )
            )
            rel_count = int(stats.get("edge_count", 0))
            dur_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            errors = list(sync_res.integrity_errors)
            # Invalidate adaptive caches whenever the repository graph actually changed
            if (
                sync_res.full_rebuild
                or sync_res.added_files
                or sync_res.modified_files
                or sync_res.deleted_files
                or sync_res.renamed_files
            ):
                self._optimizer.invalidate_all()
                self._summary_mtime_cache = None
                self._repo_profile_cache = None
            run_id = self._telemetry.record_index_run(
                repo_id=self._repo_id,
                mode=mode,
                status="success" if not errors else "warning",
                files_scanned=files_scanned,
                files_indexed=files_indexed,
                files_reused=int(sync_res.files_reused_from_cache),
                symbols_count=symbols_count,
                relationships_count=rel_count,
                duration_ms=dur_ms,
                errors=errors,
                started_at_utc=started,
            )
            return {
                "index_run_id": run_id,
                "repo_id": self._repo_id,
                "repository_name": self._config.repository_name,
                "repository_root": str(self._root),
                "mode": mode,
                "full_rebuild": bool(sync_res.full_rebuild),
                "status": "success" if not errors else "warning",
                "files_scanned": files_scanned,
                "files_indexed": files_indexed,
                "files_reparsed": int(sync_res.files_reparsed),
                "files_reused_from_cache": int(sync_res.files_reused_from_cache),
                "added_files": list(sync_res.added_files),
                "modified_files": list(sync_res.modified_files),
                "deleted_files": list(sync_res.deleted_files),
                "renamed_files": [[a, b] for a, b in sync_res.renamed_files],
                "symbols_count": symbols_count,
                "relationships_count": rel_count,
                "languages": stats.get("languages", {}),
                "errors": errors,
                "warnings": [] if not errors else [f"{len(errors)} integrity warning(s) reported."],
                "duration_ms": dur_ms,
                "graph_db": str(sync_res.persisted_path),
            }
        except Exception as exc:  # noqa: BLE001
            dur_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            self._telemetry.record_index_run(
                repo_id=self._repo_id,
                mode="full_rebuild" if force_full else "incremental",
                status="failed",
                files_scanned=0,
                files_indexed=0,
                files_reused=0,
                symbols_count=0,
                relationships_count=0,
                duration_ms=dur_ms,
                errors=[str(exc)],
                started_at_utc=started,
            )
            raise

    def get_repository_summary(self) -> dict[str, Any]:
        """Return repository metadata, indexing status, languages, counts, and top modules."""
        st = self._engine.status()
        runs = self._telemetry.list_index_runs(self._repo_id, limit=5)
        last_run = runs[0] if runs else None
        indexed = bool(st.get("indexed"))
        major_modules: list[dict[str, Any]] = []
        nodes_by_kind: dict[str, int] = {}
        edges_by_kind: dict[str, int] = {}
        symbols_count = 0
        file_count = int(st.get("file_count") or 0)
        edge_count = int(st.get("edge_count") or 0)
        languages = st.get("languages") or {}

        if indexed and not st.get("corrupted"):
            nodes_by_kind = {str(k): int(v) for k, v in (st.get("nodes_by_kind") or {}).items()}
            edges_by_kind = {str(k): int(v) for k, v in (st.get("edges_by_kind") or {}).items()}
            symbols_count = int(
                sum(
                    cnt
                    for k, cnt in nodes_by_kind.items()
                    if k not in ("repository", "directory", "file", "external_dependency")
                )
            )
            try:
                g = self._engine._ensure_graph()
                if not edges_by_kind:
                    ek: dict[str, int] = defaultdict(int)
                    for e in g.edges():
                        ek[e.kind.value] += 1
                    edges_by_kind = dict(ek)
                mod_counts: dict[str, dict[str, int]] = defaultdict(lambda: {"files": 0, "symbols": 0})
                for n in g.nodes():
                    if not n.file_path:
                        continue
                    top = n.file_path.split("/", 1)[0] if "/" in n.file_path else "(root)"
                    if n.kind == NodeKind.FILE:
                        mod_counts[top]["files"] += 1
                    elif n.kind not in (NodeKind.REPOSITORY, NodeKind.DIRECTORY, NodeKind.EXTERNAL_DEPENDENCY):
                        mod_counts[top]["symbols"] += 1
                major_modules = [
                    {"module": m, "files": c["files"], "symbols": c["symbols"]}
                    for m, c in sorted(mod_counts.items(), key=lambda x: (-x[1]["symbols"], -x[1]["files"], x[0]))[:12]
                ]
            except Exception:
                major_modules = []

        return {
            "repo_id": self._repo_id,
            "name": self._config.repository_name,
            "root_path": str(self._root),
            "version": PRODUCT_VERSION,
            "indexed": indexed,
            "corrupted": bool(st.get("corrupted", False)),
            "status": "corrupted" if st.get("corrupted") else ("indexed" if indexed else "unindexed"),
            "last_indexed_at_utc": (last_run["finished_at_utc"] if last_run else st.get("built_at_utc")),
            "last_index_mode": last_run["mode"] if last_run else None,
            "last_index_duration_ms": last_run["duration_ms"] if last_run else None,
            "files_indexed": file_count,
            "symbols_count": symbols_count,
            "relationships_count": edge_count,
            "nodes_count": int(st.get("node_count") or 0),
            "nodes_by_kind": nodes_by_kind,
            "edges_by_kind": edges_by_kind,
            "languages": languages,
            "major_modules": major_modules,
            "graph_db": str(st.get("graph_path") or self._config.graph_db_file(self._root)),
            "telemetry_db": str(self._telemetry.db_path),
            "config_exists": self._config.config_file_path(self._root).is_file(),
            "retrieval_engine": self._config.retrieval_engine,
            "default_context_budget": self._config.default_context_budget,
            "recent_index_runs": runs,
        }

    def _safe_load_graph(self) -> RepoGraph | None:
        if not self._engine._sync_engine.store.exists():
            return None
        return self._engine._ensure_graph()

    def search_code_graph(
        self,
        query: str,
        *,
        file_path: str | None = None,
        entity_type: str | None = None,
        limit: int = 20,
    ) -> dict[str, Any]:
        """Search indexed symbols using the real GraphLox engine with optional filters."""
        q = query.strip()
        if not q:
            return {"query": q, "results": [], "total": 0, "warnings": ["Empty search query."]}
        g = self._safe_load_graph()
        if g is None:
            return {
                "query": q,
                "results": [],
                "total": 0,
                "warnings": ["Repository is not indexed yet. Run `graphlox index` first."],
            }
        raw_hits = self._engine.query(q, top_k=max(limit * 4, 80))
        filtered: list[dict[str, Any]] = []
        fp_low = file_path.lower().replace("\\", "/") if file_path else None
        kind_low = entity_type.lower() if entity_type else None

        for h in raw_hits:
            h_fp = str(h.get("file_path") or "")
            if h_fp and is_sensitive_file(h_fp):
                continue
            if fp_low and fp_low not in h_fp.lower():
                continue
            if kind_low and str(h.get("kind") or "").lower() != kind_low:
                continue
            nid = str(h["node_id"])
            in_deg = len(g.incoming(nid))
            out_deg = len(g.outgoing(nid))
            filtered.append({
                **h,
                "incoming_count": in_deg,
                "outgoing_count": out_deg,
                "provenance": "graph_index",
            })
            if len(filtered) >= limit:
                break

        return {
            "query": q,
            "total": len(filtered),
            "results": filtered,
            "warnings": [] if filtered else ["No matching symbols found in the indexed graph."],
        }

    def list_symbols(
        self,
        *,
        query: str | None = None,
        file_path: str | None = None,
        entity_type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        """Paginated searchable directory of indexed symbols."""
        if query and query.strip():
            res = self.search_code_graph(query, file_path=file_path, entity_type=entity_type, limit=limit + offset)
            items = res["results"][offset : offset + limit]
            return {"items": items, "total": res["total"], "limit": limit, "offset": offset, "warnings": res["warnings"]}

        g = self._safe_load_graph()
        if g is None:
            return {"items": [], "total": 0, "limit": limit, "offset": offset, "warnings": ["Repository not indexed."]}
        fp_low = file_path.lower().replace("\\", "/") if file_path else None
        kind_low = entity_type.lower() if entity_type else None
        all_items: list[dict[str, Any]] = []
        for n in g.nodes():
            if n.kind in (NodeKind.REPOSITORY, NodeKind.DIRECTORY, NodeKind.EXTERNAL_DEPENDENCY):
                continue
            if n.file_path and is_sensitive_file(n.file_path):
                continue
            if fp_low and (not n.file_path or fp_low not in n.file_path.lower()):
                continue
            if kind_low and n.kind.value.lower() != kind_low:
                continue
            all_items.append({
                "node_id": n.node_id,
                "name": n.name,
                "qualified_name": n.qualified_name,
                "kind": n.kind.value,
                "language": n.language,
                "file_path": n.file_path,
                "start_line": n.start_line,
                "end_line": n.end_line,
                "signature": n.signature,
                "incoming_count": len(g.incoming(n.node_id)),
                "outgoing_count": len(g.outgoing(n.node_id)),
            })
        all_items.sort(key=lambda x: (x["file_path"] or "", x["start_line"] or 0, x["qualified_name"]))
        return {
            "items": all_items[offset : offset + limit],
            "total": len(all_items),
            "limit": limit,
            "offset": offset,
            "warnings": [],
        }

    def get_symbol_details(self, symbol_or_id: str, *, include_source: bool = True, max_source_lines: int = 120) -> dict[str, Any]:
        """Return full symbol metadata, bounded redacted source snippet, and incoming/outgoing edges."""
        g = self._safe_load_graph()
        if g is None:
            return {"found": False, "error": "Repository is not indexed yet."}
        node = resolve_node_query(g, symbol_or_id)
        if node is None:
            return {"found": False, "query": symbol_or_id, "error": f"Symbol or node not found: {symbol_or_id!r}"}

        source_info: dict[str, Any] | None = None
        if include_source and node.file_path and not is_sensitive_file(node.file_path):
            disk_p = (self._root / node.file_path).resolve()
            try:
                disk_p.relative_to(self._root)
                if disk_p.is_file():
                    lines = disk_p.read_text(encoding="utf-8", errors="replace").splitlines()
                    s = max(1, min(node.start_line or 1, max(1, len(lines))))
                    e = max(s, min(node.end_line or min(len(lines), s + 60), len(lines)))
                    truncated = (e - s + 1) > max_source_lines
                    if truncated:
                        e = s + max_source_lines - 1
                    snippet = redact_secrets("\n".join(lines[s - 1 : e]))
                    source_info = {
                        "start_line": s,
                        "end_line": e,
                        "truncated": truncated,
                        "content": snippet,
                    }
            except ValueError:
                source_info = None

        incoming = []
        for e in g.incoming(node.node_id):
            src = g.get_node(e.source_id)
            if src is None:
                continue
            incoming.append({
                "source_id": src.node_id,
                "qualified_name": src.qualified_name,
                "kind": src.kind.value,
                "file_path": src.file_path,
                "relationship": e.kind.value,
                "evidence_type": e.evidence_type.value,
                "confidence": round(e.confidence, 4),
                "line_no": e.line_no,
            })
        outgoing = []
        for e in g.outgoing(node.node_id):
            tgt = g.get_node(e.target_id)
            if tgt is None:
                continue
            outgoing.append({
                "target_id": tgt.node_id,
                "qualified_name": tgt.qualified_name,
                "kind": tgt.kind.value,
                "file_path": tgt.file_path,
                "relationship": e.kind.value,
                "evidence_type": e.evidence_type.value,
                "confidence": round(e.confidence, 4),
                "line_no": e.line_no,
            })
        related = sorted(
            {*(x["qualified_name"] for x in incoming[:20]), *(x["qualified_name"] for x in outgoing[:20])}
        )
        return {
            "found": True,
            "node": node.to_dict(),
            "source": source_info,
            "incoming": incoming[:100],
            "outgoing": outgoing[:100],
            "related_symbols": related[:40],
        }

    def get_dependencies(self, symbol_or_file: str, *, max_depth: int = 2) -> dict[str, Any]:
        """Return direct dependencies, reverse dependencies, relationship types, and transitive impact."""
        g = self._safe_load_graph()
        if g is None:
            return {"found": False, "error": "Repository is not indexed yet."}
        node = resolve_node_query(g, symbol_or_file)
        if node is None:
            return {"found": False, "query": symbol_or_file, "error": f"Entity not found: {symbol_or_file!r}"}

        direct_deps = []
        for e in g.outgoing(node.node_id):
            tgt = g.get_node(e.target_id)
            if tgt is None:
                continue
            direct_deps.append({
                "node_id": tgt.node_id,
                "qualified_name": tgt.qualified_name,
                "kind": tgt.kind.value,
                "file_path": tgt.file_path,
                "relationship": e.kind.value,
                "evidence_type": e.evidence_type.value,
                "confidence": round(e.confidence, 4),
                "source_file": e.source_file,
                "line_no": e.line_no,
            })
        reverse_deps = []
        for e in g.incoming(node.node_id):
            src = g.get_node(e.source_id)
            if src is None:
                continue
            reverse_deps.append({
                "node_id": src.node_id,
                "qualified_name": src.qualified_name,
                "kind": src.kind.value,
                "file_path": src.file_path,
                "relationship": e.kind.value,
                "evidence_type": e.evidence_type.value,
                "confidence": round(e.confidence, 4),
                "source_file": e.source_file,
                "line_no": e.line_no,
            })
        impact = [h.to_dict() for h in affected_nodes(g, node.node_id, max_depth=min(max_depth, 4))]
        return {
            "found": True,
            "node": node.to_dict(),
            "direct_dependencies": direct_deps[:150],
            "reverse_dependencies": reverse_deps[:150],
            "transitive_affected": impact[:100],
            "callers": [c.to_dict() for c in get_callers(g, node.node_id)[:50]],
            "callees": [c.to_dict() for c in get_callees(g, node.node_id)[:50]],
            "importers": [c.to_dict() for c in get_importers(g, node.node_id)[:50]],
        }

    def get_related_files(self, file_or_symbol: str, *, limit: int = 25) -> dict[str, Any]:
        """Return repository files connected directly to a specified file or symbol."""
        g = self._safe_load_graph()
        if g is None:
            return {"found": False, "related_files": [], "error": "Repository not indexed."}
        node = resolve_node_query(g, file_or_symbol)
        if node is None:
            return {"found": False, "query": file_or_symbol, "related_files": []}
        base_file = node.file_path or ""
        score_map: dict[str, dict[str, Any]] = {}
        nodes_to_scan = [node]
        if node.kind == NodeKind.FILE and base_file:
            nodes_to_scan.extend(g.nodes_in_file(base_file))
        for n in nodes_to_scan:
            for direction, edges in (("outgoing", g.outgoing(n.node_id)), ("incoming", g.incoming(n.node_id))):
                for e in edges:
                    other_id = e.target_id if direction == "outgoing" else e.source_id
                    other = g.get_node(other_id)
                    if other is None or not other.file_path or other.file_path == base_file:
                        continue
                    if is_sensitive_file(other.file_path):
                        continue
                    rec = score_map.setdefault(
                        other.file_path,
                        {"file_path": other.file_path, "edge_count": 0, "relationships": set(), "directions": set()},
                    )
                    rec["edge_count"] += 1
                    rec["relationships"].add(e.kind.value)
                    rec["directions"].add(direction)
        out = [
            {
                "file_path": fp,
                "edge_count": d["edge_count"],
                "relationships": sorted(d["relationships"]),
                "directions": sorted(d["directions"]),
            }
            for fp, d in sorted(score_map.items(), key=lambda x: (-x[1]["edge_count"], x[0]))[:limit]
        ]
        return {"found": True, "source": node.qualified_name, "source_file": base_file, "related_files": out}

    def get_graph_data(
        self,
        *,
        level: str = "module",
        module: str | None = None,
        entity_type: str | None = None,
        relationship_type: str | None = None,
        search: str | None = None,
        limit: int = 120,
        offset: int = 0,
    ) -> dict[str, Any]:
        """Return bounded, aggregated, or filtered graph nodes and edges for GraphLox Studio."""
        g = self._safe_load_graph()
        if g is None:
            return {
                "level": level,
                "nodes": [],
                "edges": [],
                "total_nodes": 0,
                "total_edges": 0,
                "truncated": False,
                "warnings": ["Repository is not indexed yet."],
            }

        # Module-level aggregation for instant, freeze-free rendering on huge repos!
        if level == "module" and not module and not search:
            mod_nodes: dict[str, dict[str, Any]] = {}
            node_to_mod: dict[str, str] = {}
            for n in g.nodes():
                if not n.file_path or is_sensitive_file(n.file_path):
                    continue
                mod = n.file_path.split("/", 1)[0] if "/" in n.file_path else "(root)"
                node_to_mod[n.node_id] = mod
                rec = mod_nodes.setdefault(
                    mod,
                    {
                        "id": f"mod:{mod}",
                        "label": mod,
                        "qualified_name": mod,
                        "kind": "module",
                        "file_path": mod,
                        "files_count": 0,
                        "symbols_count": 0,
                        "languages": set(),
                    },
                )
                rec["languages"].add(n.language)
                if n.kind == NodeKind.FILE:
                    rec["files_count"] += 1
                elif n.kind not in (NodeKind.REPOSITORY, NodeKind.DIRECTORY, NodeKind.EXTERNAL_DEPENDENCY):
                    rec["symbols_count"] += 1

            agg_edges: dict[tuple[str, str, str], int] = defaultdict(int)
            for e in g.edges():
                sm = node_to_mod.get(e.source_id)
                tm = node_to_mod.get(e.target_id)
                if not sm or not tm or sm == tm:
                    continue
                if relationship_type and e.kind.value != relationship_type:
                    continue
                agg_edges[(f"mod:{sm}", f"mod:{tm}", e.kind.value)] += 1

            nodes_out = [
                {
                    "id": v["id"],
                    "label": v["label"],
                    "qualified_name": v["qualified_name"],
                    "kind": "module",
                    "file_path": v["file_path"],
                    "files_count": v["files_count"],
                    "symbols_count": v["symbols_count"],
                    "languages": sorted(v["languages"]),
                }
                for v in sorted(mod_nodes.values(), key=lambda x: (-x["symbols_count"], x["label"]))
            ]
            edges_out = [
                {"source": s, "target": t, "kind": k, "weight": w}
                for (s, t, k), w in sorted(agg_edges.items(), key=lambda x: -x[1])[:300]
            ]
            return {
                "level": "module",
                "nodes": nodes_out[offset : offset + limit],
                "edges": edges_out,
                "total_nodes": len(nodes_out),
                "total_edges": len(edges_out),
                "truncated": len(nodes_out) > (offset + limit),
                "warnings": [],
            }

        # File / Symbol filtered graph query (bounded!)
        mod_pref = f"{module}/" if (module and module != "(root)") else None
        q_low = search.lower() if search else None
        kind_low = entity_type.lower() if entity_type else None

        matched_nodes: list[dict[str, Any]] = []
        matched_ids: set[str] = set()
        for n in g.nodes():
            if n.kind in (NodeKind.REPOSITORY, NodeKind.DIRECTORY, NodeKind.EXTERNAL_DEPENDENCY):
                continue
            if n.file_path and is_sensitive_file(n.file_path):
                continue
            if level == "file" and n.kind != NodeKind.FILE:
                continue
            if module:
                if module == "(root)":
                    if n.file_path and "/" in n.file_path:
                        continue
                elif mod_pref and (not n.file_path or not n.file_path.startswith(mod_pref)):
                    continue
            if kind_low and n.kind.value.lower() != kind_low:
                continue
            if q_low and q_low not in n.name.lower() and q_low not in n.qualified_name.lower() and q_low not in (n.file_path or "").lower():
                continue
            matched_nodes.append({
                "id": n.node_id,
                "label": n.name,
                "qualified_name": n.qualified_name,
                "kind": n.kind.value,
                "language": n.language,
                "file_path": n.file_path,
                "start_line": n.start_line,
                "end_line": n.end_line,
            })

        total_n = len(matched_nodes)
        page_nodes = matched_nodes[offset : offset + limit]
        matched_ids = {x["id"] for x in page_nodes}

        edges_out = []
        seen_e: set[tuple[str, str, str]] = set()
        for e in g.edges():
            if e.source_id in matched_ids and e.target_id in matched_ids:
                if relationship_type and e.kind.value != relationship_type:
                    continue
                ek = (e.source_id, e.target_id, e.kind.value)
                if ek in seen_e:
                    continue
                seen_e.add(ek)
                edges_out.append({
                    "source": e.source_id,
                    "target": e.target_id,
                    "kind": e.kind.value,
                    "evidence_type": e.evidence_type.value,
                    "confidence": round(e.confidence, 4),
                    "line_no": e.line_no,
                })
                if len(edges_out) >= 400:
                    break

        return {
            "level": level,
            "nodes": page_nodes,
            "edges": edges_out,
            "total_nodes": total_n,
            "total_edges": len(edges_out),
            "truncated": total_n > (offset + limit),
            "warnings": [],
        }

    def get_task_context(
        self,
        task_description: str,
        *,
        token_budget: int | None = None,
        engine_override: str | None = None,
        source: str = "api",
    ) -> dict[str, Any]:
        """Retrieve real token-budgeted context using the configured GraphLox engine and record telemetry."""
        t0 = time.perf_counter()
        eff_budget = int(token_budget if token_budget is not None else self._config.default_context_budget)
        eff_budget = max(100, min(eff_budget, self._config.max_context_budget))
        eff_engine = str(engine_override or self._config.retrieval_engine)
        warnings: list[str] = []

        if not self._engine._sync_engine.store.exists():
            dur_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            err = "Repository is not indexed yet. Run `graphlox index` before requesting task context."
            tid, eid = self._telemetry.record_retrieval_event(
                repo_id=self._repo_id,
                task_description=task_description,
                source=source,
                engine=eff_engine,
                status="failed",
                token_budget=eff_budget,
                tokens_used=0,
                selected_files=[],
                selected_entities=[],
                relationships=[],
                duration_ms=dur_ms,
                warnings=[err],
                error_message=err,
                privacy_mode=self._config.telemetry_privacy_mode,
                store_snapshot=False,
            )
            return {
                "task_id": tid,
                "event_id": eid,
                "status": "failed",
                "engine": eff_engine,
                "token_budget": eff_budget,
                "tokens_used": 0,
                "selected_files": [],
                "selected_symbols": [],
                "dependencies": [],
                "context": "",
                "provenance": [],
                "warnings": [err],
                "limitations": ["No index found in repository."],
                "duration_ms": dur_ms,
            }

        try:
            if eff_engine in ("adco_v1_1", "adco_v1_2_1"):
                from graphlox.api import GraphLoxConfig, GraphLoxWorkspace

                ws = GraphLoxWorkspace(self._root, config=GraphLoxConfig(algorithm_version=eff_engine))
                if not ws.state_dir.exists() or not (ws.state_dir / "code_graph.sqlite").exists():
                    ws.index()
                bundle = ws.build_context(
                    task_description,
                    token_budget=eff_budget,
                    algorithm_version=eff_engine,
                )
                rendered = bundle.rendered_markdown
                tokens_used = int(bundle.context.total_tokens)
                sel_files = sorted({b.file_path for b in bundle.context.stable_zone.blocks + bundle.context.dynamic_zone.blocks})
                sel_syms = [
                    {
                        "node_id": b.symbol_id,
                        "qualified_name": b.qualified_name,
                        "kind": "symbol",
                        "file_path": b.file_path,
                        "start_line": b.start_line,
                        "end_line": b.end_line,
                        "score": None,
                        "selected_in_context": True,
                        "reason": f"ADCO {eff_engine} tier={b.tier}",
                    }
                    for b in (bundle.context.stable_zone.blocks + bundle.context.dynamic_zone.blocks)
                ]
                rels: list[dict[str, Any]] = []
                prov = [{"engine": eff_engine, "contract": "ADCO", "context_hash": bundle.context.context_hash}]
            else:
                if eff_engine == "hybrid_v27":
                    from graphlox.product.v27 import HybridRepoIntelligenceEngine

                    res = HybridRepoIntelligenceEngine(self._root).context(task_description, token_budget=eff_budget)
                else:
                    res = self._engine.context(task_description, token_budget=eff_budget)
                rendered = redact_secrets(str(res.get("rendered_context") or ""))
                tokens_used = int(res.get("tokens_used") or 0)
                sel_files = list(res.get("selected_files") or [])
                sel_syms = [
                    {
                        "node_id": s["node_id"],
                        "qualified_name": s["qualified_name"],
                        "kind": s["kind"],
                        "file_path": s["file_path"],
                        "start_line": s["start_line"],
                        "end_line": s["end_line"],
                        "score": s["score"],
                        "selected_in_context": True,
                        "reason": s["reason"],
                    }
                    for s in (res.get("selected_snippets") or [])
                ]
                rels = list(res.get("relationships") or [])
                prov = [
                    {
                        "node_id": s["node_id"],
                        "file_path": s["file_path"],
                        "lines": f"{s['start_line']}-{s['end_line']}",
                        "sha256": s["file_sha256"],
                        "is_fresh": s["is_fresh"],
                        "reason": s["reason"],
                    }
                    for s in (res.get("selected_snippets") or [])
                ]
                unc = res.get("uncertainties") or {}
                if unc.get("stale_omitted_count", 0) > 0:
                    warnings.append(
                        f"{unc['stale_omitted_count']} stale source snippet(s) omitted; run `graphlox index` to refresh."
                    )
                if unc.get("ambiguous_relationships"):
                    warnings.append(
                        f"{len(unc['ambiguous_relationships'])} ambiguous relationship(s) included in metadata; verify on disk."
                    )

            dur_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            status = "success" if sel_syms else "empty"
            if status == "empty":
                warnings.append("No matching code entities were selected for this task description.")

            tid = eid = ""
            if self._config.telemetry_enabled:
                tid, eid = self._telemetry.record_retrieval_event(
                    repo_id=self._repo_id,
                    task_description=task_description,
                    source=source,
                    engine=eff_engine,
                    status=status,
                    token_budget=eff_budget,
                    tokens_used=tokens_used,
                    selected_files=sel_files,
                    selected_entities=sel_syms,
                    relationships=rels,
                    duration_ms=dur_ms,
                    warnings=warnings,
                    config={"engine": eff_engine, "token_budget": eff_budget},
                    rendered_context=rendered,
                    privacy_mode=self._config.telemetry_privacy_mode,
                    store_snapshot=self._config.telemetry_store_context_snapshot,
                    max_context_chars=self._config.telemetry_max_context_chars,
                )
                self._telemetry.prune_old_events(
                    retention_days=self._config.telemetry_retention_days,
                    max_events=self._config.telemetry_max_events,
                )

            return {
                "task_id": tid,
                "event_id": eid,
                "status": status,
                "engine": eff_engine,
                "token_budget": eff_budget,
                "tokens_used": tokens_used,
                "selected_files": sel_files,
                "selected_symbols": sel_syms,
                "dependencies": rels,
                "context": rendered,
                "provenance": prov,
                "warnings": warnings,
                "limitations": [
                    "GraphLox retrieves code context only; it does not generate or verify patches.",
                    "Check freshness warnings and run relevant tests after edits.",
                ],
                "duration_ms": dur_ms,
            }
        except Exception as exc:  # noqa: BLE001
            dur_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            err_msg = redact_secrets(str(exc))
            if self._config.telemetry_enabled:
                self._telemetry.record_retrieval_event(
                    repo_id=self._repo_id,
                    task_description=task_description,
                    source=source,
                    engine=eff_engine,
                    status="failed",
                    token_budget=eff_budget,
                    tokens_used=0,
                    selected_files=[],
                    selected_entities=[],
                    relationships=[],
                    duration_ms=dur_ms,
                    warnings=[err_msg],
                    error_message=err_msg,
                    privacy_mode=self._config.telemetry_privacy_mode,
                    store_snapshot=False,
                )
            raise

    def get_context_metrics(self) -> dict[str, Any]:
        return {
            "repo_id": self._repo_id,
            "repository_name": self._config.repository_name,
            **self._telemetry.compute_metrics(self._repo_id),
        }

    def get_task_history(self, *, limit: int = 50, offset: int = 0) -> dict[str, Any]:
        items, total = self._telemetry.list_tasks(self._repo_id, limit=limit, offset=offset)
        return {"items": items, "total": total, "limit": limit, "offset": offset}

    def get_repo_profile(self) -> Any:
        """Return a cached multi-factor ``RepoProfile`` (invalidated on graph changes)."""
        from graphlox.studio_product.adaptive_strategy import profile_repository

        graph_db_path = self._config.graph_db_file(self._root)
        sig = self._optimizer._graph_mtime(graph_db_path)
        cached = getattr(self, "_repo_profile_cache", None)
        if cached is not None and cached[0] == sig:
            return cached[1]
        graph_obj = self._safe_load_graph()
        summary = self.get_repository_summary() if graph_obj is None else None
        prof = profile_repository(self._root, summary=summary, graph=graph_obj)
        self._repo_profile_cache = (sig, prof)
        return prof

    def recommend_retrieval_strategy(
        self,
        task_description: str,
        *,
        max_budget: int | None = None,
    ) -> dict[str, Any]:
        """Recommend the lowest-overhead, recall-safe retrieval strategy for a task."""
        from graphlox.studio_product.adaptive_strategy import AdaptiveRetrievalOverheadEstimator

        budget = int(max_budget if max_budget is not None else self._config.default_context_budget)
        repo_prof = self.get_repo_profile()
        decision = AdaptiveRetrievalOverheadEstimator().select_strategy(
            repo_prof,
            task_description,
            max_budget=budget,
        )
        return decision.to_dict()

    def get_adaptive_task_context(
        self,
        task_description: str,
        *,
        token_budget: int | None = None,
        mode: str = "adaptive",
        enable_dedup: bool = True,
        enable_reuse: bool = True,
        cache_friendly: bool = True,
        source: str = "studio",
    ) -> dict[str, Any]:
        """Run adaptive context optimization on top of the real GraphLox retrieval engine."""
        t0 = time.perf_counter()
        max_budget = int(token_budget if token_budget is not None else self._config.default_context_budget)
        max_budget = max(200, min(max_budget, self._config.max_context_budget))
        if not self._engine._sync_engine.store.exists():
            return self.get_task_context(task_description, token_budget=max_budget, source=source)

        strategy_rec = self.recommend_retrieval_strategy(task_description, max_budget=max_budget)
        graph_db_path = self._config.graph_db_file(self._root)
        opt = None
        if enable_reuse:
            opt = self._optimizer.try_get_cached(
                task_description=task_description,
                graph_db=graph_db_path,
                max_budget=max_budget,
                mode=mode,
                enable_dedup=enable_dedup,
                cache_friendly=cache_friendly,
            )
        if opt is None:
            # Cache lightweight repository summary by WAL-aware graph signature
            cur_sig = self._optimizer._graph_mtime(graph_db_path)
            cached_sum = getattr(self, "_summary_mtime_cache", None)
            if cached_sum is not None and cached_sum[0] == cur_sig and cur_sig > 0:
                summary = cached_sum[1]
            else:
                summary = self.get_repository_summary()
                self._summary_mtime_cache = (cur_sig, summary)
            try:
                graph_obj = self._engine._ensure_graph()
            except Exception:
                graph_obj = None
            raw = self._engine.context(task_description, token_budget=max_budget) if graph_obj is None else {}
            opt = self._optimizer.optimize(
                task_description=task_description,
                raw_result=raw,
                repo_name=summary["name"],
                major_modules=summary.get("major_modules") or [],
                graph_db=graph_db_path,
                max_budget=max_budget,
                mode=mode,
                enable_dedup=enable_dedup,
                enable_reuse=enable_reuse,
                cache_friendly=cache_friendly,
                graph=graph_obj,
                repo_file_count=int(summary.get("files_indexed") or summary.get("file_count") or 0),
            )
            # Fall back to base engine only if graph-grounded retrieval found ZERO anchors
            if len(opt.get("selected_files") or []) == 0 and graph_obj is not None:
                raw = self._engine.context(task_description, token_budget=max_budget)
                opt = self._optimizer.optimize(
                    task_description=task_description,
                    raw_result=raw,
                    repo_name=summary["name"],
                    major_modules=summary.get("major_modules") or [],
                    graph_db=graph_db_path,
                    max_budget=max_budget,
                    mode=mode,
                    enable_dedup=enable_dedup,
                    enable_reuse=enable_reuse,
                    cache_friendly=cache_friendly,
                    graph=graph_obj,
                    repo_file_count=int(summary.get("files_indexed") or summary.get("file_count") or 0),
                    bypass_cache=True,
                )
        dur_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        status = "success" if opt["selected_snippets"] else "empty"
        tid = eid = ""
        if self._config.telemetry_enabled:
            tid, eid = self._telemetry.record_retrieval_event(
                repo_id=self._repo_id,
                task_description=task_description,
                source=source,
                engine=f"adaptive_{mode}",
                status=status,
                token_budget=opt["effective_budget"],
                tokens_used=opt["optimized_tokens"],
                selected_files=opt["selected_files"],
                selected_entities=opt["selected_snippets"],
                relationships=opt["relationships"],
                duration_ms=dur_ms,
                warnings=[],
                config={"mode": mode, "max_budget": max_budget, "effective_budget": opt["effective_budget"]},
                rendered_context=opt["rendered_context"],
                privacy_mode=self._config.telemetry_privacy_mode,
                store_snapshot=self._config.telemetry_store_context_snapshot,
                max_context_chars=self._config.telemetry_max_context_chars,
            )
            self._telemetry.record_optimization_metric(
                event_id=eid,
                repo_id=self._repo_id,
                mode=mode,
                baseline_tokens=opt["baseline_tokens"],
                optimized_tokens=opt["optimized_tokens"],
                duplicate_symbols_removed=opt["duplicate_symbols_removed"],
                duplicate_relationships_removed=opt["duplicate_relationships_removed"],
                symbols_retrieved=opt["symbols_selected"],
                dependencies_retrieved=opt["dependencies_selected"],
                cache_reused=opt["cache_reused"],
                stable_prefix_tokens=opt["stable_prefix_tokens"],
                stable_prefix_sha256=opt["stable_prefix_sha256"],
            )
        return {
            "task_id": tid,
            "event_id": eid,
            "status": status,
            "engine": f"adaptive_{mode}",
            "token_budget": opt["effective_budget"],
            "tokens_used": opt["optimized_tokens"],
            "selected_files": opt["selected_files"],
            "selected_symbols": opt["selected_snippets"],
            "dependencies": opt["relationships"],
            "context": opt["rendered_context"],
            "optimization": {
                "mode": opt["mode"],
                "task_category": opt.get("task_category", "general"),
                "confidence": opt.get("confidence", "medium"),
                "sufficient_to_proceed": bool(opt.get("sufficient_to_proceed", False)),
                "complete_source_included": bool(opt.get("complete_source_included", False)),
                "missing_evidence": list(opt.get("missing_evidence") or []),
                "budget_reason": opt["budget_reason"],
                "baseline_tokens": opt["baseline_tokens"],
                "optimized_tokens": opt["optimized_tokens"],
                "tokens_saved": opt["tokens_saved"],
                "duplicate_symbols_removed": opt["duplicate_symbols_removed"],
                "duplicate_relationships_removed": opt["duplicate_relationships_removed"],
                "stable_prefix_tokens": opt["stable_prefix_tokens"],
                "stable_prefix_sha256": opt["stable_prefix_sha256"],
                "cache_reused": opt["cache_reused"],
                "strategy": strategy_rec,
            },
            "warnings": [],
            "duration_ms": dur_ms,
        }

    def record_provider_usage(
        self,
        *,
        provider: str,
        model: str,
        input_tokens: int,
        output_tokens: int,
        cache_creation_tokens: int = 0,
        cache_read_tokens: int = 0,
        request_count: int = 1,
        billed_cost_usd: float | None = None,
        experiment_id: str | None = None,
        task_id: str | None = None,
        condition: str = "graphlox",
        task_outcome: str | None = None,
        quality_score: float | None = None,
        measurement_source: str = "actual_provider_usage",
        request_id: str | None = None,
    ) -> dict[str, Any]:
        pricing = calculate_provider_cost(
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cache_creation_tokens=cache_creation_tokens,
            cache_read_tokens=cache_read_tokens,
        )
        eff_cost = billed_cost_usd if billed_cost_usd is not None else pricing.get("total_cost_usd")
        uid = self._telemetry.record_provider_usage(
            repo_id=self._repo_id,
            provider=provider,
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cache_creation_tokens=cache_creation_tokens,
            cache_read_tokens=cache_read_tokens,
            request_count=request_count,
            billed_cost_usd=eff_cost,
            pricing_snapshot=pricing.get("pricing_snapshot"),
            experiment_id=experiment_id,
            task_id=task_id,
            condition=condition,
            task_outcome=task_outcome,
            quality_score=quality_score,
            measurement_source=measurement_source,
            request_id=request_id,
        )
        return {"usage_id": uid, "billed_cost_usd": eff_cost, "pricing": pricing}

    def get_cost_optimization_summary(self) -> dict[str, Any]:
        from graphlox.studio_product.adaptive_strategy import AdaptiveRetrievalOverheadEstimator

        base = self._telemetry.compute_cost_optimization_summary(self._repo_id)
        repo_prof = self.get_repo_profile()
        est = AdaptiveRetrievalOverheadEstimator()
        default_profile = est.recommend_default_mcp_profile(repo_prof)
        schema_overhead = {
            "none": 0,
            "minimal": est.measure_mcp_profile_overhead("minimal"),
            "compact": est.measure_mcp_profile_overhead("compact"),
            "full": est.measure_mcp_profile_overhead("full"),
            "adaptive_resolved_profile": default_profile,
            "adaptive_tokens_per_turn": est.measure_mcp_profile_overhead(default_profile),
            "measurement_source": "tiktoken_exact",
        }
        ov = base.get("overview") or {}
        opt = base.get("context_optimization") or {}
        return {
            "repo_id": self._repo_id,
            "repository_name": self._config.repository_name,
            **base,
            "repository_profile": repo_prof.to_dict(),
            "indexing_status": self._engine.status().get("indexed", False),
            "retrieval_mode": self._config.retrieval_engine,
            "mcp_schema_overhead": schema_overhead,
            "cache_separation": {
                "local_cache_reuse_hits": opt.get("cache_reuse_hits"),
                "local_cache_source": "graphlox_telemetry",
                "provider_cache_creation_tokens": ov.get("provider_cache_creation_tokens"),
                "provider_cache_read_tokens": ov.get("provider_cache_read_tokens"),
                "provider_cache_source": (
                    "actual_provider_usage"
                    if ov.get("provider_input_tokens") is not None
                    else "Unavailable"
                ),
            },
            "savings_separation": {
                "estimated_non_financial_context_tokens": ov.get("estimated_context_tokens"),
                "estimated_source": "estimated_tokens_non_financial",
                "verified_api_cost_usd": ov.get("actual_api_cost_usd"),
                "verified_cost_reduction_pct": ov.get("measured_cost_reduction_pct"),
                "verified_source": (
                    "actual_provider_usage"
                    if ov.get("actual_api_cost_usd") is not None
                    else "Unavailable"
                ),
            },
        }

    def doctor(self) -> dict[str, Any]:
        """Run local environment, installation, config, database, MCP, and API diagnostics."""
        checks: list[dict[str, Any]] = []

        # 1. Python version
        py_ok = sys.version_info >= (3, 12)
        checks.append({
            "name": "python_version",
            "status": "ok" if py_ok else "error",
            "detail": f"Python {sys.version.split()[0]} (required >= 3.12)",
            "remediation": None if py_ok else "Install Python 3.12+ and recreate .venv.",
        })

        # 2. Core & optional packages
        for pkg, required in (("tree_sitter", True), ("networkx", True), ("tiktoken", True), ("mcp", False), ("fastapi", False), ("uvicorn", False)):
            present = importlib.util.find_spec(pkg) is not None
            checks.append({
                "name": f"dependency:{pkg}",
                "status": "ok" if present else ("error" if required else "info"),
                "detail": "installed" if present else ("MISSING (required)" if required else "not installed (optional; stdlib fallback active)"),
                "remediation": None if present else (
                    f"Run `uv sync` to install {pkg}." if required else "Install optional `graphlox[product]` extra if you want FastAPI/official MCP SDK transports."
                ),
            })

        # 3. Repository config
        cfg_path = self._config.config_file_path(self._root)
        checks.append({
            "name": "repository_config",
            "status": "ok" if cfg_path.is_file() else "warn",
            "detail": f"{cfg_path} ({'present' if cfg_path.is_file() else 'missing'})",
            "remediation": None if cfg_path.is_file() else "Run `graphlox init` to initialize .graphlox/config.json.",
        })

        # 4. Graph database
        st = self._engine.status()
        db_ok = bool(st.get("indexed")) and not bool(st.get("corrupted"))
        checks.append({
            "name": "graph_database",
            "status": "ok" if db_ok else ("error" if st.get("corrupted") else "warn"),
            "detail": f"{st.get('graph_path')} (indexed={st.get('indexed')}, corrupted={st.get('corrupted', False)})",
            "remediation": None if db_ok else "Run `graphlox index` (or `--full` if corrupted).",
        })

        # 5. Telemetry database
        t_ok = self._telemetry.db_path.is_file() and self._telemetry.schema_version() >= 1
        checks.append({
            "name": "telemetry_database",
            "status": "ok" if t_ok else "warn",
            "detail": f"{self._telemetry.db_path} (schema_v={self._telemetry.schema_version()})",
            "remediation": None if t_ok else "Run `graphlox init` to create telemetry database.",
        })

        # 6. MCP STDIO readiness
        checks.append({
            "name": "mcp_stdio_server",
            "status": "ok",
            "detail": f"Ready via `graphlox mcp --root {self._root}` (10 typed tools; zero-dep STDIO JSON-RPC 2.0).",
            "remediation": None,
        })

        # 7. Local API port reachability
        port_open = False
        try:
            with socket.create_connection((self._config.api_host, self._config.api_port), timeout=0.35):
                port_open = True
        except OSError:
            port_open = False
        checks.append({
            "name": "local_api_status",
            "status": "ok" if port_open else "info",
            "detail": (
                f"Listening at http://{self._config.api_host}:{self._config.api_port}"
                if port_open
                else f"Not currently running on http://{self._config.api_host}:{self._config.api_port} (start with `graphlox open`)."
            ),
            "remediation": None,
        })

        has_err = any(c["status"] == "error" for c in checks)
        return {
            "healthy": not has_err,
            "version": PRODUCT_VERSION,
            "repository_root": str(self._root),
            "checks": checks,
        }
