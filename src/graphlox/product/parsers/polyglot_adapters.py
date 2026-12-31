"""Isolated structural LanguageAdapters for 13 non-Python languages (JS/TS/TSX, Go, Rust,
Java, C#, C, C++, PHP, Ruby, Kotlin, Swift).

100% local, deterministic, zero mandatory native wheel dependencies, exact 1-based line
tracking, and isolated per-language syntax rules.
"""

from __future__ import annotations

import re

from graphlox.product.graph_model import NodeKind
from graphlox.product.parsers.base import (
    ExtractedCall,
    ExtractedDecl,
    ExtractedExport,
    ExtractedImport,
    ExtractedInheritance,
    ExtractedRoute,
    FileParseResult,
)

_CALL_RE = re.compile(r"(?:([A-Za-z_][A-Za-z0-9_]*)\s*(?:\.|::|->)\s*)?([A-Za-z_][A-Za-z0-9_]*)\s*\(")
_CALL_KEYWORDS = frozenset(
    {
        "if", "for", "while", "switch", "catch", "return", "sizeof", "typeof", "new",
        "function", "def", "fn", "func", "class", "struct", "interface", "enum", "match",
        "else", "elif", "when", "guard", "defer", "go", "select", "import", "from", "use",
    }
)


def _mod_stem(relative_path: str) -> str:
    no_ext = relative_path.replace("\\", "/").rsplit(".", 1)[0]
    return no_ext.replace("/", ".")


_STRIP_STRINGS_RE = re.compile(r"""'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*"|`(?:\\.|[^`\\])*`|//.*$|/\*.*?\*/""")


def _find_brace_block_end(lines: list[str], start_idx: int) -> int:
    """Find 1-based end line of a brace-delimited block, ignoring strings and comments."""
    depth = 0
    seen_open = False
    for idx in range(start_idx, len(lines)):
        ln = _STRIP_STRINGS_RE.sub("", lines[idx])
        for ch in ln:
            if ch == "{":
                depth += 1
                seen_open = True
            elif ch == "}":
                depth -= 1
                if seen_open and depth <= 0:
                    return idx + 1
        if not seen_open and ln.rstrip().endswith(";"):
            return idx + 1
    return min(len(lines), start_idx + 1)


def _extract_calls_from_span(
    lines: list[str],
    start_line: int,
    end_line: int,
    caller_qname: str,
    own_name: str,
) -> list[ExtractedCall]:
    out: list[ExtractedCall] = []
    seen: set[tuple[str, str | None, int]] = set()
    for ln_no in range(start_line + 1, min(len(lines), end_line) + 1):
        txt = lines[ln_no - 1]
        for m in _CALL_RE.finditer(txt):
            recv, callee = m.group(1), m.group(2)
            if callee in _CALL_KEYWORDS or callee == own_name:
                continue
            key = (callee, recv, ln_no)
            if key in seen:
                continue
            seen.add(key)
            is_ctor = bool(re.search(rf"\bnew\s+{re.escape(callee)}\s*\(", txt)) or (
                recv is None and callee[0].isupper()
            )
            out.append(
                ExtractedCall(
                    caller_qualified_name=caller_qname,
                    callee_name=callee,
                    receiver_name=recv,
                    is_constructor=is_ctor,
                    line_no=ln_no,
                )
            )
    return out


