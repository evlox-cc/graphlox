"""Default polyglot LanguageAdapter registry (14 priority languages)."""

from __future__ import annotations

from graphlox.product.parsers.base import (
    ExtractedCall,
    ExtractedDecl,
    ExtractedExport,
    ExtractedImport,
    ExtractedInheritance,
    ExtractedRoute,
    FileParseResult,
    LanguageAdapter,
    LanguageAdapterRegistry,
)
from graphlox.product.parsers.polyglot_adapters import (
    CStyleOOPAdapter,
    GoAdapter,
    JavaScriptTypeScriptAdapter,
    RubyAdapter,
    RustAdapter,
)
from graphlox.product.parsers.python_adapter import PythonAdapter


def build_default_adapter_registry() -> LanguageAdapterRegistry:
    """Create the default 14-language adapter registry (Python + 13 polyglot languages)."""
    reg = LanguageAdapterRegistry()
    reg.register(PythonAdapter())
    reg.register(JavaScriptTypeScriptAdapter())
    reg.register(GoAdapter())
    reg.register(RustAdapter())
    reg.register(CStyleOOPAdapter(("java",)))
    reg.register(CStyleOOPAdapter(("csharp",)))
    reg.register(CStyleOOPAdapter(("c", "cpp")))
    reg.register(CStyleOOPAdapter(("php",)))
    reg.register(CStyleOOPAdapter(("kotlin",)))
    reg.register(CStyleOOPAdapter(("swift",)))
    reg.register(RubyAdapter())
    return reg


__all__ = [
    "CStyleOOPAdapter",
    "ExtractedCall",
    "ExtractedDecl",
    "ExtractedExport",
    "ExtractedImport",
    "ExtractedInheritance",
    "ExtractedRoute",
    "FileParseResult",
    "GoAdapter",
    "JavaScriptTypeScriptAdapter",
    "LanguageAdapter",
    "LanguageAdapterRegistry",
    "PythonAdapter",
    "RubyAdapter",
    "RustAdapter",
    "build_default_adapter_registry",
]
