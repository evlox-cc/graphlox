"""Modular Language Adapter Protocol and extraction models (v2.2.0)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from graphlox.product.graph_model import NodeKind


@dataclass(frozen=True, slots=True)
class ExtractedDecl:
    """One structural declaration extracted from a source file."""

    kind: NodeKind
    name: str
    qualified_name: str
    start_line: int
    end_line: int
    start_col: int = 0
    end_col: int = 0
    signature: str | None = None
    parent_qualified_name: str | None = None
    decorators: tuple[str, ...] = ()
    is_exported: bool = True


@dataclass(frozen=True, slots=True)
class ExtractedImport:
    """One import / require / use / include statement extracted from a source file."""

    module_spec: str
    imported_names: tuple[str, ...] = ()
    alias: str | None = None
    is_relative: bool = False
    relative_level: int = 0
    is_wildcard: bool = False
    is_dynamic: bool = False
    is_default: bool = False
    line_no: int = 1


@dataclass(frozen=True, slots=True)
class ExtractedExport:
    """One export or re-export declaration."""

    exported_name: str
    local_name: str | None = None
    reexport_source: str | None = None
    is_star: bool = False
    line_no: int = 1


@dataclass(frozen=True, slots=True)
class ExtractedCall:
    """One call site or function reference extracted from a declaration body."""

    caller_qualified_name: str
    callee_name: str
    receiver_name: str | None = None
    is_constructor: bool = False
    is_indirect: bool = False
    line_no: int = 1


@dataclass(frozen=True, slots=True)
class ExtractedInheritance:
    """One inheritance, interface implementation, trait, or mixin relation."""

    child_qualified_name: str
    parent_name: str
    is_implements: bool = False
    line_no: int = 1


@dataclass(frozen=True, slots=True)
class ExtractedRoute:
    """One framework HTTP/RPC route registration bound to a handler."""

    method: str
    path: str
    handler_qualified_name: str
    line_no: int = 1


@dataclass(frozen=True, slots=True)
class FileParseResult:
    """Complete deterministic structural extraction for a single source file."""

    relative_path: str
    language: str
    file_sha256: str
    declarations: tuple[ExtractedDecl, ...] = ()
    imports: tuple[ExtractedImport, ...] = ()
    exports: tuple[ExtractedExport, ...] = ()
    calls: tuple[ExtractedCall, ...] = ()
    inheritances: tuple[ExtractedInheritance, ...] = ()
    routes: tuple[ExtractedRoute, ...] = ()
    parse_errors: tuple[str, ...] = ()


class LanguageAdapter(Protocol):
    """Isolated per-language structural extraction contract."""

    @property
    def supported_languages(self) -> tuple[str, ...]: ...

    def parse_file(
        self,
        *,
        relative_path: str,
        language: str,
        source_text: str,
        file_sha256: str,
    ) -> FileParseResult: ...


class LanguageAdapterRegistry:
    """Registry mapping language identifiers to isolated :class:`LanguageAdapter` instances."""

    def __init__(self) -> None:
        self._adapters: dict[str, LanguageAdapter] = {}

    def register(self, adapter: LanguageAdapter) -> None:
        for lang in adapter.supported_languages:
            self._adapters[lang.lower()] = adapter

    def get(self, language: str) -> LanguageAdapter | None:
        return self._adapters.get(language.lower())

    def supported_languages(self) -> tuple[str, ...]:
        return tuple(sorted(self._adapters.keys()))
