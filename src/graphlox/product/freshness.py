"""Index & Source Freshness Manager built on GraphLox's incremental indexer (v2.0.0-task-aware).

Reuses ``detect_repository_changes()`` and ``FileExtractionCache`` without introducing
a second redundant index. Detects modified, added, deleted, and renamed files via SHA-256
content hashes and provides explicit manual reconciliation.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from graphlox.graph.builder import build_code_graph
from graphlox.ingestion.incremental import (
    FileExtractionCache,
    IncrementalUpdateResult,
    RepositoryChangeSet,
    detect_repository_changes,
    incremental_update_graph,
)
from graphlox.ingestion.pipeline import extract_python_repository
from graphlox.models import CodeGraph


@dataclass(frozen=True, slots=True)
class FreshnessReport:
    """Point-in-time freshness audit comparing indexed SHA-256 hashes against live disk files."""

    is_fresh: bool
    added_files: tuple[str, ...]
    modified_files: tuple[str, ...]
    deleted_files: tuple[str, ...]
    renamed_files: tuple[tuple[str, str], ...]
    unchanged_count: int
    scan_errors: tuple[tuple[str, str], ...]

    @property
    def stale_files(self) -> tuple[str, ...]:
        return tuple(sorted(set(self.modified_files) | set(self.deleted_files)))

    def to_dict(self) -> dict[str, Any]:
        return {
            "is_fresh": self.is_fresh,
            "added_files": list(self.added_files),
            "modified_files": list(self.modified_files),
            "deleted_files": list(self.deleted_files),
            "renamed_files": [[a, b] for a, b in self.renamed_files],
            "unchanged_count": self.unchanged_count,
            "scan_errors": [[p, r] for p, r in self.scan_errors],
        }


class SourceFreshnessManager:
    """Tracks indexed repository freshness and performs incremental reconciliation."""

    def __init__(
        self,
        repo_root: Path | str,
        *,
        graph: CodeGraph | None = None,
        enable_oop_resolution: bool = True,
    ) -> None:
        self._root = Path(repo_root).resolve()
        self._enable_oop = enable_oop_resolution
        self._cache = FileExtractionCache()
        if graph is None:
            ext = extract_python_repository(
                self._root,
                extra_excluded_dirs=(".graphlox",),
                include_tier3_content=True,
            )
            for fr in ext.file_results:
                self._cache.put(fr, include_tier3_content=True)
            self._graph = build_code_graph(ext, enable_oop_resolution=enable_oop_resolution)
        else:
            self._graph = graph

    @property
    def repo_root(self) -> Path:
        return self._root

    @property
    def graph(self) -> CodeGraph:
        return self._graph

    def check_freshness(self) -> FreshnessReport:
        """Compare indexed ``SourceFile.content_hash`` values against current repository files."""
        prev_map = {sf.relative_path: sf for sf in self._graph.source_files()}
        changes: RepositoryChangeSet = detect_repository_changes(
            self._root,
            prev_map,
            extra_excluded_dirs=(".graphlox",),
        )
        return FreshnessReport(
            is_fresh=not changes.has_changes,
            added_files=tuple(sf.relative_path for sf in changes.added),
            modified_files=tuple(sf.relative_path for sf in changes.modified),
            deleted_files=tuple(sf.relative_path for sf in changes.deleted),
            renamed_files=tuple((r.old_relative_path, r.new_relative_path) for r in changes.renamed),
            unchanged_count=len(changes.unchanged),
            scan_errors=changes.scan_errors,
        )

    def reconcile(self, *, force_full: bool = False) -> IncrementalUpdateResult:
        """Incrementally reparse only changed files and rebuild graph relationships."""
        res = incremental_update_graph(
            self._root,
            previous_graph=None if force_full else self._graph,
            cache=self._cache,
            extra_excluded_dirs=(".graphlox",),
            include_tier3_content=True,
            enable_oop_resolution=self._enable_oop,
        )
        self._graph = res.graph
        return res
