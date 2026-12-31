"""File-Coherent, Contiguous, Patch-Ready Context Packer for GraphLox v2.7.

Fixes RC-04 (14.8-line fragmented snippets & repeated 7-line banners) and RC-06
(scattering small budgets across 5-11 unrelated files):
- Groups ranked candidates file-first by best file score.
- Expands spans with generous surrounding context (`default = 10` lines), merges
  overlapping/adjacent spans (`gap <= 12` lines) into single contiguous windows,
  and includes enclosing class headers + top file-level imports when space permits.
- Renders a compact 2-line file provenance header instead of repeating 7-line banners.
- Enforces repo-root path confinement, live disk SHA-256 freshness, secret redaction,
  adaptive diversity caps, and exact `TiktokenTokenizer` budget compliance.
"""

from __future__ import annotations

import hashlib
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from graphlox.optimization.tokenizer import TiktokenTokenizer
from graphlox.product.security import redact_secrets
from graphlox.product.v27.hybrid_ranking import HybridCandidate

_IMPORT_LINE_RE = re.compile(
    r"^\s*(?:from\s+\S+\s+import\s+|import\s+|use\s+|using\s+|#include\s+|require(?:_relative)?\s+)"
)
_CLASS_HDR_RE = re.compile(
    r"^(\s*)(?:(?:export|public|private|protected|abstract|final|data|sealed|pub)\s+)*(?:class|interface|struct|trait|enum)\s+\w+"
)


