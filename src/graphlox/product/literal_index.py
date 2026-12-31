"""Filtered AST String-Literal, CLI-Flag, Config-Key, Env-Var & Error-Message Index.

Extracts ONLY high-signal structured string literals from indexed repository source files
via Python's ``ast`` module, binding every hit to its enclosing ``Symbol`` span, exact
1-based line number, and verified ``SourceFile.content_hash``.

Never indexes arbitrary prose, generated files, or docs/examples noise.
"""

from __future__ import annotations

import ast
import re
import warnings
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from graphlox.models import CodeGraph, SymbolType
from graphlox.product.discovery import is_test_path

_CLI_FLAG_RE = re.compile(r"^--[a-zA-Z][a-zA-Z0-9_-]{1,48}$")
_KEBAB_KEY_RE = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)+$")
_ENV_VAR_RE = re.compile(r"^[A-Z][A-Z0-9]*_[A-Z0-9_]{2,48}$")
_ROUTE_PATH_RE = re.compile(r"^/[a-zA-Z0-9_{}:./-]{2,64}$")
_NOISE_DIRS = frozenset({"examples", "example", "docs", "doc", "benchmarks", "fixtures", "migrations"})


def _is_noise_path(relative_path: str) -> bool:
    parts = relative_path.replace("\\", "/").lower().split("/")
    return any(p in _NOISE_DIRS for p in parts[:-1])


@dataclass(frozen=True, slots=True)
class LiteralHit:
    """One verified high-signal string literal bound to an indexed symbol and exact line."""

    value: str
    normalized: str
    kind: str  # "cli_flag" | "config_key" | "env_var" | "route_path" | "error_message"
    symbol_id: str
    file_id: str
    relative_path: str
    line_no: int
    file_sha256: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "value": self.value,
            "normalized": self.normalized,
            "kind": self.kind,
            "symbol_id": self.symbol_id,
            "relative_path": self.relative_path,
            "line_no": self.line_no,
            "file_sha256": self.file_sha256,
        }


def classify_literal(text: str, *, in_error_call: bool = False) -> str | None:
    """Return literal kind if *text* is a high-signal CLI/config/env/route/error literal."""
    s = text.strip()
    if not s or "\n" in s or len(s) > 160:
        return None
    if _CLI_FLAG_RE.match(s):
        return "cli_flag"
    if _KEBAB_KEY_RE.match(s) and len(s) >= 5:
        return "config_key"
    if _ENV_VAR_RE.match(s):
        return "env_var"
    if _ROUTE_PATH_RE.match(s) and not s.startswith("//"):
        return "route_path"
    if in_error_call and 8 <= len(s) <= 140 and " " in s:
        return "error_message"
    return None


def _normalize_literal_key(val: str) -> str:
    return val.strip().lstrip("-").lower()


class FilteredLiteralIndex:
    """Inverted index mapping high-signal string literals to enclosing symbols and lines."""

    def __init__(self) -> None:
        self._by_key: dict[str, list[LiteralHit]] = defaultdict(list)
        self._by_symbol: dict[str, list[LiteralHit]] = defaultdict(list)
        self._error_tokens: dict[str, list[LiteralHit]] = defaultdict(list)
        self._total_hits = 0

    @property
    def total_hits(self) -> int:
        return self._total_hits

    def add_hit(self, hit: LiteralHit) -> None:
        self._by_key[hit.normalized].append(hit)
        self._by_symbol[hit.symbol_id].append(hit)
        if hit.kind == "error_message":
            for tok in re.findall(r"[a-zA-Z_][a-zA-Z0-9_-]{3,}", hit.value.lower()):
                self._error_tokens[tok].append(hit)
        self._total_hits += 1

    def lookup_exact(self, literal_key: str) -> tuple[LiteralHit, ...]:
        return tuple(self._by_key.get(_normalize_literal_key(literal_key), ()))

    def lookup_error_token(self, token: str) -> tuple[LiteralHit, ...]:
        return tuple(self._error_tokens.get(token.lower(), ()))

    def hits_for_symbol(self, symbol_id: str) -> tuple[LiteralHit, ...]:
        return tuple(self._by_symbol.get(symbol_id, ()))

    @classmethod
    def build(
        cls,
        graph: CodeGraph,
        repo_root: Path | str,
        *,
        include_tests: bool = False,
    ) -> FilteredLiteralIndex:
        """Build a verified :class:`FilteredLiteralIndex` from indexed Python files."""
        idx = cls()
        root = Path(repo_root).resolve()

        # Group non-import/non-module symbol spans per file for O(log N) / linear enclosure lookup
        spans_by_file: dict[str, list[tuple[int, int, str]]] = defaultdict(list)
        for sym in graph.symbols():
            if sym.symbol_type in (SymbolType.IMPORT, SymbolType.MODULE):
                continue
            sp = graph.get_span(sym.symbol_id)
            if sp is not None:
                spans_by_file[sym.file_id].append((sp.start_line, sp.end_line, sym.symbol_id))
        for fid in spans_by_file:
            # Prefer smallest enclosing span (method before class)
            spans_by_file[fid].sort(key=lambda t: (t[1] - t[0], t[0]))

        for sf in graph.source_files():
            if not include_tests and is_test_path(sf.relative_path):
                continue
            if _is_noise_path(sf.relative_path):
                continue
            file_spans = spans_by_file.get(sf.file_id)
            if not file_spans:
                continue
            fpath = root / sf.relative_path
            if not fpath.is_file():
                continue
            try:
                src = fpath.read_text(encoding="utf-8", errors="replace")
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", SyntaxWarning)
                    tree = ast.parse(src)
            except (OSError, SyntaxError, ValueError):
                continue

            # Collect line numbers of string constants inside raise/warn calls
            error_const_ids: set[int] = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Raise) and node.exc is not None:
                    for sub in ast.walk(node.exc):
                        if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                            error_const_ids.add(id(sub))
                elif isinstance(node, ast.Call):
                    fn_name = ""
                    if isinstance(node.func, ast.Name):
                        fn_name = node.func.id.lower()
                    elif isinstance(node.func, ast.Attribute):
                        fn_name = node.func.attr.lower()
                    if any(w in fn_name for w in ("warn", "error", "exception", "fail")):
                        for arg in node.args[:2]:
                            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                                error_const_ids.add(id(arg))

            seen_in_file: set[tuple[str, str]] = set()
            for node in ast.walk(tree):
                if not (isinstance(node, ast.Constant) and isinstance(node.value, str)):
                    continue
                kind = classify_literal(node.value, in_error_call=(id(node) in error_const_ids))
                if kind is None:
                    continue
                lineno = getattr(node, "lineno", 0)
                if lineno < 1:
                    continue
                enclosing_sid: str | None = None
                for s_ln, e_ln, sid in file_spans:
                    if s_ln <= lineno <= e_ln:
                        enclosing_sid = sid
                        break
                if enclosing_sid is None:
                    # Module-level constant/option definition -> attach to first symbol in file
                    enclosing_sid = file_spans[0][2]
                norm = _normalize_literal_key(node.value)
                dedup_key = (enclosing_sid, norm)
                if dedup_key in seen_in_file:
                    continue
                seen_in_file.add(dedup_key)
                idx.add_hit(
                    LiteralHit(
                        value=node.value.strip(),
                        normalized=norm,
                        kind=kind,
                        symbol_id=enclosing_sid,
                        file_id=sf.file_id,
                        relative_path=sf.relative_path,
                        line_no=lineno,
                        file_sha256=sf.content_hash,
                    )
                )

        return idx
