"""Python AST LanguageAdapter with Tree-sitter Python error-recovery fallback (v2.5).

Uses Python stdlib `ast` for valid Python (fast, full PEP 695 & signature support),
and automatically falls back to `tree-sitter-python` CST recovery whenever a file
contains syntax errors (e.g., partial edits) so valid sibling declarations and
imports are still extracted alongside the reported `parse_errors`.
"""

from __future__ import annotations

import ast
import warnings

try:
    import tree_sitter as _ts
    import tree_sitter_python as _ts_py

    _TS_PY_LANGUAGE: _ts.Language | None = _ts.Language(_ts_py.language())
except Exception:  # pragma: no cover - optional fallback
    _ts = None  # type: ignore[assignment]
    _TS_PY_LANGUAGE = None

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

_HTTP_ROUTE_DECS = frozenset({"get", "post", "put", "delete", "patch", "route", "api_view"})


def _module_prefix(relative_path: str) -> str:
    clean = relative_path.replace("\\", "/").removesuffix(".py").removesuffix(".pyi")
    if clean.endswith("/__init__"):
        clean = clean[: -len("/__init__")]
    return clean.replace("/", ".")


def _expr_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = _expr_name(node.value)
        return f"{base}.{node.attr}" if base else node.attr
    if isinstance(node, ast.Subscript):
        return _expr_name(node.value)
    return ""


