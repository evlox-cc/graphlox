"""Source-Grounded Context Builder & Patch-Readiness Representation (v2.0.0-task-aware).

Guarantees:
- Extracts verbatim source lines directly from the actual repository file on disk.
- Preserves exact leading indentation on EVERY line (never dedents first lines).
- Preserves exact 1-based ``start_line`` and ``end_line`` from ``CodeGraph`` spans.
- Never fabricates line numbers, surrounding lines, or unavailable source text.
- Validates live disk SHA-256 against ``SourceFile.content_hash`` to detect stale index entries.
- Extracts verbatim file-level imports, surrounding lines, related symbols, and provenance.
"""

from __future__ import annotations

import ast
import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from graphlox.models import CodeGraph, ResolutionStatus


@dataclass(frozen=True, slots=True)
class SourceGroundedBlock:
    """One verified, source-grounded context block with exact line numbers and provenance."""

    symbol_id: str
    relative_path: str
    symbol_name: str
    qualified_name: str
    symbol_type: str
    start_line: int | None
    end_line: int | None
    context_start_line: int | None
    context_end_line: int | None
    source_text: str | None
    line_numbered_source: str | None
    file_imports: tuple[str, ...]
    related_symbols: tuple[str, ...]
    dependency_evidence: tuple[str, ...]
    retrieval_reason: str
    provenance: str  # "disk_verified" | "stale_index" | "missing_source" | "missing_span"
    representation_kind: str  # "verbatim_source" | "summary_only" | "unavailable"
    indexed_file_sha256: str
    live_file_sha256: str | None
    is_fresh: bool
    is_test_file: bool
    score: float

    def render(self, *, include_line_numbers: bool = True) -> str:
        """Render a clear, unambiguous, source-grounded block for AI coding agents."""
        lines_hdr = (
            f"{self.start_line}-{self.end_line}"
            if self.start_line is not None and self.end_line is not None
            else "UNAVAILABLE"
        )
        ctx_hdr = (
            f"{self.context_start_line}-{self.context_end_line}"
            if self.context_start_line is not None and self.context_end_line is not None
            else "UNAVAILABLE"
        )
        parts: list[str] = [
            f"FILE: {self.relative_path}",
            f"SYMBOL: {self.qualified_name}",
            f"TYPE: {self.symbol_type}",
            f"LINES: {lines_hdr} (context lines: {ctx_hdr})",
            f"PROVENANCE: {self.provenance} | KIND: {self.representation_kind} | FRESH: {self.is_fresh}",
            f"FILE_SHA256: {self.live_file_sha256 or self.indexed_file_sha256}",
        ]
        if self.file_imports:
            parts.append("IMPORTS:")
            for imp in self.file_imports[:12]:
                parts.append(f"  {imp}")
        if self.representation_kind == "verbatim_source" and self.source_text is not None:
            parts.append("SOURCE:")
            parts.append(
                self.line_numbered_source
                if (include_line_numbers and self.line_numbered_source is not None)
                else self.source_text
            )
        elif self.representation_kind == "summary_only" and self.source_text is not None:
            parts.append("SUMMARY (NOT VERBATIM SOURCE):")
            parts.append(self.source_text)
        else:
            parts.append(
                f"SOURCE: [UNAVAILABLE — provenance={self.provenance}; source NOT fabricated]"
            )
        if self.related_symbols:
            parts.append("RELATED SYMBOLS:")
            for rs in self.related_symbols[:10]:
                parts.append(f"  - {rs}")
        if self.dependency_evidence:
            parts.append("DEPENDENCY EVIDENCE:")
            for ev in self.dependency_evidence[:6]:
                parts.append(f"  - {ev}")
        parts.append(f"RETRIEVAL REASON:\n  {self.retrieval_reason}")
        return "\n".join(parts)

    def to_dict(self) -> dict[str, Any]:
        return {
            "symbol_id": self.symbol_id,
            "relative_path": self.relative_path,
            "symbol_name": self.symbol_name,
            "qualified_name": self.qualified_name,
            "symbol_type": self.symbol_type,
            "start_line": self.start_line,
            "end_line": self.end_line,
            "context_start_line": self.context_start_line,
            "context_end_line": self.context_end_line,
            "file_imports": list(self.file_imports),
            "related_symbols": list(self.related_symbols),
            "dependency_evidence": list(self.dependency_evidence),
            "retrieval_reason": self.retrieval_reason,
            "provenance": self.provenance,
            "representation_kind": self.representation_kind,
            "indexed_file_sha256": self.indexed_file_sha256,
            "live_file_sha256": self.live_file_sha256,
            "is_fresh": self.is_fresh,
            "is_test_file": self.is_test_file,
            "score": round(self.score, 6),
        }