class JavaScriptTypeScriptAdapter:
    """Structural adapter for JavaScript, TypeScript, JSX, and TSX."""

    @property
    def supported_languages(self) -> tuple[str, ...]:
        return ("javascript", "typescript", "tsx")

    def parse_file(
        self,
        *,
        relative_path: str,
        language: str,
        source_text: str,
        file_sha256: str,
    ) -> FileParseResult:
        lines = source_text.splitlines()
        mod = _mod_stem(relative_path)
        decls: list[ExtractedDecl] = []
        imports: list[ExtractedImport] = []
        exports: list[ExtractedExport] = []
        calls: list[ExtractedCall] = []
        inheritances: list[ExtractedInheritance] = []
        routes: list[ExtractedRoute] = []

        # Pre-pass: multi-line ES imports (`import {\n a, b\n} from './x'`)
        for m_ml in re.finditer(
            r"""(?m)^[ \t]*import\s+(?:type\s+)?\{([^}]+)\}\s+from\s+['"]([^'"]+)['"]""",
            source_text,
        ):
            if "\n" not in m_ml.group(0):
                continue
            ln_no = source_text.count("\n", 0, m_ml.start()) + 1
            names = [
                item.strip().split(" as ")[-1].strip()
                for item in m_ml.group(1).split(",")
                if item.strip()
            ]
            spec = m_ml.group(2)
            imports.append(
                ExtractedImport(
                    module_spec=spec,
                    imported_names=tuple(names),
                    is_relative=spec.startswith("."),
                    line_no=ln_no,
                )
            )

        for idx, raw in enumerate(lines):
            ln = idx + 1
            s = raw.strip()
            # Imports: import { a, b } from './x' | import Foo from 'pkg' | import * as ns from './x'
            m_imp = re.match(
                r"""^import\s+(?:type\s+)?(?:(\*\s+as\s+\w+)|\{([^}]+)\}|(\w+)(?:\s*,\s*\{([^}]+)\})?)\s+from\s+['"]([^'"]+)['"]""",
                s,
            )
            if m_imp:
                star_ns, named1, default_n, named2, spec = m_imp.groups()
                names: list[str] = []
                if default_n:
                    names.append(default_n)
                for grp in (named1, named2):
                    if grp:
                        for item in grp.split(","):
                            part = item.strip().split(" as ")[-1].strip()
                            if part:
                                names.append(part)
                imports.append(
                    ExtractedImport(
                        module_spec=spec,
                        imported_names=tuple(names),
                        alias=star_ns.split()[-1] if star_ns else None,
                        is_relative=spec.startswith("."),
                        is_default=bool(default_n),
                        is_wildcard=bool(star_ns),
                        line_no=ln,
                    )
                )
                continue

            # require('...') or dynamic import('...')
            m_req = re.search(r"""(?:require|import)\s*\(\s*['"]([^'"]+)['"]\s*\)""", s)
            if m_req:
                spec = m_req.group(1)
                imports.append(
                    ExtractedImport(
                        module_spec=spec,
                        is_relative=spec.startswith("."),
                        is_dynamic=("import(" in s),
                        line_no=ln,
                    )
                )

            # Re-exports: export { a, b } from './x' | export * from './x'
            m_reexp = re.match(r"""^export\s+(?:(\*)|\{([^}]+)\})\s+from\s+['"]([^'"]+)['"]""", s)
            if m_reexp:
                star, names_s, src_spec = m_reexp.groups()
                if star:
                    exports.append(ExtractedExport(exported_name="*", reexport_source=src_spec, is_star=True, line_no=ln))
                else:
                    for item in names_s.split(","):
                        parts = [p.strip() for p in item.split(" as ")]
                        if parts and parts[0]:
                            exports.append(
                                ExtractedExport(
                                    exported_name=parts[-1],
                                    local_name=parts[0],
                                    reexport_source=src_spec,
                                    line_no=ln,
                                )
                            )
                continue

            # Classes / Interfaces / Enums / Type aliases
            m_cls = re.match(
                r"^(?:export\s+(?:default\s+)?)?(?:abstract\s+)?(class|interface|enum)\s+(\w+)(?:<[^>]+>)?(?:\s+extends\s+([\w.,\s<>]+?))?(?:\s+implements\s+([\w.,\s<>]+?))?\s*\{",
                s,
            )
            if m_cls:
                kw, cname, ext_s, impl_s = m_cls.groups()
                end_ln = _find_brace_block_end(lines, idx)
                qname = f"{mod}.{cname}"
                kind = (
                    NodeKind.INTERFACE
                    if kw == "interface"
                    else (NodeKind.ENUM if kw == "enum" else NodeKind.CLASS)
                )
                decls.append(
                    ExtractedDecl(
                        kind=kind,
                        name=cname,
                        qualified_name=qname,
                        start_line=ln,
                        end_line=end_ln,
                        signature=s.rstrip("{").strip(),
                        parent_qualified_name=mod,
                        is_exported=s.startswith("export"),
                    )
                )
                if s.startswith("export"):
                    exports.append(ExtractedExport(exported_name=cname, local_name=cname, line_no=ln))
                if ext_s:
                    for b in ext_s.split(","):
                        bn = b.strip().split("<")[0].strip()
                        if bn:
                            inheritances.append(ExtractedInheritance(qname, bn, is_implements=False, line_no=ln))
                if impl_s:
                    for b in impl_s.split(","):
                        bn = b.strip().split("<")[0].strip()
                        if bn:
                            inheritances.append(ExtractedInheritance(qname, bn, is_implements=True, line_no=ln))
                # Extract methods inside class body
                for midx in range(idx + 1, min(len(lines), end_ln)):
                    ms = lines[midx].strip()
                    mm = re.match(
                        r"^(?:(?:public|private|protected|static|async|readonly|override)\s+)*(\w+)\s*(?:<[^>]+>)?\s*\([^)]*\)(?:\s*:\s*[^{]+)?\s*\{",
                        ms,
                    )
                    if mm and mm.group(1) not in _CALL_KEYWORDS:
                        mname = mm.group(1)
                        mend = _find_brace_block_end(lines, midx)
                        mq = f"{qname}.{mname}"
                        decls.append(
                            ExtractedDecl(
                                kind=NodeKind.CONSTRUCTOR if mname == "constructor" else NodeKind.METHOD,
                                name=mname,
                                qualified_name=mq,
                                start_line=midx + 1,
                                end_line=mend,
                                signature=ms.rstrip("{").strip(),
                                parent_qualified_name=qname,
                            )
                        )
                        calls.extend(_extract_calls_from_span(lines, midx + 1, mend, mq, mname))
                continue

            m_type = re.match(r"^(?:export\s+)?type\s+(\w+)(?:<[^>]+>)?\s*=", s)
            if m_type:
                tname = m_type.group(1)
                decls.append(
                    ExtractedDecl(
                        kind=NodeKind.TYPE_ALIAS,
                        name=tname,
                        qualified_name=f"{mod}.{tname}",
                        start_line=ln,
                        end_line=ln,
                        signature=s,
                        parent_qualified_name=mod,
                        is_exported=s.startswith("export"),
                    )
                )
                continue

            # Functions & exported arrow functions
            m_fn = re.match(
                r"^(?:export\s+(?:default\s+)?)?(?:async\s+)?function\s+(\w+)\s*(?:<[^>]+>)?\s*\(",
                s,
            ) or re.match(
                r"^(?:export\s+)?(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s+)?\([^)]*\)\s*(?::\s*[^=]+)?=>\s*\{",
                s,
            )
            if m_fn:
                fname = m_fn.group(1)
                end_ln = _find_brace_block_end(lines, idx)
                fq = f"{mod}.{fname}"
                decls.append(
                    ExtractedDecl(
                        kind=NodeKind.FUNCTION,
                        name=fname,
                        qualified_name=fq,
                        start_line=ln,
                        end_line=end_ln,
                        signature=s.rstrip("{").strip(),
                        parent_qualified_name=mod,
                        is_exported=s.startswith("export"),
                    )
                )
                if s.startswith("export"):
                    exports.append(ExtractedExport(exported_name=fname, local_name=fname, line_no=ln))
                calls.extend(_extract_calls_from_span(lines, ln, end_ln, fq, fname))
                continue

            # TypeScript namespaces
            m_ns = re.match(r"^(?:export\s+)?(?:declare\s+)?namespace\s+(\w+)\s*\{", s)
            if m_ns:
                ns_name = m_ns.group(1)
                end_ln = _find_brace_block_end(lines, idx)
                decls.append(
                    ExtractedDecl(
                        kind=NodeKind.MODULE,
                        name=ns_name,
                        qualified_name=f"{mod}.{ns_name}",
                        start_line=ln,
                        end_line=end_ln,
                        signature=s.rstrip("{").strip(),
                        parent_qualified_name=mod,
                        is_exported=s.startswith("export"),
                    )
                )
                continue

            # Jest / Vitest / Mocha test declarations
            m_tst = re.match(r"""^(?:describe|it|test)\s*\(\s*['"]([^'"]+)['"]""", s)
            if m_tst:
                tname = re.sub(r"[^A-Za-z0-9_]+", "_", m_tst.group(1)).strip("_") or f"test_{ln}"
                end_ln = _find_brace_block_end(lines, idx)
                tq = f"{mod}.{tname}"
                decls.append(
                    ExtractedDecl(
                        kind=NodeKind.TEST,
                        name=tname,
                        qualified_name=tq,
                        start_line=ln,
                        end_line=end_ln,
                        signature=s[:80],
                        parent_qualified_name=mod,
                    )
                )
                calls.extend(_extract_calls_from_span(lines, ln, end_ln, tq, tname))
                continue

            # Express/Fastify routes: app.get('/path', handler)
            m_rt = re.search(r"""\b(?:app|router)\.(get|post|put|delete|patch)\s*\(\s*['"]([^'"]+)['"]\s*,\s*(\w+)""", s)
            if m_rt:
                routes.append(
                    ExtractedRoute(
                        method=m_rt.group(1).upper(),
                        path=m_rt.group(2),
                        handler_qualified_name=f"{mod}.{m_rt.group(3)}",
                        line_no=ln,
                    )
                )

        return FileParseResult(
            relative_path=relative_path,
            language=language,
            file_sha256=file_sha256,
            declarations=tuple(decls),
            imports=tuple(imports),
            exports=tuple(exports),
            calls=tuple(calls),
            inheritances=tuple(inheritances),
            routes=tuple(routes),
        )