class PythonAdapter:
    """Extracts Python declarations, imports, exports, calls, inheritance, and routes via ast."""

    @property
    def supported_languages(self) -> tuple[str, ...]:
        return ("python",)

    def parse_file(
        self,
        *,
        relative_path: str,
        language: str,
        source_text: str,
        file_sha256: str,
    ) -> FileParseResult:
        mod_name = _module_prefix(relative_path)
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", SyntaxWarning)
                tree = ast.parse(source_text, filename=relative_path)
        except SyntaxError as exc:
            err_msg = f"SyntaxError line {exc.lineno}: {exc.msg}"
            if _TS_PY_LANGUAGE is not None and _ts is not None:
                return self._parse_with_tree_sitter_recovery(
                    relative_path=relative_path,
                    language=language,
                    source_text=source_text,
                    file_sha256=file_sha256,
                    mod_name=mod_name,
                    parse_error=err_msg,
                )
            return FileParseResult(
                relative_path=relative_path,
                language=language,
                file_sha256=file_sha256,
                parse_errors=(err_msg,),
            )

        decls: list[ExtractedDecl] = []
        imports: list[ExtractedImport] = []
        exports: list[ExtractedExport] = []
        calls: list[ExtractedCall] = []
        inheritances: list[ExtractedInheritance] = []
        routes: list[ExtractedRoute] = []

        # Collect __all__ exports if defined
        for stmt in tree.body:
            if isinstance(stmt, ast.Assign):
                for tgt in stmt.targets:
                    if isinstance(tgt, ast.Name) and tgt.id == "__all__":
                        if isinstance(stmt.value, (ast.List, ast.Tuple, ast.Set)):
                            for elt in stmt.value.elts:
                                if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                                    exports.append(
                                        ExtractedExport(
                                            exported_name=elt.value,
                                            local_name=elt.value,
                                            line_no=getattr(stmt, "lineno", 1),
                                        )
                                    )
                    elif isinstance(tgt, ast.Name) and tgt.id.isupper() and len(tgt.id) >= 2:
                        decls.append(
                            ExtractedDecl(
                                kind=NodeKind.CONSTANT,
                                name=tgt.id,
                                qualified_name=f"{mod_name}.{tgt.id}",
                                start_line=getattr(stmt, "lineno", 1),
                                end_line=getattr(stmt, "end_lineno", getattr(stmt, "lineno", 1)),
                                parent_qualified_name=mod_name,
                            )
                        )
            elif isinstance(stmt, ast.TypeAlias):  # Python 3.12+ `type X = ...`
                tname = stmt.name.id
                decls.append(
                    ExtractedDecl(
                        kind=NodeKind.TYPE_ALIAS,
                        name=tname,
                        qualified_name=f"{mod_name}.{tname}",
                        start_line=getattr(stmt, "lineno", 1),
                        end_line=getattr(stmt, "end_lineno", getattr(stmt, "lineno", 1)),
                        parent_qualified_name=mod_name,
                    )
                )

        def _extract_calls_in_body(body_nodes: list[ast.stmt], caller_qname: str) -> None:
            for stmt in body_nodes:
                for sub in ast.walk(stmt):
                    if sub is not stmt and isinstance(
                        sub, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
                    ):
                        continue
                    if isinstance(sub, ast.Call):
                        ln = getattr(sub, "lineno", 1)
                        if isinstance(sub.func, ast.Name):
                            cname = sub.func.id
                            calls.append(
                                ExtractedCall(
                                    caller_qualified_name=caller_qname,
                                    callee_name=cname,
                                    is_constructor=bool(cname and cname[0].isupper()),
                                    line_no=ln,
                                )
                            )
                        elif isinstance(sub.func, ast.Attribute):
                            recv = _expr_name(sub.func.value)
                            attr = sub.func.attr
                            # Detect dynamic import_module("...")
                            if attr == "import_module" and sub.args:
                                a0 = sub.args[0]
                                if isinstance(a0, ast.Constant) and isinstance(a0.value, str):
                                    imports.append(
                                        ExtractedImport(
                                            module_spec=a0.value,
                                            is_dynamic=True,
                                            line_no=ln,
                                        )
                                    )
                            calls.append(
                                ExtractedCall(
                                    caller_qualified_name=caller_qname,
                                    callee_name=attr,
                                    receiver_name=recv or None,
                                    is_constructor=bool(attr and attr[0].isupper()),
                                    line_no=ln,
                                )
                            )

        def _visit_block(stmts: list[ast.stmt], scope_qname: str, in_class: bool = False) -> None:
            for node in stmts:
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        imports.append(
                            ExtractedImport(
                                module_spec=alias.name,
                                alias=alias.asname,
                                line_no=getattr(node, "lineno", 1),
                            )
                        )
                elif isinstance(node, ast.ImportFrom):
                    mod = node.module or ""
                    is_star = any(a.name == "*" for a in node.names)
                    names = tuple(a.asname or a.name for a in node.names if a.name != "*")
                    imports.append(
                        ExtractedImport(
                            module_spec=mod,
                            imported_names=names,
                            is_relative=(node.level > 0),
                            relative_level=node.level,
                            is_wildcard=is_star,
                            line_no=getattr(node, "lineno", 1),
                        )
                    )
                elif isinstance(node, ast.ClassDef):
                    qname = f"{scope_qname}.{node.name}"
                    bases = [_expr_name(b) for b in node.bases if _expr_name(b)]
                    is_proto = any(b.endswith(("Protocol", "ABC")) for b in bases)
                    is_enum = any(b.endswith(("Enum", "IntEnum", "StrEnum")) for b in bases)
                    ckind = (
                        NodeKind.INTERFACE
                        if is_proto
                        else (NodeKind.ENUM if is_enum else NodeKind.CLASS)
                    )
                    decs = tuple(_expr_name(d.func if isinstance(d, ast.Call) else d) for d in node.decorator_list)
                    decls.append(
                        ExtractedDecl(
                            kind=ckind,
                            name=node.name,
                            qualified_name=qname,
                            start_line=node.lineno,
                            end_line=getattr(node, "end_lineno", node.lineno),
                            start_col=node.col_offset,
                            signature=f"class {node.name}({', '.join(bases)}):" if bases else f"class {node.name}:",
                            parent_qualified_name=scope_qname,
                            decorators=decs,
                        )
                    )
                    for base in bases:
                        inheritances.append(
                            ExtractedInheritance(
                                child_qualified_name=qname,
                                parent_name=base,
                                is_implements=base.endswith("Protocol"),
                                line_no=node.lineno,
                            )
                        )
                    _visit_block(node.body, qname, in_class=True)
                elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    qname = f"{scope_qname}.{node.name}"
                    decs = tuple(_expr_name(d.func if isinstance(d, ast.Call) else d) for d in node.decorator_list)
                    if in_class and node.name == "__init__":
                        fkind = NodeKind.CONSTRUCTOR
                    elif in_class and any(d.endswith("property") for d in decs):
                        fkind = NodeKind.PROPERTY
                    elif node.name.startswith("test_"):
                        fkind = NodeKind.TEST
                    elif in_class:
                        fkind = NodeKind.METHOD
                    else:
                        fkind = NodeKind.FUNCTION
                    prefix = "async def" if isinstance(node, ast.AsyncFunctionDef) else "def"
                    try:
                        args_s = ast.unparse(node.args)
                        ret_s = f" -> {ast.unparse(node.returns)}" if node.returns else ""
                        sig = f"{prefix} {node.name}({args_s}){ret_s}:"
                    except Exception:
                        sig = f"{prefix} {node.name}(...):"
                    decls.append(
                        ExtractedDecl(
                            kind=fkind,
                            name=node.name,
                            qualified_name=qname,
                            start_line=node.lineno,
                            end_line=getattr(node, "end_lineno", node.lineno),
                            start_col=node.col_offset,
                            signature=sig,
                            parent_qualified_name=scope_qname,
                            decorators=decs,
                        )
                    )
                    # Check route decorators
                    for d in node.decorator_list:
                        if isinstance(d, ast.Call):
                            dname = _expr_name(d.func).split(".")[-1].lower()
                            if dname in _HTTP_ROUTE_DECS and d.args:
                                a0 = d.args[0]
                                if isinstance(a0, ast.Constant) and isinstance(a0.value, str):
                                    routes.append(
                                        ExtractedRoute(
                                            method=dname.upper(),
                                            path=a0.value,
                                            handler_qualified_name=qname,
                                            line_no=getattr(d, "lineno", node.lineno),
                                        )
                                    )
                    _extract_calls_in_body(node.body, qname)
                    _visit_block(node.body, qname, in_class=False)

        _visit_block(tree.body, mod_name, in_class=False)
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

    def _parse_with_tree_sitter_recovery(
        self,
        *,
        relative_path: str,
        language: str,
        source_text: str,
        file_sha256: str,
        mod_name: str,
        parse_error: str,
    ) -> FileParseResult:
        """Recover valid declarations and imports from syntax-broken Python via tree-sitter."""
        assert _ts is not None and _TS_PY_LANGUAGE is not None
        src_bytes = source_text.encode("utf-8", errors="replace")
        parser = _ts.Parser(_TS_PY_LANGUAGE)
        tree = parser.parse(src_bytes)

        decls: list[ExtractedDecl] = []
        imports: list[ExtractedImport] = []

        def _text(node: _ts.Node) -> str:
            return src_bytes[node.start_byte : node.end_byte].decode("utf-8", errors="replace")

        def _walk(node: _ts.Node, scope_qname: str, in_class: bool = False) -> None:
            ntype = node.type
            if ntype == "class_definition":
                name_nd = node.child_by_field_name("name")
                if name_nd is not None:
                    cname = _text(name_nd).strip()
                    if cname:
                        qname = f"{scope_qname}.{cname}"
                        decls.append(
                            ExtractedDecl(
                                kind=NodeKind.CLASS,
                                name=cname,
                                qualified_name=qname,
                                start_line=node.start_point.row + 1,
                                end_line=node.end_point.row + 1,
                                start_col=node.start_point.column,
                                signature=f"class {cname}:",
                                parent_qualified_name=scope_qname,
                            )
                        )
                        body = node.child_by_field_name("body")
                        if body is not None:
                            for ch in body.children:
                                _walk(ch, qname, in_class=True)
                        return
            elif ntype == "function_definition":
                name_nd = node.child_by_field_name("name")
                if name_nd is not None:
                    fname = _text(name_nd).strip()
                    if fname:
                        qname = f"{scope_qname}.{fname}"
                        if in_class and fname == "__init__":
                            fkind = NodeKind.CONSTRUCTOR
                        elif fname.startswith("test_"):
                            fkind = NodeKind.TEST
                        elif in_class:
                            fkind = NodeKind.METHOD
                        else:
                            fkind = NodeKind.FUNCTION
                        decls.append(
                            ExtractedDecl(
                                kind=fkind,
                                name=fname,
                                qualified_name=qname,
                                start_line=node.start_point.row + 1,
                                end_line=node.end_point.row + 1,
                                start_col=node.start_point.column,
                                signature=f"def {fname}(...):",
                                parent_qualified_name=scope_qname,
                            )
                        )
                        body = node.child_by_field_name("body")
                        if body is not None:
                            for ch in body.children:
                                _walk(ch, qname, in_class=False)
                        return
            elif ntype == "import_statement":
                txt = _text(node).strip()
                if txt.startswith("import "):
                    for part in txt[7:].split(","):
                        seg = part.strip().split(" as ")
                        mod_spec = seg[0].strip()
                        alias = seg[1].strip() if len(seg) > 1 else None
                        if mod_spec:
                            imports.append(
                                ExtractedImport(
                                    module_spec=mod_spec,
                                    alias=alias,
                                    line_no=node.start_point.row + 1,
                                )
                            )
                return
            elif ntype == "import_from_statement":
                txt = _text(node).strip()
                if txt.startswith("from ") and " import " in txt:
                    left, right = txt[5:].split(" import ", 1)
                    left = left.strip()
                    rel_lvl = len(left) - len(left.lstrip("."))
                    mod_spec = left.lstrip(".")
                    names = tuple(
                        p.strip().split(" as ")[-1].strip()
                        for p in right.strip("() ").split(",")
                        if p.strip() and p.strip() != "*"
                    )
                    imports.append(
                        ExtractedImport(
                            module_spec=mod_spec,
                            imported_names=names,
                            is_relative=(rel_lvl > 0),
                            relative_level=rel_lvl,
                            is_wildcard=("*" in right),
                            line_no=node.start_point.row + 1,
                        )
                    )
                return

            for ch in node.children:
                _walk(ch, scope_qname, in_class=in_class)

        _walk(tree.root_node, mod_name, in_class=False)

        # If an unclosed delimiter (e.g. `(`) suppressed INDENT in tree-sitter-python,
        # recover valid column-0 top-level class/def blocks cleanly via tree-sitter per block.
        if tree.root_node.has_error:
            recovered_starts = {d.start_line for d in decls}
            lines = source_text.splitlines()
            block_starts = [
                i
                for i, ln in enumerate(lines)
                if ln.startswith(("class ", "def ", "async def "))
            ]
            for b_idx, start_i in enumerate(block_starts):
                if (start_i + 1) in recovered_starts:
                    continue
                end_i = block_starts[b_idx + 1] if b_idx + 1 < len(block_starts) else len(lines)
                chunk = "\n".join(lines[start_i:end_i]) + "\n"
                try:
                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore", SyntaxWarning)
                        sub_tree = ast.parse(chunk, filename=relative_path)
                except SyntaxError:
                    continue
                # Adjust line numbers by start_i and extract declarations via tree-sitter on valid chunk
                c_bytes = chunk.encode("utf-8", errors="replace")
                c_tree = parser.parse(c_bytes)
                if not c_tree.root_node.has_error:
                    sub_decls: list[ExtractedDecl] = []

                    def _collect_sub(nd: _ts.Node, scope_q: str, in_cls: bool = False) -> None:
                        if nd.type == "class_definition":
                            n_nd = nd.child_by_field_name("name")
                            if n_nd is not None:
                                cn = c_bytes[n_nd.start_byte : n_nd.end_byte].decode("utf-8", errors="replace").strip()
                                if cn:
                                    qn = f"{scope_q}.{cn}"
                                    sub_decls.append(
                                        ExtractedDecl(
                                            kind=NodeKind.CLASS,
                                            name=cn,
                                            qualified_name=qn,
                                            start_line=start_i + nd.start_point.row + 1,
                                            end_line=start_i + nd.end_point.row + 1,
                                            start_col=nd.start_point.column,
                                            signature=f"class {cn}:",
                                            parent_qualified_name=scope_q,
                                        )
                                    )
                                    bd = nd.child_by_field_name("body")
                                    if bd is not None:
                                        for ch in bd.children:
                                            _collect_sub(ch, qn, in_cls=True)
                                    return
                        elif nd.type == "function_definition":
                            n_nd = nd.child_by_field_name("name")
                            if n_nd is not None:
                                fn = c_bytes[n_nd.start_byte : n_nd.end_byte].decode("utf-8", errors="replace").strip()
                                if fn:
                                    qn = f"{scope_q}.{fn}"
                                    fk = (
                                        NodeKind.CONSTRUCTOR
                                        if in_cls and fn == "__init__"
                                        else (NodeKind.TEST if fn.startswith("test_") else (NodeKind.METHOD if in_cls else NodeKind.FUNCTION))
                                    )
                                    sub_decls.append(
                                        ExtractedDecl(
                                            kind=fk,
                                            name=fn,
                                            qualified_name=qn,
                                            start_line=start_i + nd.start_point.row + 1,
                                            end_line=start_i + nd.end_point.row + 1,
                                            start_col=nd.start_point.column,
                                            signature=f"def {fn}(...):",
                                            parent_qualified_name=scope_q,
                                        )
                                    )
                                    return
                        for ch in nd.children:
                            _collect_sub(ch, scope_q, in_cls=in_cls)

                    _collect_sub(c_tree.root_node, mod_name, in_cls=False)
                    decls.extend(sub_decls)

        return FileParseResult(
            relative_path=relative_path,
            language=language,
            file_sha256=file_sha256,
            declarations=tuple(decls),
            imports=tuple(imports),
            parse_errors=(parse_error,),
        )