@dataclass(frozen=True, slots=True)
class PatchReadinessContext:
    """Patch-ready structured context package for reliable source-grounded edits."""

    target_blocks: tuple[SourceGroundedBlock, ...]
    dependency_blocks: tuple[SourceGroundedBlock, ...]
    test_blocks: tuple[SourceGroundedBlock, ...]
    stale_or_missing_warnings: tuple[str, ...]
    rendered_text: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "target_files": sorted({b.relative_path for b in self.target_blocks}),
            "dependency_files": sorted({b.relative_path for b in self.dependency_blocks}),
            "test_files": sorted({b.relative_path for b in self.test_blocks}),
            "target_block_count": len(self.target_blocks),
            "dependency_block_count": len(self.dependency_blocks),
            "test_block_count": len(self.test_blocks),
            "stale_or_missing_warnings": list(self.stale_or_missing_warnings),
        }


def _extract_verbatim_imports(source_lines: list[str]) -> tuple[str, ...]:
    """Extract verbatim top-level import lines from a Python file without fabricating text."""
    text = "\n".join(source_lines)
    imports: list[str] = []
    try:
        tree = ast.parse(text)
        for node in tree.body:
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                start = max(1, getattr(node, "lineno", 1))
                end = max(start, getattr(node, "end_lineno", start))
                snippet = "\n".join(source_lines[start - 1 : end]).strip()
                if snippet:
                    imports.append(snippet)
    except SyntaxError:
        for ln in source_lines[:60]:
            stripped = ln.strip()
            if stripped.startswith(("import ", "from ")):
                imports.append(stripped)
    return tuple(imports)