class GoAdapter:
    """Structural adapter for Go packages, structs, interfaces, functions, and receiver methods."""

    @property
    def supported_languages(self) -> tuple[str, ...]:
        return ("go",)

    def parse_file(
        self,
        *,
        relative_path: str,
        language: str,
        source_text: str,
        file_sha256: str,
    ) -> FileParseResult:
        lines = source_text.splitlines()
        mod = _mod_stem(relative_path)
        decls: list[ExtractedDecl] = []
        imports: list[ExtractedImport] = []
        calls: list[ExtractedCall] = []

        in_import_block = False
        for idx, raw in enumerate(lines):
            ln = idx + 1
            s = raw.strip()
            if s.startswith("import ("):
                in_import_block = True
                continue
            if in_import_block:
                if s == ")":
                    in_import_block = False
                    continue
                m_i = re.match(r'^(?:(\w+)\s+)?"([^"]+)"', s)
                if m_i:
                    imports.append(ExtractedImport(module_spec=m_i.group(2), alias=m_i.group(1), line_no=ln))
                continue
            m_si = re.match(r'^import\s+(?:(\w+)\s+)?"([^"]+)"', s)
            if m_si:
                imports.append(ExtractedImport(module_spec=m_si.group(2), alias=m_si.group(1), line_no=ln))
                continue

            m_type = re.match(r"^type\s+(\w+)\s+(struct|interface)\s*\{", s)
            if m_type:
                tname, kw = m_type.groups()
                end_ln = _find_brace_block_end(lines, idx)
                decls.append(
                    ExtractedDecl(
                        kind=NodeKind.INTERFACE if kw == "interface" else NodeKind.CLASS,
                        name=tname,
                        qualified_name=f"{mod}.{tname}",
                        start_line=ln,
                        end_line=end_ln,
                        signature=s.rstrip("{").strip(),
                        parent_qualified_name=mod,
                        is_exported=tname[0].isupper(),
                    )
                )
                continue

            m_alias = re.match(r"^type\s+(\w+)\s*(?:=\s*)?([A-Za-z0-9_\*\[\]\.]+)$", s)
            if m_alias:
                aname = m_alias.group(1)
                decls.append(
                    ExtractedDecl(
                        kind=NodeKind.TYPE_ALIAS,
                        name=aname,
                        qualified_name=f"{mod}.{aname}",
                        start_line=ln,
                        end_line=ln,
                        signature=s,
                        parent_qualified_name=mod,
                        is_exported=aname[0].isupper(),
                    )
                )
                continue

            m_fn = re.match(r"^func\s+(?:\(\s*\w+\s+\*?(\w+)\s*\)\s+)?(\w+)\s*(?:\[[^\]]+\])?\s*\(", s)
            if m_fn:
                recv, fname = m_fn.groups()
                end_ln = _find_brace_block_end(lines, idx)
                fq = f"{mod}.{recv}.{fname}" if recv else f"{mod}.{fname}"
                decls.append(
                    ExtractedDecl(
                        kind=NodeKind.METHOD if recv else (NodeKind.TEST if fname.startswith(("Test", "Benchmark")) else NodeKind.FUNCTION),
                        name=fname,
                        qualified_name=fq,
                        start_line=ln,
                        end_line=end_ln,
                        signature=s.rstrip("{").strip(),
                        parent_qualified_name=f"{mod}.{recv}" if recv else mod,
                        is_exported=fname[0].isupper(),
                    )
                )
                calls.extend(_extract_calls_from_span(lines, ln, end_ln, fq, fname))

        return FileParseResult(
            relative_path=relative_path,
            language=language,
            file_sha256=file_sha256,
            declarations=tuple(decls),
            imports=tuple(imports),
            calls=tuple(calls),
        )