@dataclass(frozen=True, slots=True)
class PackedFileBlock:
    """One disk-verified, contiguous, multi-span file context block."""

    file_path: str
    language: str
    file_sha256: str
    is_fresh: bool
    top_score: float
    lex_score: float
    graph_score: float
    symbols: tuple[str, ...]
    node_ids: tuple[str, ...]
    spans: tuple[tuple[int, int], ...]
    reason: str
    rendered_text: str
    tokens: int

    def to_snippet_dicts(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for idx, (s_ln, e_ln) in enumerate(self.spans):
            qname = self.symbols[idx] if idx < len(self.symbols) else (self.symbols[0] if self.symbols else self.file_path)
            nid = self.node_ids[idx] if idx < len(self.node_ids) else (self.node_ids[0] if self.node_ids else self.file_path)
            out.append({
                "node_id": nid,
                "qualified_name": qname,
                "kind": "merged_span",
                "language": self.language,
                "file_path": self.file_path,
                "start_line": s_ln,
                "end_line": e_ln,
                "context_start_line": s_ln,
                "context_end_line": e_ln,
                "file_sha256": self.file_sha256,
                "is_fresh": self.is_fresh,
                "reason": self.reason,
                "score": round(self.top_score, 4),
            })
        return out


def _extract_file_imports(lines: list[str], *, max_imports: int = 10) -> list[tuple[int, str]]:
    out: list[tuple[int, str]] = []
    for idx, raw in enumerate(lines[:120], start=1):
        if _IMPORT_LINE_RE.match(raw):
            out.append((idx, redact_secrets(raw)))
            if len(out) >= max_imports:
                break
    return out


def _find_enclosing_class_line(lines: list[str], span_start: int) -> tuple[int, str] | None:
    """If *span_start* is indented inside a class, locate the enclosing `class ...:` line."""
    if span_start <= 1 or span_start > len(lines):
        return None
    target_line = lines[span_start - 1]
    target_indent = len(target_line) - len(target_line.lstrip(" "))
    if target_indent == 0:
        return None
    for idx in range(span_start - 2, max(-1, span_start - 300), -1):
        raw = lines[idx]
        if not raw.strip():
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        if indent < target_indent and _CLASS_HDR_RE.match(raw):
            return (idx + 1, redact_secrets(raw))
        if indent == 0 and raw.startswith(("def ", "async def ", "class ")):
            if raw.startswith("class "):
                return (idx + 1, redact_secrets(raw))
            break
    return None


def _merge_spans(spans: list[tuple[int, int]], *, merge_gap: int = 12) -> list[tuple[int, int]]:
    if not spans:
        return []
    ordered = sorted(spans)
    merged: list[list[int]] = [[ordered[0][0], ordered[0][1]]]
    for s, e in ordered[1:]:
        if s <= merged[-1][1] + merge_gap:
            if e > merged[-1][1]:
                merged[-1][1] = e
        else:
            merged.append([s, e])
    return [(a, b) for a, b in merged]


class FileCoherentContextPacker:
    """Packs ranked v2.7 candidates into contiguous, patch-ready, token-budgeted context."""

    def __init__(self, repo_root: Path | str, *, tokenizer: TiktokenTokenizer | None = None) -> None:
        self._root = Path(repo_root).resolve()
        self._tokenizer = tokenizer or TiktokenTokenizer()

    def _read_verified_file(
        self, rel_path: str, expected_sha256: str | None
    ) -> tuple[list[str] | None, str | None, str]:
        """Return (lines, live_sha, status) enforcing repo-root confinement & freshness."""
        disk_path = (self._root / rel_path).resolve()
        try:
            disk_path.relative_to(self._root)
        except ValueError:
            return None, None, "path_traversal_rejected"
        if not disk_path.is_file():
            return None, None, "stale_or_unavailable"
        raw = disk_path.read_bytes()
        live_sha = hashlib.sha256(raw).hexdigest()
        if expected_sha256 is not None and live_sha != expected_sha256:
            return None, live_sha, "stale_or_unavailable"
        lines = raw.decode("utf-8", errors="replace").splitlines()
        if not lines:
            return None, live_sha, "stale_or_unavailable"
        return lines, live_sha, "ok"

    def _render_file_block(
        self,
        *,
        file_path: str,
        language: str,
        live_sha: str,
        lines: list[str],
        cands: list[HybridCandidate],
        merged_spans: list[tuple[int, int]],
        include_imports: bool,
    ) -> str:
        top = cands[0]
        sym_labels = list(dict.fromkeys(c.qualified_name for c in cands))[:6]
        span_lbl = ", ".join(f"L{s}-{e}" for s, e in merged_spans)
        header = (
            f"FILE: {file_path} ({language}) | LINES: {span_lbl} | PROVENANCE: disk_verified | "
            f"FRESH: True | SHA256: {live_sha[:12]} | SCORE: {top.final_score:.3f} "
            f"(lex={top.lex_score:.2f}, graph={top.graph_score:.2f})\n"
            f"SYMBOLS: {', '.join(sym_labels)} | REASON: {top.reason}"
        )
        body_parts: list[str] = [header]

        covered_set = set()
        for s, e in merged_spans:
            covered_set.update(range(s, e + 1))

        if include_imports:
            imps = [(ln, txt) for ln, txt in _extract_file_imports(lines) if ln not in covered_set]
            if imps:
                body_parts.append("IMPORTS:")
                body_parts.extend(f"{ln:4d} | {txt}" for ln, txt in imps)

        body_parts.append("SOURCE:")
        for idx_sp, (s_ln, e_ln) in enumerate(merged_spans):
            if idx_sp > 0:
                body_parts.append("  ...")
            cls_hdr = _find_enclosing_class_line(lines, s_ln)
            if cls_hdr is not None and cls_hdr[0] not in covered_set and cls_hdr[0] < s_ln:
                body_parts.append(f"{cls_hdr[0]:4d} | {cls_hdr[1]}  # enclosing class")
            for ln in range(s_ln, e_ln + 1):
                body_parts.append(f"{ln:4d} | {redact_secrets(lines[ln - 1])}")

        return "\n".join(body_parts)

    def pack(
        self,
        *,
        candidates: tuple[HybridCandidate, ...],
        file_hashes: dict[str, str],
        token_budget: int = 4000,
        surrounding_lines: int = 10,
        enable_diversity_packing: bool = True,
    ) -> dict[str, Any]:
        # Group candidates by file, preserving order of highest-scoring files
        by_file: dict[str, list[HybridCandidate]] = defaultdict(list)
        for c in candidates:
            if c.file_path:
                by_file[c.file_path].append(c)

        file_order = sorted(
            by_file.keys(),
            key=lambda fp: (-by_file[fp][0].final_score, -by_file[fp][0].lex_score, fp),
        )

        # Adaptive per-file token cap for diversity without over-fragmenting tight budgets
        if not enable_diversity_packing:
            per_file_cap = token_budget
        elif token_budget <= 700:
            per_file_cap = int(token_budget * 0.95)
        elif token_budget <= 1200:
            per_file_cap = int(token_budget * 0.85)
        elif token_budget <= 2500:
            per_file_cap = int(token_budget * 0.58)
        else:
            per_file_cap = int(token_budget * 0.38)

        selected_blocks: list[PackedFileBlock] = []
        omitted: list[dict[str, Any]] = []
        used_tokens = 0
        include_imports = token_budget >= 1000
        sep_tokens = 3  # "\n---\n"

        for fp in file_order:
            cands = by_file[fp]
            remaining = token_budget - used_tokens
            if remaining < 60:
                for c in cands[:2]:
                    omitted.append({"node_id": c.node_id, "qualified_name": c.qualified_name, "file_path": fp, "reason": "budget_exceeded"})
                continue

            lines, live_sha, status = self._read_verified_file(fp, file_hashes.get(fp))
            if lines is None or live_sha is None:
                for c in cands[:2]:
                    omitted.append({"node_id": c.node_id, "qualified_name": c.qualified_name, "file_path": fp, "reason": status})
                continue

            n_lines = len(lines)
            file_budget = min(remaining, max(220, per_file_cap))

            # Build candidate spans incrementally for this file until file_budget is reached
            chosen_spans: list[tuple[int, int]] = []
            chosen_cands: list[HybridCandidate] = []
            best_rendered: str | None = None
            best_toks = 0
            best_merged: list[tuple[int, int]] = []

            for c in cands[:6]:
                if c.start_line is not None and c.end_line is not None:
                    s_raw = max(1, min(c.start_line, n_lines))
                    e_raw = max(s_raw, min(c.end_line, n_lines))
                    # Clamp very large single spans cleanly around their start while keeping contiguous context
                    if (e_raw - s_raw + 1) > 90:
                        e_raw = min(n_lines, s_raw + 75)
                else:
                    s_raw = 1
                    e_raw = min(n_lines, 55)
                s_exp = max(1, s_raw - surrounding_lines)
                e_exp = min(n_lines, e_raw + surrounding_lines)

                trial_spans = _merge_spans([*chosen_spans, (s_exp, e_exp)])
                trial_cands = [*chosen_cands, c]
                trial_txt = self._render_file_block(
                    file_path=fp,
                    language=c.language,
                    live_sha=live_sha,
                    lines=lines,
                    cands=trial_cands,
                    merged_spans=trial_spans,
                    include_imports=include_imports,
                )
                t_cnt = self._tokenizer.count_tokens(trial_txt)
                needed = t_cnt + (sep_tokens if selected_blocks else 0)
                if needed <= file_budget and (used_tokens + needed) <= token_budget:
                    chosen_spans.append((s_exp, e_exp))
                    chosen_cands.append(c)
                    best_rendered = trial_txt
                    best_toks = needed
                    best_merged = trial_spans
                elif not chosen_cands:
                    # Graceful single-window shrink so tight 500-token budgets still fit the top file cleanly!
                    for win_lines in (45, 30, 18, 10):
                        e_sh = min(e_exp, s_exp + win_lines - 1)
                        sh_txt = self._render_file_block(
                            file_path=fp,
                            language=c.language,
                            live_sha=live_sha,
                            lines=lines,
                            cands=[c],
                            merged_spans=[(s_exp, e_sh)],
                            include_imports=False,
                        )
                        sh_cnt = self._tokenizer.count_tokens(sh_txt)
                        sh_need = sh_cnt + (sep_tokens if selected_blocks else 0)
                        if sh_need <= remaining and (used_tokens + sh_need) <= token_budget:
                            chosen_spans = [(s_exp, e_sh)]
                            chosen_cands = [c]
                            best_rendered = sh_txt
                            best_toks = sh_need
                            best_merged = [(s_exp, e_sh)]
                            break
                    break
                else:
                    break

            if best_rendered is not None and chosen_cands:
                top_c = chosen_cands[0]
                selected_blocks.append(
                    PackedFileBlock(
                        file_path=fp,
                        language=top_c.language,
                        file_sha256=live_sha,
                        is_fresh=True,
                        top_score=top_c.final_score,
                        lex_score=top_c.lex_score,
                        graph_score=top_c.graph_score,
                        symbols=tuple(dict.fromkeys(c.qualified_name for c in chosen_cands)),
                        node_ids=tuple(dict.fromkeys(c.node_id for c in chosen_cands)),
                        spans=tuple(best_merged),
                        reason=top_c.reason,
                        rendered_text=best_rendered,
                        tokens=best_toks,
                    )
                )
                used_tokens += best_toks
            else:
                omitted.append({
                    "node_id": cands[0].node_id,
                    "qualified_name": cands[0].qualified_name,
                    "file_path": fp,
                    "reason": "budget_exceeded",
                })

        # Strict final token verification (guaranteed <= token_budget)
        while selected_blocks:
            rendered = "\n---\n".join(b.rendered_text for b in selected_blocks)
            exact_tokens = self._tokenizer.count_tokens(rendered)
            if exact_tokens <= token_budget:
                break
            popped = selected_blocks.pop()
            omitted.append({"node_id": popped.node_ids[0], "qualified_name": popped.symbols[0], "file_path": popped.file_path, "reason": "budget_exceeded"})
        else:
            rendered = ""
            exact_tokens = 0

        snippets: list[dict[str, Any]] = []
        for blk in selected_blocks:
            snippets.extend(blk.to_snippet_dicts())

        return {
            "selected_blocks": selected_blocks,
            "selected_files": sorted({b.file_path for b in selected_blocks}),
            "selected_snippets": snippets,
            "omitted": omitted,
            "rendered_context": rendered,
            "tokens_used": exact_tokens,
            "remaining_budget": max(0, token_budget - exact_tokens),
        }