class SourceGroundedContextBuilder:
    """Extracts exact, hash-verified verbatim source blocks from the repository on disk."""

    def __init__(
        self,
        *,
        surrounding_lines: int = 3,
        allow_stale_source: bool = False,
    ) -> None:
        self._surrounding = max(0, surrounding_lines)
        self._allow_stale = allow_stale_source

    def build_block(
        self,
        *,
        graph: CodeGraph,
        repo_root: Path | str,
        symbol_id: str,
        retrieval_reason: str,
        score: float,
        is_test_file: bool,
        extra_dependency_evidence: tuple[str, ...] = (),
        summary_only: bool = False,
    ) -> SourceGroundedBlock | None:
        """Build a verified :class:`SourceGroundedBlock` for *symbol_id*."""
        sym = graph.get_symbol(symbol_id)
        if sym is None:
            return None
        sf = graph.get_source_file(sym.file_id)
        if sf is None:
            return None

        root = Path(repo_root).resolve()
        disk_path = (root / sf.relative_path).resolve()
        try:
            disk_path.relative_to(root)
        except ValueError:
            return None
        qname = sym.qualified_name or sym.name

        # Collect related symbols & confirmed graph dependency evidence
        related_syms: list[str] = []
        dep_ev: list[str] = list(extra_dependency_evidence)
        for rel in graph.outgoing_relationships(symbol_id):
            if rel.resolution_status != ResolutionStatus.RESOLVED or rel.target_symbol_id == symbol_id:
                continue
            target = graph.get_symbol(rel.target_symbol_id)
            if target is not None:
                t_name = target.qualified_name or target.name
                if t_name not in related_syms:
                    related_syms.append(t_name)
                ev_str = f"outgoing {rel.relation_type.value} -> {t_name}"
                if ev_str not in dep_ev:
                    dep_ev.append(ev_str)
        for rel in graph.incoming_relationships(symbol_id):
            if rel.resolution_status != ResolutionStatus.RESOLVED or rel.source_symbol_id == symbol_id:
                continue
            src_s = graph.get_symbol(rel.source_symbol_id)
            if src_s is not None:
                s_name = src_s.qualified_name or src_s.name
                if s_name not in related_syms:
                    related_syms.append(s_name)
                ev_str = f"incoming {rel.relation_type.value} <- {s_name}"
                if ev_str not in dep_ev:
                    dep_ev.append(ev_str)

        span = graph.get_span(symbol_id)

        # Verify file existence and SHA-256 freshness
        if not disk_path.is_file():
            return SourceGroundedBlock(
                symbol_id=symbol_id,
                relative_path=sf.relative_path,
                symbol_name=sym.name,
                qualified_name=qname,
                symbol_type=sym.symbol_type.value,
                start_line=span.start_line if span else None,
                end_line=span.end_line if span else None,
                context_start_line=None,
                context_end_line=None,
                source_text=None,
                line_numbered_source=None,
                file_imports=(),
                related_symbols=tuple(related_syms[:12]),
                dependency_evidence=tuple(dep_ev[:8]),
                retrieval_reason=retrieval_reason,
                provenance="missing_source",
                representation_kind="unavailable",
                indexed_file_sha256=sf.content_hash,
                live_file_sha256=None,
                is_fresh=False,
                is_test_file=is_test_file,
                score=score,
            )

        raw_bytes = disk_path.read_bytes()
        live_sha = hashlib.sha256(raw_bytes).hexdigest()
        is_fresh = live_sha == sf.content_hash

        if not is_fresh and not self._allow_stale:
            return SourceGroundedBlock(
                symbol_id=symbol_id,
                relative_path=sf.relative_path,
                symbol_name=sym.name,
                qualified_name=qname,
                symbol_type=sym.symbol_type.value,
                start_line=span.start_line if span else None,
                end_line=span.end_line if span else None,
                context_start_line=None,
                context_end_line=None,
                source_text=None,
                line_numbered_source=None,
                file_imports=(),
                related_symbols=tuple(related_syms[:12]),
                dependency_evidence=tuple(dep_ev[:8]),
                retrieval_reason=retrieval_reason,
                provenance="stale_index",
                representation_kind="unavailable",
                indexed_file_sha256=sf.content_hash,
                live_file_sha256=live_sha,
                is_fresh=False,
                is_test_file=is_test_file,
                score=score,
            )

        if span is None:
            return SourceGroundedBlock(
                symbol_id=symbol_id,
                relative_path=sf.relative_path,
                symbol_name=sym.name,
                qualified_name=qname,
                symbol_type=sym.symbol_type.value,
                start_line=None,
                end_line=None,
                context_start_line=None,
                context_end_line=None,
                source_text=None,
                line_numbered_source=None,
                file_imports=(),
                related_symbols=tuple(related_syms[:12]),
                dependency_evidence=tuple(dep_ev[:8]),
                retrieval_reason=retrieval_reason,
                provenance="missing_span",
                representation_kind="unavailable",
                indexed_file_sha256=sf.content_hash,
                live_file_sha256=live_sha,
                is_fresh=is_fresh,
                is_test_file=is_test_file,
                score=score,
            )

        file_lines = raw_bytes.decode("utf-8", errors="replace").splitlines()
        total_lines = len(file_lines)
        file_imports = _extract_verbatim_imports(file_lines)

        if summary_only:
            t2 = graph.get_tier2(symbol_id)
            summary_txt = (
                t2.signature_text if (t2 is not None and t2.signature_text) else (sym.signature or sym.name)
            )
            return SourceGroundedBlock(
                symbol_id=symbol_id,
                relative_path=sf.relative_path,
                symbol_name=sym.name,
                qualified_name=qname,
                symbol_type=sym.symbol_type.value,
                start_line=span.start_line,
                end_line=span.end_line,
                context_start_line=span.start_line,
                context_end_line=span.end_line,
                source_text=summary_txt,
                line_numbered_source=None,
                file_imports=file_imports,
                related_symbols=tuple(related_syms[:12]),
                dependency_evidence=tuple(dep_ev[:8]),
                retrieval_reason=retrieval_reason,
                provenance="disk_verified" if is_fresh else "stale_index",
                representation_kind="summary_only",
                indexed_file_sha256=sf.content_hash,
                live_file_sha256=live_sha,
                is_fresh=is_fresh,
                is_test_file=is_test_file,
                score=score,
            )

        # Exact 1-based clamping (preserve exact leading indentation on EVERY line!)
        s_line = max(1, min(span.start_line, total_lines))
        e_line = max(s_line, min(span.end_line, total_lines))
        ctx_start = max(1, s_line - self._surrounding)
        ctx_end = min(total_lines, e_line + self._surrounding)

        exact_slice = file_lines[ctx_start - 1 : ctx_end]
        source_text = "\n".join(exact_slice)
        line_numbered = "\n".join(
            f"{ln_no:4d} | {ln_txt}"
            for ln_no, ln_txt in enumerate(exact_slice, start=ctx_start)
        )

        return SourceGroundedBlock(
            symbol_id=symbol_id,
            relative_path=sf.relative_path,
            symbol_name=sym.name,
            qualified_name=qname,
            symbol_type=sym.symbol_type.value,
            start_line=s_line,
            end_line=e_line,
            context_start_line=ctx_start,
            context_end_line=ctx_end,
            source_text=source_text,
            line_numbered_source=line_numbered,
            file_imports=file_imports,
            related_symbols=tuple(related_syms[:12]),
            dependency_evidence=tuple(dep_ev[:8]),
            retrieval_reason=retrieval_reason,
            provenance="disk_verified" if is_fresh else "stale_index",
            representation_kind="verbatim_source",
            indexed_file_sha256=sf.content_hash,
            live_file_sha256=live_sha,
            is_fresh=is_fresh,
            is_test_file=is_test_file,
            score=score,
        )

    def build_patch_readiness_context(
        self,
        *,
        blocks: tuple[SourceGroundedBlock, ...] | list[SourceGroundedBlock],
        seed_symbol_ids: set[str],
        include_line_numbers: bool = True,
    ) -> PatchReadinessContext:
        """Organize source-grounded blocks into target, dependency, and test sections."""
        targets: list[SourceGroundedBlock] = []
        deps: list[SourceGroundedBlock] = []
        tests: list[SourceGroundedBlock] = []
        warnings: list[str] = []

        for blk in blocks:
            if not blk.is_fresh or blk.representation_kind == "unavailable":
                warnings.append(
                    f"{blk.relative_path}::{blk.qualified_name} ({blk.provenance})"
                )
            if blk.is_test_file:
                tests.append(blk)
            elif blk.symbol_id in seed_symbol_ids:
                targets.append(blk)
            else:
                deps.append(blk)

        sections: list[str] = []
        if targets:
            sections.append("=== TARGET IMPLEMENTATION SOURCE ===")
            for b in targets:
                sections.append(b.render(include_line_numbers=include_line_numbers))
                sections.append("---")
        if deps:
            sections.append("=== DEPENDENCY & RELATED DEFINITIONS ===")
            for b in deps:
                sections.append(b.render(include_line_numbers=include_line_numbers))
                sections.append("---")
        if tests:
            sections.append("=== RELATED TESTS ===")
            for b in tests:
                sections.append(b.render(include_line_numbers=include_line_numbers))
                sections.append("---")
        if warnings:
            sections.append("=== FRESHNESS / SOURCE WARNINGS ===")
            for w in warnings:
                sections.append(f"  - {w}")

        return PatchReadinessContext(
            target_blocks=tuple(targets),
            dependency_blocks=tuple(deps),
            test_blocks=tuple(tests),
            stale_or_missing_warnings=tuple(warnings),
            rendered_text="\n".join(sections),
        )