class RustAdapter:
    """Structural adapter for Rust structs, traits, enums, impl blocks, fns, and use imports."""

    @property
    def supported_languages(self) -> tuple[str, ...]:
        return ("rust",)

    def parse_file(
        self,
        *,
        relative_path: str,
        language: str,
        source_text: str,
        file_sha256: str,
    ) -> FileParseResult:
        lines = source_text.splitlines()
        mod = _mod_stem(relative_path)
        decls: list[ExtractedDecl] = []
        imports: list[ExtractedImport] = []
        calls: list[ExtractedCall] = []
        inheritances: list[ExtractedInheritance] = []

        exports: list[ExtractedExport] = []
        active_impl: tuple[str, int] | None = None
        next_is_test = False

        for idx, raw in enumerate(lines):
            ln = idx + 1
            s = raw.strip()
            if active_impl is not None and ln > active_impl[1]:
                active_impl = None
            if s.startswith("#[test]") or s.startswith("#[tokio::test]"):
                next_is_test = True
                continue

            m_use = re.match(r"^(pub(?:\([^)]+\))?\s+)?use\s+([^;]+);", s)
            if m_use:
                is_pub, spec = bool(m_use.group(1)), m_use.group(2).strip()
                imports.append(
                    ExtractedImport(
                        module_spec=spec,
                        is_relative=spec.startswith(("crate::", "super::", "self::")),
                        is_wildcard=spec.endswith("::*"),
                        line_no=ln,
                    )
                )
                if is_pub:
                    exports.append(
                        ExtractedExport(
                            exported_name=spec.split("::")[-1],
                            reexport_source=spec,
                            is_star=spec.endswith("::*"),
                            line_no=ln,
                        )
                    )
                continue

            m_mac = re.match(r"^macro_rules!\s+(\w+)", s)
            if m_mac:
                mname = m_mac.group(1)
                end_ln = _find_brace_block_end(lines, idx)
                decls.append(
                    ExtractedDecl(
                        kind=NodeKind.FUNCTION,
                        name=mname,
                        qualified_name=f"{mod}.{mname}",
                        start_line=ln,
                        end_line=end_ln,
                        signature=f"macro_rules! {mname}",
                        parent_qualified_name=mod,
                    )
                )
                continue

            m_ty = re.match(r"^(?:pub(?:\([^)]+\))?\s+)?(struct|trait|enum)\s+(\w+)", s)
            if m_ty:
                kw, name = m_ty.groups()
                end_ln = _find_brace_block_end(lines, idx)
                kind = NodeKind.INTERFACE if kw == "trait" else (NodeKind.ENUM if kw == "enum" else NodeKind.CLASS)
                decls.append(
                    ExtractedDecl(
                        kind=kind,
                        name=name,
                        qualified_name=f"{mod}.{name}",
                        start_line=ln,
                        end_line=end_ln,
                        signature=s.rstrip("{").strip(),
                        parent_qualified_name=mod,
                        is_exported=s.startswith("pub"),
                    )
                )
                continue

            m_impl_trait = re.match(r"^impl(?:<[^>]+>)?\s+(\w+)(?:<[^>]+>)?\s+for\s+(\w+)", s)
            if m_impl_trait:
                trait_n, target_n = m_impl_trait.groups()
                inheritances.append(
                    ExtractedInheritance(f"{mod}.{target_n}", trait_n, is_implements=True, line_no=ln)
                )
                active_impl = (target_n, _find_brace_block_end(lines, idx))
                continue

            m_impl_inherent = re.match(r"^impl(?:<[^>]+>)?\s+(\w+)(?:<[^>]+>)?\s*\{", s)
            if m_impl_inherent:
                active_impl = (m_impl_inherent.group(1), _find_brace_block_end(lines, idx))
                continue

            m_fn = re.match(r"^(?:pub(?:\([^)]+\))?\s+)?(?:async\s+)?fn\s+(\w+)\s*(?:<[^>]+>)?\s*\(", s)
            if m_fn:
                fname = m_fn.group(1)
                end_ln = _find_brace_block_end(lines, idx)
                if active_impl is not None:
                    parent_q = f"{mod}.{active_impl[0]}"
                    fq = f"{parent_q}.{fname}"
                    fkind = NodeKind.TEST if next_is_test else NodeKind.METHOD
                else:
                    parent_q = mod
                    fq = f"{mod}.{fname}"
                    fkind = NodeKind.TEST if next_is_test else NodeKind.FUNCTION
                next_is_test = False
                decls.append(
                    ExtractedDecl(
                        kind=fkind,
                        name=fname,
                        qualified_name=fq,
                        start_line=ln,
                        end_line=end_ln,
                        signature=s.rstrip("{").strip(),
                        parent_qualified_name=parent_q,
                        is_exported=s.startswith("pub"),
                    )
                )
                calls.extend(_extract_calls_from_span(lines, ln, end_ln, fq, fname))

        return FileParseResult(
            relative_path=relative_path,
            language=language,
            file_sha256=file_sha256,
            declarations=tuple(decls),
            imports=tuple(imports),
            exports=tuple(exports),
            calls=tuple(calls),
            inheritances=tuple(inheritances),
        )


