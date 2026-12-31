"""Corpus-wide Cross-File Symbol, Import, Export, Call, Inheritance & Override Resolver.

Resolves real declarations across all 14 supported languages, separates external
dependencies from unresolved internal imports, respects lexical/import scope, preserves
AMBIGUOUS/UNRESOLVED provenance (never fabricating connections), and synthesizes
OVERRIDES, IMPLEMENTS, INSTANTIATES, DECLARES_ROUTE, and TESTS edges.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path

from graphlox.product.discovery_repo import RepoDiscoveryResult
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
from graphlox.product.parsers.base import ExtractedImport, FileParseResult


def _load_tsconfig_aliases(repo_root: Path) -> tuple[str | None, dict[str, list[str]]]:
    """Read TypeScript baseUrl and compilerOptions.paths from tsconfig.json if present."""
    ts_cfg = repo_root / "tsconfig.json"
    if not ts_cfg.is_file():
        return None, {}
    try:
        raw = ts_cfg.read_text(encoding="utf-8", errors="replace")
        # Strip simple // line comments and /* */ block comments (JSONC)
        cleaned = re.sub(r"//[^\n]*", "", raw)
        cleaned = re.sub(r"/\*.*?\*/", "", cleaned, flags=re.S)
        data = json.loads(cleaned)
        comp = data.get("compilerOptions") or {}
        base_url = comp.get("baseUrl")
        paths = comp.get("paths") or {}
        if isinstance(paths, dict):
            return (
                str(base_url) if base_url else None,
                {str(k): [str(v) for v in vals] for k, vals in paths.items() if isinstance(vals, list)},
            )
    except Exception:
        pass
    return None, {}


class CrossFileResolver:
    """Builds a validated, cross-file-resolved :class:`RepoGraph` from parsed files."""

    def resolve(
        self,
        *,
        discovery: RepoDiscoveryResult,
        parse_results: dict[str, FileParseResult],
    ) -> RepoGraph:
        root = Path(discovery.repo_root).resolve()
        graph = RepoGraph(
            repo_root=str(root),
            file_hashes={f.relative_path: f.sha256 for f in discovery.files},
            build_metadata={
                "languages": dict(discovery.languages),
                "manifest_count": len(discovery.manifests),
                "skipped_count": discovery.skipped_count,
            },
        )

        # 1. Repository root & package/manifest nodes
        repo_node = GraphNode(
            node_id=make_node_id(".", NodeKind.REPOSITORY, root.name),
            kind=NodeKind.REPOSITORY,
            name=root.name,
            qualified_name=root.name,
            language="multi",
            file_path=".",
        )
        graph.add_node(repo_node)

        workspace_pkg_to_root: dict[str, str] = {}
        pkg_nodes: dict[str, str] = {}
        for mf in discovery.manifests:
            cfg_id = make_node_id(mf.relative_path, NodeKind.CONFIGURATION, mf.relative_path)
            graph.add_node(
                GraphNode(
                    node_id=cfg_id,
                    kind=NodeKind.CONFIGURATION,
                    name=mf.relative_path.rsplit("/", 1)[-1],
                    qualified_name=mf.relative_path,
                    language=mf.kind,
                    file_path=mf.relative_path,
                    parent_id=repo_node.node_id,
                    metadata=(("manifest_kind", mf.kind), ("package_name", mf.package_name or "")),
                )
            )
            graph.add_edge(
                GraphEdge(
                    source_id=repo_node.node_id,
                    target_id=cfg_id,
                    kind=EdgeKind.CONTAINS,
                    evidence_type=EvidenceType.EXTRACTED,
                    source_file=mf.relative_path,
                )
            )
            if mf.package_name:
                workspace_pkg_to_root[mf.package_name] = mf.package_root
                pid = make_node_id(mf.package_root, NodeKind.PACKAGE, mf.package_name)
                pkg_nodes[mf.package_root] = pid
                graph.add_node(
                    GraphNode(
                        node_id=pid,
                        kind=NodeKind.PACKAGE,
                        name=mf.package_name,
                        qualified_name=mf.package_name,
                        language=mf.kind,
                        file_path=mf.package_root,
                        parent_id=repo_node.node_id,
                    )
                )
                graph.add_edge(
                    GraphEdge(
                        source_id=repo_node.node_id,
                        target_id=pid,
                        kind=EdgeKind.CONTAINS,
                        evidence_type=EvidenceType.EXTRACTED,
                    )
                )

        # 2. Index files & declarations
        file_node_ids: dict[str, str] = {}
        file_lang_map: dict[str, str] = {}
        file_test_map: dict[str, bool] = {}
        all_rel_paths: set[str] = set()
        # Lookup tables for cross-file resolution
        qname_to_node_id: dict[str, str] = {}
        file_decl_by_name: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
        global_decl_by_name: dict[str, list[str]] = defaultdict(list)
        class_methods: dict[str, dict[str, str]] = defaultdict(dict)  # class_id -> {method_name: method_id}
        decl_salt_counter: dict[tuple[str, str, str], int] = defaultdict(int)

        for df in discovery.files:
            rel = df.relative_path
            all_rel_paths.add(rel)
            file_lang_map[rel] = df.language
            file_test_map[rel] = df.is_test
            fid = make_node_id(rel, NodeKind.FILE, rel)
            file_node_ids[rel] = fid
            parent_pkg = pkg_nodes.get(df.package_root, repo_node.node_id)
            graph.add_node(
                GraphNode(
                    node_id=fid,
                    kind=NodeKind.FILE,
                    name=rel.rsplit("/", 1)[-1],
                    qualified_name=rel,
                    language=df.language,
                    file_path=rel,
                    file_sha256=df.sha256,
                    parent_id=parent_pkg,
                    metadata=(("is_test", df.is_test), ("package_root", df.package_root)),
                )
            )
            graph.add_edge(
                GraphEdge(
                    source_id=parent_pkg,
                    target_id=fid,
                    kind=EdgeKind.CONTAINS,
                    evidence_type=EvidenceType.EXTRACTED,
                    source_file=rel,
                )
            )

            pr = parse_results.get(rel)
            if pr is None:
                continue
            for decl in pr.declarations:
                salt_key = (rel, decl.kind.value, decl.qualified_name)
                occ = decl_salt_counter[salt_key]
                decl_salt_counter[salt_key] += 1
                salt = f"dup{occ}" if occ > 0 else ""
                nid = make_node_id(rel, decl.kind, decl.qualified_name, salt=salt)
                parent_nid = (
                    qname_to_node_id.get(decl.parent_qualified_name, fid)
                    if decl.parent_qualified_name
                    else fid
                )
                graph.add_node(
                    GraphNode(
                        node_id=nid,
                        kind=decl.kind,
                        name=decl.name,
                        qualified_name=decl.qualified_name,
                        language=df.language,
                        file_path=rel,
                        start_line=decl.start_line,
                        end_line=decl.end_line,
                        start_col=decl.start_col,
                        end_col=decl.end_col,
                        file_sha256=df.sha256,
                        signature=decl.signature,
                        parent_id=parent_nid,
                        metadata=(
                            ("decorators", list(decl.decorators)),
                            ("is_exported", decl.is_exported),
                        ),
                    )
                )
                graph.add_edge(
                    GraphEdge(
                        source_id=parent_nid,
                        target_id=nid,
                        kind=EdgeKind.CONTAINS,
                        evidence_type=EvidenceType.EXTRACTED,
                        source_file=rel,
                        line_no=decl.start_line,
                    )
                )
                graph.add_edge(
                    GraphEdge(
                        source_id=fid,
                        target_id=nid,
                        kind=EdgeKind.DEFINES,
                        evidence_type=EvidenceType.EXTRACTED,
                        source_file=rel,
                        line_no=decl.start_line,
                    )
                )
                qname_to_node_id[decl.qualified_name] = nid
                file_decl_by_name[rel][decl.name].append(nid)
                global_decl_by_name[decl.name].append(nid)
                if decl.kind in (NodeKind.METHOD, NodeKind.CONSTRUCTOR) and parent_nid != fid:
                    class_methods[parent_nid][decl.name] = nid

            # Routes
            for rt in pr.routes:
                rid = make_node_id(rel, NodeKind.ROUTE, f"{rt.method}:{rt.path}")
                graph.add_node(
                    GraphNode(
                        node_id=rid,
                        kind=NodeKind.ROUTE,
                        name=f"{rt.method} {rt.path}",
                        qualified_name=f"{rt.method}:{rt.path}",
                        language=df.language,
                        file_path=rel,
                        start_line=rt.line_no,
                        end_line=rt.line_no,
                        file_sha256=df.sha256,
                        parent_id=fid,
                    )
                )
                handler_id = qname_to_node_id.get(rt.handler_qualified_name, fid)
                graph.add_edge(
                    GraphEdge(
                        source_id=handler_id,
                        target_id=rid,
                        kind=EdgeKind.DECLARES_ROUTE,
                        evidence_type=EvidenceType.EXTRACTED,
                        source_file=rel,
                        line_no=rt.line_no,
                    )
                )

        # Build module-path lookup index for fast import resolution
        ts_base_url, ts_paths = _load_tsconfig_aliases(root)
        py_mod_to_file: dict[str, str] = {}
        stem_to_files: dict[str, list[str]] = defaultdict(list)
        for rel in all_rel_paths:
            no_ext = rel.rsplit(".", 1)[0]
            stem_to_files[no_ext].append(rel)
            if rel.endswith((".py", ".pyi")):
                mod = no_ext[:-9] if no_ext.endswith("/__init__") else no_ext
                py_mod_to_file[mod.replace("/", ".")] = rel
                if mod.startswith("src/"):
                    py_mod_to_file[mod[4:].replace("/", ".")] = rel
            if no_ext.endswith("/index"):
                stem_to_files[no_ext[:-6]].append(rel)

        def _resolve_import_target_file(src_rel: str, lang: str, imp: ExtractedImport) -> str | None:
            spec = imp.module_spec.strip()
            src_dir = src_rel.rsplit("/", 1)[0] if "/" in src_rel else ""

            if lang == "python":
                if imp.is_relative:
                    parts = src_dir.split("/") if src_dir else []
                    up = max(0, imp.relative_level - 1)
                    base_parts = parts[: len(parts) - up] if up <= len(parts) else []
                    if spec:
                        base_parts.extend(spec.split("."))
                    cand_mod = ".".join(p for p in base_parts if p)
                    if cand_mod in py_mod_to_file:
                        return py_mod_to_file[cand_mod]
                if spec in py_mod_to_file:
                    return py_mod_to_file[spec]
                # Check package prefix when importing symbol as submodule
                if "." in spec:
                    parent_mod = spec.rsplit(".", 1)[0]
                    if parent_mod in py_mod_to_file:
                        return py_mod_to_file[parent_mod]
                return None

            if lang in ("javascript", "typescript", "tsx"):
                # tsconfig path alias resolution
                for alias_pat, targets in ts_paths.items():
                    prefix = alias_pat.rstrip("*")
                    if spec.startswith(prefix) and targets:
                        suffix = spec[len(prefix) :]
                        t_base = targets[0].rstrip("*")
                        joined = f"{ts_base_url.rstrip('/')}/{t_base}{suffix}" if ts_base_url else f"{t_base}{suffix}"
                        norm = Path(joined).as_posix().lstrip("./")
                        if norm in stem_to_files:
                            return stem_to_files[norm][0]
                # Workspace package resolution
                for pkg_name, pkg_root in workspace_pkg_to_root.items():
                    if spec == pkg_name or spec.startswith(pkg_name + "/"):
                        sub = spec[len(pkg_name) :].lstrip("/")
                        cand_stem = f"{pkg_root}/{sub}" if sub else f"{pkg_root}/src/index"
                        norm = Path(cand_stem).as_posix().lstrip("./")
                        if norm in stem_to_files:
                            return stem_to_files[norm][0]
                # Relative JS/TS import
                if spec.startswith("."):
                    joined = Path(src_dir, spec).as_posix()
                    # Normalize .. components
                    parts_out: list[str] = []
                    for p in joined.split("/"):
                        if p in ("", "."):
                            continue
                        if p == ".." and parts_out:
                            parts_out.pop()
                        else:
                            parts_out.append(p)
                    norm = "/".join(parts_out).rsplit(".", 1)[0] if parts_out else ""
                    if norm in stem_to_files:
                        return stem_to_files[norm][0]
                return None

            # Go / Rust / Java / C# / C / C++ / PHP / Ruby / Kotlin / Swift
            norm_spec = spec.replace("\\", "/").replace("::", "/").replace(".", "/").lstrip("./")
            if norm_spec in stem_to_files:
                return stem_to_files[norm_spec][0]
            if src_dir:
                rel_joined = Path(src_dir, spec).as_posix().rsplit(".", 1)[0].lstrip("./")
                if rel_joined in stem_to_files:
                    return stem_to_files[rel_joined][0]
            # Suffix match for Java/Go/C#/Rust package paths
            for cand_stem, files in stem_to_files.items():
                if cand_stem.endswith("/" + norm_spec) or cand_stem == norm_spec:
                    return files[0]
            return None

        # 3. Resolve imports, re-exports, external dependencies, and test-to-code edges
        file_imported_files: dict[str, set[str]] = defaultdict(set)
        file_imported_symbols: dict[str, dict[str, str]] = defaultdict(dict)  # rel -> {local_name: target_node_id}
        unresolved_internal = 0
        external_deps = 0

        for rel, pr in parse_results.items():
            src_fid = file_node_ids[rel]
            lang = file_lang_map[rel]
            for imp in pr.imports:
                target_file = _resolve_import_target_file(rel, lang, imp)
                if target_file is not None and target_file in file_node_ids:
                    tgt_fid = file_node_ids[target_file]
                    file_imported_files[rel].add(target_file)
                    graph.add_edge(
                        GraphEdge(
                            source_id=src_fid,
                            target_id=tgt_fid,
                            kind=EdgeKind.IMPORTS,
                            evidence_type=EvidenceType.RESOLVED,
                            source_file=rel,
                            line_no=imp.line_no,
                            evidence_records=(
                                EdgeEvidence(
                                    evidence_type=EvidenceType.RESOLVED,
                                    source_file=rel,
                                    line_no=imp.line_no,
                                    detail=f"import {imp.module_spec!r}",
                                ),
                            ),
                        )
                    )
                    # Bind named imported symbols directly to declarations in target_file
                    for iname in imp.imported_names:
                        cand_ids = file_decl_by_name[target_file].get(iname, [])
                        if len(cand_ids) == 1:
                            file_imported_symbols[rel][iname] = cand_ids[0]
                            graph.add_edge(
                                GraphEdge(
                                    source_id=src_fid,
                                    target_id=cand_ids[0],
                                    kind=EdgeKind.IMPORTS_FROM,
                                    evidence_type=EvidenceType.RESOLVED,
                                    source_file=rel,
                                    line_no=imp.line_no,
                                )
                            )
                    # Connect test files to production modules via TESTS edge
                    if file_test_map.get(rel) and not file_test_map.get(target_file):
                        graph.add_edge(
                            GraphEdge(
                                source_id=src_fid,
                                target_id=tgt_fid,
                                kind=EdgeKind.TESTS,
                                evidence_type=EvidenceType.RESOLVED,
                                source_file=rel,
                                line_no=imp.line_no,
                            )
                        )
                else:
                    # External dependency vs unresolved internal relative import
                    if imp.is_relative:
                        unresolved_internal += 1
                    elif imp.module_spec:
                        pkg_top = imp.module_spec.split("/")[0].split(".")[0].split("::")[0]
                        if pkg_top:
                            ext_id = make_node_id("external", NodeKind.EXTERNAL_DEPENDENCY, pkg_top)
                            if graph.get_node(ext_id) is None:
                                external_deps += 1
                                graph.add_node(
                                    GraphNode(
                                        node_id=ext_id,
                                        kind=NodeKind.EXTERNAL_DEPENDENCY,
                                        name=pkg_top,
                                        qualified_name=pkg_top,
                                        language=lang,
                                    )
                                )
                            graph.add_edge(
                                GraphEdge(
                                    source_id=src_fid,
                                    target_id=ext_id,
                                    kind=EdgeKind.DEPENDS_ON,
                                    evidence_type=EvidenceType.EXTRACTED,
                                    source_file=rel,
                                    line_no=imp.line_no,
                                )
                            )

            # Re-exports (barrel files)
            for exp in pr.exports:
                if exp.reexport_source:
                    fake_imp = ExtractedImport(
                        module_spec=exp.reexport_source,
                        is_relative=exp.reexport_source.startswith("."),
                        line_no=exp.line_no,
                    )
                    tgt_f = _resolve_import_target_file(rel, lang, fake_imp)
                    if tgt_f and tgt_f in file_node_ids:
                        graph.add_edge(
                            GraphEdge(
                                source_id=src_fid,
                                target_id=file_node_ids[tgt_f],
                                kind=EdgeKind.RE_EXPORTS,
                                evidence_type=EvidenceType.RESOLVED,
                                source_file=rel,
                                line_no=exp.line_no,
                            )
                        )

        # 4. Resolve inheritance, interface implementation, and method overrides
        resolved_parents: dict[str, list[str]] = defaultdict(list)
        for rel, pr in parse_results.items():
            for inh in pr.inheritances:
                child_id = qname_to_node_id.get(inh.child_qualified_name)
                if child_id is None:
                    continue
                base_short = inh.parent_name.split(".")[-1].split("::")[-1]
                # Scope priority: imported symbol -> same file -> imported files -> unique global
                target_id = file_imported_symbols[rel].get(base_short)
                ev_type = EvidenceType.RESOLVED
                if target_id is None:
                    same = file_decl_by_name[rel].get(base_short, [])
                    if len(same) == 1:
                        target_id = same[0]
                if target_id is None:
                    imp_cands = [
                        nid
                        for tf in file_imported_files[rel]
                        for nid in file_decl_by_name[tf].get(base_short, [])
                    ]
                    if len(imp_cands) == 1:
                        target_id = imp_cands[0]
                if target_id is None:
                    glob = global_decl_by_name.get(base_short, [])
                    if len(glob) == 1:
                        target_id = glob[0]
                        ev_type = EvidenceType.INFERRED
                if target_id is not None and target_id != child_id:
                    tgt_node = graph.get_node(target_id)
                    edge_kind = (
                        EdgeKind.IMPLEMENTS
                        if (inh.is_implements or (tgt_node and tgt_node.kind == NodeKind.INTERFACE))
                        else EdgeKind.INHERITS
                    )
                    graph.add_edge(
                        GraphEdge(
                            source_id=child_id,
                            target_id=target_id,
                            kind=edge_kind,
                            evidence_type=ev_type,
                            source_file=rel,
                            line_no=inh.line_no,
                        )
                    )
                    resolved_parents[child_id].append(target_id)

        # Synthesize OVERRIDES edges for subclass methods overriding parent methods
        for child_id, parent_ids in resolved_parents.items():
            c_methods = class_methods.get(child_id, {})
            for pid in parent_ids:
                p_methods = class_methods.get(pid, {})
                for mname, child_mid in c_methods.items():
                    if mname in p_methods and mname != "__init__":
                        graph.add_edge(
                            GraphEdge(
                                source_id=child_mid,
                                target_id=p_methods[mname],
                                kind=EdgeKind.OVERRIDES,
                                evidence_type=EvidenceType.RESOLVED,
                            )
                        )

        # 5. Scoped Call-Graph Resolution (NEVER guessing arbitrarily among ambiguous targets!)
        ambiguous_calls = 0
        for rel, pr in parse_results.items():
            for call in pr.calls:
                caller_id = qname_to_node_id.get(call.caller_qualified_name)
                if caller_id is None:
                    continue
                cname = call.callee_name
                target_id: str | None = None
                ev_type = EvidenceType.RESOLVED

                # Priority 1: explicitly imported symbol
                if cname in file_imported_symbols[rel]:
                    target_id = file_imported_symbols[rel][cname]
                # Priority 2: same-file declaration
                elif len(file_decl_by_name[rel].get(cname, [])) == 1:
                    target_id = file_decl_by_name[rel][cname][0]
                else:
                    # Priority 3: unique match in explicitly imported files
                    imp_cands = [
                        nid
                        for tf in file_imported_files[rel]
                        for nid in file_decl_by_name[tf].get(cname, [])
                    ]
                    if len(imp_cands) == 1:
                        target_id = imp_cands[0]
                    elif len(imp_cands) > 1:
                        ambiguous_calls += 1
                        continue
                    else:
                        # Priority 4: unique non-ambiguous global match (marked INFERRED)
                        glob = global_decl_by_name.get(cname, [])
                        if len(glob) == 1:
                            target_id = glob[0]
                            ev_type = EvidenceType.INFERRED
                        elif len(glob) > 1:
                            ambiguous_calls += 1
                            continue

                if target_id is not None and target_id != caller_id:
                    tgt_node = graph.get_node(target_id)
                    if call.is_indirect:
                        ekind = EdgeKind.INDIRECT_CALL
                    elif call.is_constructor or (tgt_node and tgt_node.kind == NodeKind.CLASS):
                        ekind = EdgeKind.INSTANTIATES
                    else:
                        ekind = EdgeKind.CALLS
                    graph.add_edge(
                        GraphEdge(
                            source_id=caller_id,
                            target_id=target_id,
                            kind=ekind,
                            evidence_type=ev_type,
                            confidence=1.0 if ev_type == EvidenceType.RESOLVED else 0.75,
                            source_file=rel,
                            line_no=call.line_no,
                            evidence_records=(
                                EdgeEvidence(
                                    evidence_type=ev_type,
                                    source_file=rel,
                                    line_no=call.line_no,
                                    detail=f"call {call.receiver_name + '.' if call.receiver_name else ''}{cname}()",
                                    confidence=1.0 if ev_type == EvidenceType.RESOLVED else 0.75,
                                ),
                            ),
                        )
                    )

        graph.build_metadata["unresolved_internal_imports"] = unresolved_internal
        graph.build_metadata["external_dependencies"] = external_deps
        graph.build_metadata["ambiguous_calls_skipped"] = ambiguous_calls
        return graph