class CStyleOOPAdapter:
    """Isolated structural adapter for Java, C#, Kotlin, Swift, C, C++, and PHP."""

    def __init__(self, languages: tuple[str, ...]) -> None:
        self._langs = languages

    @property
    def supported_languages(self) -> tuple[str, ...]:
        return self._langs

    def parse_file(
        self,
        *,
        relative_path: str,
        language: str,
        source_text: str,
        file_sha256: str,
    ) -> FileParseResult:
        lines = source_text.splitlines()
        mod = _mod_stem(relative_path)
        decls: list[ExtractedDecl] = []
        imports: list[ExtractedImport] = []
        calls: list[ExtractedCall] = []
        inheritances: list[ExtractedInheritance] = []

        class_stack: list[tuple[str, int]] = []
        next_is_test = False

        for idx, raw in enumerate(lines):
            ln = idx + 1
            s = raw.strip()
            while class_stack and ln > class_stack[-1][1]:
                class_stack.pop()
            if s in ("@Test", "[Fact]", "[Test]") or s.startswith(("@Test(", "[Theory")):
                next_is_test = True
                continue

            # C/C++ #define constants
            m_def = re.match(r"^#define\s+([A-Z_][A-Z0-9_]{2,})\b", s)
            if m_def and language in ("c", "cpp"):
                decls.append(
                    ExtractedDecl(
                        kind=NodeKind.CONSTANT,
                        name=m_def.group(1),
                        qualified_name=f"{mod}.{m_def.group(1)}",
                        start_line=ln,
                        end_line=ln,
                        signature=s,
                        parent_qualified_name=mod,
                    )
                )
                continue

            # Imports across Java/Kotlin/Swift/C#/C/C++/PHP
            m_imp = (
                re.match(r"^(?:import|using)\s+(?:static\s+)?([A-Za-z0-9_.*\\]+)\s*;?", s)
                or re.match(r'^#include\s+[<"]([^>"]+)[>"]', s)
                or re.match(r"^use\s+([A-Za-z0-9_\\]+)(?:\s+as\s+(\w+))?\s*;", s)
            )
            if m_imp:
                spec = m_imp.group(1)
                imports.append(
                    ExtractedImport(
                        module_spec=spec,
                        is_relative=spec.startswith(".") or ('"' in s and s.startswith("#include")),
                        is_wildcard=spec.endswith("*"),
                        line_no=ln,
                    )
                )
                continue

            # Classes / Interfaces / Protocols / Structs / Enums / Traits
            m_ty = re.match(
                r"^(?:(?:public|private|protected|internal|open|final|abstract|static|data|sealed)\s+)*(class|interface|protocol|struct|enum|trait|object)\s+(\w+)(?:<[^>]+>)?(?:\s*(?::|extends)\s*([^{]+))?",
                s,
            )
            if m_ty and ("{" in s or (idx + 1 < len(lines) and "{" in lines[idx + 1])):
                kw, cname, bases_s = m_ty.groups()
                end_ln = _find_brace_block_end(lines, idx)
                qname = f"{mod}.{cname}"
                kind = (
                    NodeKind.INTERFACE
                    if kw in ("interface", "protocol", "trait")
                    else (NodeKind.ENUM if kw == "enum" else NodeKind.CLASS)
                )
                decls.append(
                    ExtractedDecl(
                        kind=kind,
                        name=cname,
                        qualified_name=qname,
                        start_line=ln,
                        end_line=end_ln,
                        signature=s.rstrip("{").strip(),
                        parent_qualified_name=mod,
                    )
                )
                if bases_s:
                    for part in re.split(r",|\bimplements\b|\bextends\b", bases_s):
                        bn = part.strip().split("<")[0].split("(")[0].strip().split()[-1] if part.strip() else ""
                        if bn and bn not in ("public", "private", "protected"):
                            inheritances.append(
                                ExtractedInheritance(
                                    qname, bn, is_implements=("implements" in bases_s), line_no=ln
                                )
                            )
                class_stack.append((qname, end_ln))
                continue

            # Functions / Methods (Kotlin `fun`, Swift `func`, PHP `function`, Java/C#/C/C++ typed sigs)
            m_fn = (
                re.match(r"^(?:(?:public|private|protected|internal|override|static|suspend|open|final)\s+)*(?:fun|func|function)\s+(\w+)\s*(?:<[^>]+>)?\s*\(", s)
                or re.match(
                    r"^(?:(?:public|private|protected|internal|static|virtual|override|async|inline|const)\s+)*[A-Za-z_][A-Za-z0-9_<>,\s\*&:\[\]?]*\s+(\w+)\s*\([^;]*\)\s*(?:const\s*)?(?:throws\s+[\w,\s]+)?\{",
                    s,
                )
            )
            if m_fn and m_fn.group(1) not in _CALL_KEYWORDS:
                fname = m_fn.group(1)
                end_ln = _find_brace_block_end(lines, idx)
                parent_q = class_stack[-1][0] if class_stack else mod
                fq = f"{parent_q}.{fname}"
                if next_is_test or (language == "swift" and fname.startswith("test")):
                    fkind = NodeKind.TEST
                elif class_stack:
                    fkind = NodeKind.METHOD
                else:
                    fkind = NodeKind.FUNCTION
                next_is_test = False
                decls.append(
                    ExtractedDecl(
                        kind=fkind,
                        name=fname,
                        qualified_name=fq,
                        start_line=ln,
                        end_line=end_ln,
                        signature=s.rstrip("{").strip(),
                        parent_qualified_name=parent_q,
                    )
                )
                calls.extend(_extract_calls_from_span(lines, ln, end_ln, fq, fname))

        return FileParseResult(
            relative_path=relative_path,
            language=language,
            file_sha256=file_sha256,
            declarations=tuple(decls),
            imports=tuple(imports),
            calls=tuple(calls),
            inheritances=tuple(inheritances),
        )


class RubyAdapter:
    """Structural adapter for Ruby modules, classes, methods, requires, and inheritance."""

    @property
    def supported_languages(self) -> tuple[str, ...]:
        return ("ruby",)

    def parse_file(
        self,
        *,
        relative_path: str,
        language: str,
        source_text: str,
        file_sha256: str,
    ) -> FileParseResult:
        lines = source_text.splitlines()
        mod = _mod_stem(relative_path)
        decls: list[ExtractedDecl] = []
        imports: list[ExtractedImport] = []
        calls: list[ExtractedCall] = []
        inheritances: list[ExtractedInheritance] = []

        for idx, raw in enumerate(lines):
            ln = idx + 1
            s = raw.strip()
            m_req = re.match(r"""^(require_relative|require)\s+['"]([^'"]+)['"]""", s)
            if m_req:
                imports.append(
                    ExtractedImport(
                        module_spec=m_req.group(2),
                        is_relative=(m_req.group(1) == "require_relative"),
                        line_no=ln,
                    )
                )
                continue
            m_cls = re.match(r"^(class|module)\s+([A-Za-z0-9_:]+)(?:\s*<\s*([A-Za-z0-9_:]+))?", s)
            if m_cls:
                kw, cname, base = m_cls.groups()
                qname = f"{mod}.{cname}"
                decls.append(
                    ExtractedDecl(
                        kind=NodeKind.CLASS if kw == "class" else NodeKind.MODULE,
                        name=cname,
                        qualified_name=qname,
                        start_line=ln,
                        end_line=len(lines),
                        signature=s,
                        parent_qualified_name=mod,
                    )
                )
                if base:
                    inheritances.append(ExtractedInheritance(qname, base, is_implements=False, line_no=ln))
                continue
            m_def = re.match(r"^def\s+(?:self\.)?([A-Za-z_][A-Za-z0-9_!?=]*)", s)
            if m_def:
                fname = m_def.group(1)
                fq = f"{mod}.{fname}"
                end_ln = ln
                for j in range(idx + 1, len(lines)):
                    if lines[j].strip() == "end":
                        end_ln = j + 1
                        break
                decls.append(
                    ExtractedDecl(
                        kind=NodeKind.CONSTRUCTOR if fname == "initialize" else NodeKind.METHOD,
                        name=fname,
                        qualified_name=fq,
                        start_line=ln,
                        end_line=end_ln,
                        signature=s,
                        parent_qualified_name=mod,
                    )
                )
                calls.extend(_extract_calls_from_span(lines, ln, end_ln, fq, fname))

        return FileParseResult(
            relative_path=relative_path,
            language=language,
            file_sha256=file_sha256,
            declarations=tuple(decls),
            imports=tuple(imports),
            calls=tuple(calls),
            inheritances=tuple(inheritances),
        )
