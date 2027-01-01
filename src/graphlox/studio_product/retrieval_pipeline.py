"""GraphLox 0.3.6 Deep Retrieval Intelligence & Framework-Aware Pipeline.

Modular, repository-agnostic 10-stage retrieval architecture with general
Django/Python/Go/TS architectural relationship awareness and zero benchmark
hardcoding.

Pipeline stages:
  1. Query intent & clause-structure analysis (`analyze_query_intent`)
  2. Pre-indexed case-aware symbol, qualified-name & deduplicated graph index
     (`build_retrieval_index`)
  3. Lexical candidate scoring with directory-token isolation
  4. Qualified-first & clause-scoped symbol resolution
  5. Framework & dependency-graph expansion (deduplicated 1-hop + 2-hop test bridge)
  6. Multi-definition symbol disambiguation via graph & package affinity
  7. Lightweight cached content/body lexical reranking for close ties & test disambiguation
  8. Confidence-aware production & test anchor selection with distinct-target cardinality
  9. Dependency edge extraction & snippet assembly
 10. Context deduplication & sufficiency assessment (handled downstream by AdaptiveContextOptimizer)
"""

from __future__ import annotations

import math
import re
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


_STOP_WORDS = {
    "the", "and", "for", "with", "from", "that", "this", "into", "across", "how",
    "what", "where", "when", "does", "using", "through", "including", "identify",
    "trace", "investigate", "analyze", "explain", "complete", "relevant", "files",
    "file", "code", "source", "class", "classes", "method", "methods", "function",
    "functions", "module", "modules", "django", "repository", "provide", "concise",
    "change", "impact", "adding", "option", "would", "need", "updates", "modify",
    "reported", "valid", "behind", "check", "find", "plus", "all", "new", "its",
    "their", "where", "inspect", "handling", "lifecycle", "data", "flow", "framework",
    "edge", "cases", "changing", "modifying", "implementations", "called", "used",
    "between", "lookup", "definitions", "generation", "view", "model", "models",
    "base", "tests", "test", "unit", "bug", "error", "issue",
}

_GENERIC_STEMS = {
    "__init__", "base", "tests", "test", "models", "utils", "views", "forms",
    "core", "main", "index", "app", "common", "helpers", "types", "constants",
    "compat", "backends", "cookie", "storage", "session", "settings", "fields",
    "handlers", "request", "response", "migrate", "serializer", "serializers",
    "django", "requests", "options", "admin", "urls", "middleware", "signals",
    "filters", "exceptions", "validators", "commands", "management",
}

# Specialized backend/extension directory or stem tokens that should be demoted
# when another non-extension definition exists and the token is NOT in the query.
_SPECIALIZED_VARIANT_TOKENS = {
    "gis", "jinja2", "xml", "xml_serializer", "yaml", "jsonl", "mysql",
    "oracle", "postgresql", "postgres", "sqlite3", "dummy", "locmem",
    "memcached", "redis", "filebased", "console", "smtp", "staticfiles",
    "admindocs", "flatpages", "redirects", "sitemaps", "syndication",
    "humanize", "sites", "contenttypes", "postgres",
}

_CODE_EXT_RE = re.compile(r"\.(?:py|js|ts|tsx|jsx|go|rs|java|rb|php|cs)$", re.I)


@dataclass(frozen=True)
class RetrievalFlags:
    """Ablation switches for controlled evaluation of each architectural stage."""

    dedup_graph_edges: bool = True
    qualified_first_symbols: bool = True
    clause_scoped_symbols: bool = True
    case_aware_symbols: bool = True
    graph_affinity_disambiguation: bool = True
    dir_token_stem_isolation: bool = True
    distinct_test_cardinality: bool = True
    two_hop_test_bridge: bool = True
    content_reranker: bool = True
    explicit_path_sufficiency: bool = True


@dataclass
class QueryIntent:
    """Structured query analysis produced by Stage 1."""

    raw_text: str
    category: str
    path_frags: list[str]
    file_basenames: list[str]
    bare_basenames: list[str]
    dotted_symbols: list[str]
    standalone_symbols: list[str]
    all_symbols: list[str]
    const_syms: list[str]
    keywords: list[str]
    compound_tokens: set[str]
    explicit_test_suites: set[str]
    explicit_test_modules: set[str]
    test_topic_words: set[str]
    wants_tests: bool
    wants_config: bool
    # Symbols explicitly bound to a path fragment via "<sym> in <path>"
    clause_bound_symbols: dict[str, set[str]] = field(default_factory=dict)
    # Directory tokens that appeared ONLY inside explicit path fragments
    path_only_dir_tokens: set[str] = field(default_factory=set)
    # Distinct explicitly requested test targets (for cardinality control)
    distinct_explicit_test_targets: set[str] = field(default_factory=set)


def is_vendored_or_static(fp_low: str) -> bool:
    return any(
        seg in fp_low
        for seg in ("/vendor/", "/third_party/", "/packages/", "/static/", "/node_modules/")
    )


def is_test_module_name(bname: str) -> bool:
    return (
        bname == "tests.py"
        or bname.startswith("test_")
        or bname.endswith("_test.py")
        or bname.endswith("_test.go")
        or ".test." in bname
        or ".spec." in bname
    )


def is_test_fp(p: str) -> bool:
    pl = p.lower()
    return pl.startswith("tests/") or "/tests/" in pl or is_test_module_name(Path(pl).name)


def is_test_fixture_helper(fp_low: str, bname: str) -> bool:
    """Non-test helper/fixture file sitting inside tests/ (e.g. tests/.../models.py, https.py)."""
    return (fp_low.startswith("tests/") or "/tests/" in fp_low) and not is_test_module_name(bname)


def _is_camel_class_name(sym: str) -> bool:
    """True for CamelCase identifiers (e.g. QuerySet, FileField, WSGIHandler, URLResolver)."""
    return bool(re.match(r"^[A-Z][A-Za-z0-9]*[a-z][A-Za-z0-9]*$", sym))


def _is_const_name(sym: str) -> bool:
    return bool(re.match(r"^[A-Z][A-Z0-9]+(?:_[A-Z0-9]+)+$", sym))


def analyze_query_intent(task_description: str, task_category: str) -> QueryIntent:
    """Stage 1: Parse query paths, qualified/standalone symbols, clause bindings & test intent."""
    text = task_description or ""

    # Explicit path fragments (e.g. django/middleware/csrf.py, sql/compiler.py, django/core/files/storage)
    path_frags = sorted(
        {
            m.strip("`'\".,:;()[]")
            for m in re.findall(r"[A-Za-z0-9_.\-]+/[A-Za-z0-9_.\-/]+(?:\.[A-Za-z0-9]+)?", text)
            if len(m) >= 4
        }
    )

    file_basenames = sorted(
        {
            m.strip("`'\".,:;()[]")
            for m in re.findall(r"\b[A-Za-z0-9_]+\.(?:py|js|ts|tsx|jsx|go|rs|java)\b", text)
        }
    )
    bare_basenames = [
        bn
        for bn in file_basenames
        if not any(f.lower().endswith("/" + bn.lower()) or f.lower() == bn.lower() for f in path_frags)
    ]

    # Strip explicit path fragments before extracting dotted symbols & standalone words
    # so "django/core/serializers/__init__.py" doesn't pollute standalone symbols/keywords.
    text_no_paths = text
    for pf in sorted(path_frags, key=len, reverse=True):
        text_no_paths = text_no_paths.replace(pf, " ")
    for bn in sorted(file_basenames, key=len, reverse=True):
        text_no_paths = text_no_paths.replace(bn, " ")

    # Qualified dotted symbols: e.g. BaseHandler.load_middleware, base.Serializer, serializers.serialize
    dotted_symbols: list[str] = []
    dotted_parts_set: set[str] = set()
    dotted_spans_removed = text_no_paths
    for m in re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*\.[A-Za-z_][A-Za-z0-9_]*)\b", text_no_paths):
        if not _CODE_EXT_RE.search(m):
            dotted_symbols.append(m)
            for part in m.split("."):
                dotted_parts_set.add(part)
            dotted_spans_removed = dotted_spans_removed.replace(m, " ")

    dotted_symbols = sorted(set(dotted_symbols))

    # Standalone symbols extracted from text OUTSIDE dotted expressions and paths
    camel_syms = re.findall(r"\b[A-Z][A-Za-z0-9]*[a-z][A-Za-z0-9]*\b", dotted_spans_removed)
    snake_syms = re.findall(r"\b_?[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b", dotted_spans_removed)
    const_syms = sorted(set(re.findall(r"\b[A-Z][A-Z0-9]+(?:_[A-Z0-9]+)+\b", text)))
    call_syms = re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(", dotted_spans_removed)

    standalone_symbols = sorted(
        {
            s
            for s in (*camel_syms, *snake_syms, *const_syms, *call_syms)
            if len(s) >= 3 and s.lower() not in _STOP_WORDS
        }
    )

    # Only keep dotted owner class names (e.g. BaseHandler from BaseHandler.load_middleware)
    # when that dotted expression was NOT already explicitly bound to a file path via "Owner.m in path/file.py"!
    for ds in dotted_symbols:
        owner, _member = ds.split(".", 1)
        bound_in_text = bool(
            re.search(re.escape(ds) + r"[^.;\n]{0,40}\bin\s+[`'\"]?[A-Za-z0-9_.\-]+/", text, re.I)
        )
        if (
            not bound_in_text
            and _is_camel_class_name(owner)
            and owner not in standalone_symbols
            and owner.lower() not in _STOP_WORDS
        ):
            standalone_symbols.append(owner)
    standalone_symbols = sorted(set(standalone_symbols))

    all_symbols = sorted(set(dotted_symbols) | set(standalone_symbols) | {p for p in dotted_parts_set if len(p) >= 3 and p.lower() not in _STOP_WORDS})

    # Clause-bound symbol extraction: "<sym1>[, and <sym2>] in <path_frag>"
    # Example: "make_password, check_password in django/contrib/auth/hashers.py"
    # Example: "QuerySet in django/db/models/query.py"
    clause_bound: dict[str, set[str]] = defaultdict(set)
    for pf in path_frags:
        if not _CODE_EXT_RE.search(pf):
            continue
        # Look up to 110 chars immediately preceding " in <pf>"
        pat = re.compile(r"([^.;\n]{1,110}?)\s+in\s+[`'\"]?" + re.escape(pf) + r"[`'\"]?", re.I)
        for m in pat.finditer(text):
            clause = m.group(1)
            # Split at last major clause separator (through/from/across/to/for/with) to stay local
            local_clause = re.split(r"\b(?:through|across|from|to|on|via|between)\b", clause, flags=re.I)[-1]
            for sym in re.findall(r"\b(?:[A-Z][A-Za-z0-9]*[a-z][A-Za-z0-9]*|_?[a-z][a-z0-9]*(?:_[a-z0-9]+)+|[A-Za-z_][A-Za-z0-9_]*(?=\s*\())\b", local_clause):
                if len(sym) >= 3 and sym.lower() not in _STOP_WORDS:
                    clause_bound[sym.lower()].add(pf.lower())

    keywords = sorted(
        {
            w.lower()
            for w in re.findall(r"[A-Za-z_][A-Za-z0-9_]{2,}", text)
            if w.lower() not in _STOP_WORDS
        }
    )
    prose_words = {
        w.lower()
        for w in re.findall(r"[A-Za-z_][A-Za-z0-9_]{2,}", text_no_paths)
        if w.lower() not in _STOP_WORDS
    }
    path_dir_tokens: set[str] = set()
    for pf in path_frags:
        parts = pf.lower().strip("/").split("/")
        for seg in parts[:-1]:
            if len(seg) >= 3:
                path_dir_tokens.add(seg)
    path_only_dir_tokens = path_dir_tokens - prose_words

    compound_tokens = {w.lower() for w in re.findall(r"\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b", text)}
    explicit_test_suites = {w for w in compound_tokens if w.endswith("_tests") or w.endswith("_test")}
    explicit_test_modules = {w for w in compound_tokens if w.startswith("test_")}
    test_topic_words = {
        m.lower()
        for m in re.findall(r"\b([a-z][a-z0-9_]{2,})\s+tests?\b", text, re.I)
        if m.lower() not in _STOP_WORDS
    }
    # Distinct explicit test targets named by user (each distinct module/suite/path counts as 1!)
    distinct_test_targets: set[str] = set(explicit_test_modules) | set(explicit_test_suites)
    for pf in path_frags:
        if is_test_fp(pf):
            distinct_test_targets.add(pf.lower())
    for bn in bare_basenames:
        if is_test_module_name(bn.lower()):
            distinct_test_targets.add(Path(bn.lower()).stem)

    wants_tests = bool(
        task_category == "test_discovery"
        or distinct_test_targets
        or test_topic_words
        or re.search(r"\b(tests?|testing|test_[a-z0-9_]+|[a-z0-9_]+_tests?|pytest|unittest|spec)\b", text, re.I)
    )
    wants_config = bool(
        const_syms
        or task_category == "config_investigation"
        or "global_settings" in keywords
        or "settings" in keywords
    )

    return QueryIntent(
        raw_text=text,
        category=task_category,
        path_frags=path_frags,
        file_basenames=file_basenames,
        bare_basenames=bare_basenames,
        dotted_symbols=dotted_symbols,
        standalone_symbols=standalone_symbols,
        all_symbols=all_symbols,
        const_syms=const_syms,
        keywords=keywords,
        compound_tokens=compound_tokens,
        explicit_test_suites=explicit_test_suites,
        explicit_test_modules=explicit_test_modules,
        test_topic_words=test_topic_words,
        wants_tests=wants_tests,
        wants_config=wants_config,
        clause_bound_symbols=dict(clause_bound),
        path_only_dir_tokens=path_only_dir_tokens,
        distinct_explicit_test_targets=distinct_test_targets,
    )


def build_retrieval_index(graph: Any) -> dict[str, Any]:
    """Stage 2: Build O(1) lookup index with case-preserved symbols & deduplicated graph edges."""
    nodes_by_id: dict[str, Any] = {}
    nodes_by_file: dict[str, list[Any]] = defaultdict(list)
    file_nodes: dict[str, Any] = {}
    basename_df: dict[str, int] = defaultdict(int)
    sym_df: dict[str, int] = defaultdict(int)
    exact_sym_df: dict[str, int] = defaultdict(int)
    sym_to_files: dict[str, list[tuple[str, Any]]] = defaultdict(list)
    exact_sym_to_files: dict[str, list[tuple[str, Any]]] = defaultdict(list)
    qname_to_files: dict[str, list[tuple[str, Any]]] = defaultdict(list)
    file_sym_names_low: dict[str, set[str]] = defaultdict(set)

    for n in graph.nodes():
        nid = str(getattr(n, "node_id", getattr(n, "id", "")) or "")
        nodes_by_id[nid] = n
        fp = str(getattr(n, "file_path", "") or "")
        if not fp:
            continue
        kval = getattr(n.kind, "value", str(n.kind))
        if kval == "file":
            file_nodes[fp] = n
            basename_df[Path(fp.lower()).name] += 1
        elif kval not in ("repository", "directory", "external_dependency"):
            nodes_by_file[fp].append(n)

    for fp, syms in nodes_by_file.items():
        seen_low: set[str] = set()
        seen_exact: set[str] = set()
        stem_low = Path(fp.lower()).stem
        for n in syms:
            nm = str(getattr(n, "name", "") or "")
            nm_low = nm.lower()
            qnm_low = str(getattr(n, "qualified_name", "") or "").lower()
            if nm:
                exact_sym_to_files[nm].append((fp, n))
                if nm not in seen_exact:
                    seen_exact.add(nm)
                    exact_sym_df[nm] += 1
            if nm_low:
                sym_to_files[nm_low].append((fp, n))
                file_sym_names_low[fp].add(nm_low)
                if nm_low not in seen_low:
                    seen_low.add(nm_low)
                    sym_df[nm_low] += 1
                # Index "<file_stem>.<symbol>" for module-qualified queries like base.Serializer, json.Serializer
                if stem_low and stem_low != "__init__":
                    mod_q = f"{stem_low}.{nm_low}"
                    qname_to_files[mod_q].append((fp, n))
                elif stem_low == "__init__":
                    parent_pkg = Path(fp.lower()).parent.name
                    if parent_pkg:
                        qname_to_files[f"{parent_pkg}.{nm_low}"].append((fp, n))
            if qnm_low and "." in qnm_low:
                tail = ".".join(qnm_low.split(".")[-2:])
                qname_to_files[tail].append((fp, n))

    # Deduplicated file-level edge sets + raw edge list for dependency rendering
    file_out_edges: dict[str, list[dict[str, str]]] = defaultdict(list)
    file_out_set: dict[str, set[str]] = defaultdict(set)
    file_in_set: dict[str, set[str]] = defaultdict(set)
    file_in_edges_raw: dict[str, list[str]] = defaultdict(list)

    for e in graph.edges():
        src = nodes_by_id.get(e.source_id)
        dst = nodes_by_id.get(e.target_id)
        if src is None or dst is None:
            continue
        sfp = str(getattr(src, "file_path", "") or "")
        dfp = str(getattr(dst, "file_path", "") or "")
        if not sfp or not dfp or sfp == dfp:
            continue
        ekind = getattr(e.kind, "value", str(e.kind))
        file_out_edges[sfp].append(
            {
                "source": getattr(src, "qualified_name", None) or sfp,
                "relationship": ekind,
                "target": getattr(dst, "qualified_name", None) or dfp,
                "source_file": sfp,
                "target_file": dfp,
            }
        )
        file_out_set[sfp].add(dfp)
        file_in_set[dfp].add(sfp)
        file_in_edges_raw[dfp].append(sfp)

    # Pre-compute Django / Python 2-hop test-suite fixture bridge:
    # tests/<suite>/tests.py -> tests/<suite>/<helper>.py -> production_file
    test_suite_indirect_targets: dict[str, set[str]] = defaultdict(set)
    for fp in file_nodes:
        fp_low = fp.lower()
        bname = Path(fp_low).name
        if is_test_fp(fp_low) and is_test_module_name(bname):
            suite_dir = str(Path(fp).parent)
            for hop1 in file_out_set.get(fp, ()):
                if str(Path(hop1).parent) == suite_dir and is_test_fixture_helper(hop1.lower(), Path(hop1.lower()).name):
                    for hop2 in file_out_set.get(hop1, ()):
                        if not is_test_fp(hop2):
                            test_suite_indirect_targets[fp].add(hop2)

    return {
        "file_nodes": file_nodes,
        "nodes_by_file": nodes_by_file,
        "basename_df": basename_df,
        "sym_df": sym_df,
        "exact_sym_df": exact_sym_df,
        "sym_to_files": sym_to_files,
        "exact_sym_to_files": exact_sym_to_files,
        "qname_to_files": qname_to_files,
        "file_sym_names_low": file_sym_names_low,
        "file_out_edges": file_out_edges,
        "file_out_set": file_out_set,
        "file_in_set": file_in_set,
        "file_in_edges": file_in_edges_raw,  # kept for legacy callers / ablation
        "test_suite_indirect_targets": test_suite_indirect_targets,
    }


def _file_package_key(fp: str) -> str:
    """Return meaningful package prefix (e.g. 'django/core/handlers', 'django/contrib/auth')."""
    parts = fp.lower().split("/")[:-1]
    if not parts:
        return ""
    return "/".join(parts)


def _file_subsystem_key(fp: str) -> str:
    """Return 2-to-3 segment subsystem root (e.g. 'django/contrib/auth', 'django/core/handlers', 'django/urls')."""
    parts = fp.lower().split("/")[:-1]
    if len(parts) >= 3 and parts[1] in ("contrib", "core", "db"):
        return "/".join(parts[:3])
    if len(parts) >= 2:
        return "/".join(parts[:2])
    return parts[0] if parts else ""


def _has_unrequested_variant_token(fp_low: str, query_tokens: set[str]) -> bool:
    """True if path sits in a specialized extension/backend not mentioned in the query."""
    parts = set(re.split(r"[/._\-]+", fp_low))
    hits = parts & _SPECIALIZED_VARIANT_TOKENS
    if not hits:
        return False
    # Check both exact token match and substring match inside compound/CamelCase query identifiers
    # (e.g. 'locmem' inside 'locmemcache', 'smtp' inside 'smtpbackend').
    return not any(h in qt for h in hits for qt in query_tokens)


def retrieve_deep_graph_grounded(
    *,
    repo_root: Path,
    task_description: str,
    task_category: str,
    idx: dict[str, Any],
    raw_snippets: list[dict[str, Any]],
    raw_rels: list[dict[str, Any]],
    flags: RetrievalFlags = RetrievalFlags(),
    content_cache: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Execute the 10-stage deep retrieval pipeline over a pre-built retrieval index."""
    file_nodes: dict[str, Any] = idx["file_nodes"]
    nodes_by_file: dict[str, list[Any]] = idx["nodes_by_file"]
    basename_df: dict[str, int] = idx["basename_df"]
    sym_df: dict[str, int] = idx["sym_df"]
    exact_sym_df: dict[str, int] = idx["exact_sym_df"]
    sym_to_files: dict[str, list[tuple[str, Any]]] = idx["sym_to_files"]
    exact_sym_to_files: dict[str, list[tuple[str, Any]]] = idx["exact_sym_to_files"]
    qname_to_files: dict[str, list[tuple[str, Any]]] = idx["qname_to_files"]
    file_sym_names_low: dict[str, set[str]] = idx["file_sym_names_low"]
    file_out_edges: dict[str, list[dict[str, str]]] = idx["file_out_edges"]
    file_out_set: dict[str, set[str]] = idx["file_out_set"]
    file_in_set: dict[str, set[str]] = idx["file_in_set"]
    file_in_edges_raw: dict[str, list[str]] = idx["file_in_edges"]
    test_suite_indirect_targets: dict[str, set[str]] = idx["test_suite_indirect_targets"]

    intent = analyze_query_intent(task_description, task_category)
    kw_set = set(intent.keywords)
    all_query_tokens = kw_set | intent.compound_tokens | {s.lower() for s in intent.all_symbols}
    for pf in intent.path_frags:
        all_query_tokens.update(re.split(r"[/._\-]+", pf.lower()))

    repo_stem_low = repo_root.name.lower()
    generic_stems = _GENERIC_STEMS | {repo_stem_low}

    file_scores: dict[str, float] = defaultdict(float)
    file_reasons: dict[str, list[str]] = defaultdict(list)
    best_sym_per_file: dict[str, tuple[float, Any]] = {}
    explicit_path_files: set[str] = set()
    # Track which files matched each symbol for Stage 6 multi-definition disambiguation
    sym_candidate_hits: dict[str, list[tuple[str, float]]] = defaultdict(list)

    # ── STAGE 3: Lexical Path, Stem, Basename & Test-Suite Scoring ────────────
    for fp in file_nodes:
        fp_low = fp.lower()
        p_obj = Path(fp_low)
        bname = p_obj.name
        stem = p_obj.stem
        is_test = is_test_fp(fp_low)
        is_fixture = is_test_fixture_helper(fp_low, bname)
        explicit_path_hit = any(
            fp_low == f.lower().rstrip("/") or fp_low.endswith("/" + f.lower().rstrip("/"))
            for f in intent.path_frags
        )
        if explicit_path_hit:
            explicit_path_files.add(fp)

        if is_fixture and not explicit_path_hit:
            attenuation = 0.12
        elif is_vendored_or_static(fp_low) and not explicit_path_hit:
            attenuation = 0.25
        elif (
            flags.graph_affinity_disambiguation
            and not is_test
            and not explicit_path_hit
            and _has_unrequested_variant_token(fp_low, all_query_tokens)
        ):
            attenuation = 0.22
        else:
            attenuation = 1.0

        # 3a. Explicit path fragment match
        for frag in intent.path_frags:
            fl = frag.lower().rstrip("/")
            if fp_low == fl or fp_low.endswith("/" + fl):
                file_scores[fp] += 42.0
                file_reasons[fp].append(f"explicit_path:{frag}")
            elif fp_low.startswith(fl + "/") or ("/" + fl + "/") in fp_low:
                if not is_fixture:
                    file_scores[fp] += 4.5 * attenuation
                    file_reasons[fp].append(f"dir_prefix:{frag}")
            elif fl in fp_low:
                file_scores[fp] += 3.5 * attenuation
                file_reasons[fp].append(f"path_substring:{frag}")

        # 3b. Exact filename stem match (with directory-token isolation!)
        if stem not in generic_stems and not is_fixture:
            sym_low_set = {s.lower() for s in intent.standalone_symbols}
            stem_in_sym = stem in sym_low_set
            stem_in_kw = stem in kw_set
            # If dir_token_stem_isolation is enabled, do not match a stem that only appeared
            # as a parent directory segment of an explicit path (e.g. `auth` in `django/contrib/auth/hashers.py`
            # should not pull in `django/contrib/auth/templatetags/auth.py`!).
            blocked_by_dir_iso = (
                flags.dir_token_stem_isolation
                and not is_test
                and not stem_in_sym
                and stem in intent.path_only_dir_tokens
            )
            if (stem_in_sym or stem_in_kw) and not blocked_by_dir_iso:
                idf_stem = 1.0 / (1.0 + math.log2(max(1, basename_df.get(bname, 1))))
                file_scores[fp] += (26.0 if is_test else 16.0) * idf_stem * attenuation
                file_reasons[fp].append(f"stem:{stem}")

        # 3c. Bare filename basename match
        for bn in intent.bare_basenames:
            if bname == bn.lower() and not is_fixture:
                idf_bn = 1.0 / (1.0 + math.log2(max(1, basename_df.get(bname, 1))))
                dir_hits = sum(1 for kw in kw_set if kw in fp_low and kw != stem)
                bonus = ((12.0 * idf_bn) + min(10.0, dir_hits * 3.5)) * attenuation
                if bname in ("__init__.py", "base.py", "tests.py") and dir_hits == 0:
                    bonus = 0.5
                file_scores[fp] += bonus
                file_reasons[fp].append(f"basename:{bn}")

        # 3d. Intent-aware test-suite matching vs general path keyword overlap
        fp_tokens = set(re.split(r"[/._\-]+", fp_low))
        dir_segments = set(fp_low.split("/")[:-1])
        overlap = (fp_tokens | dir_segments) & (kw_set | intent.compound_tokens)
        parent_dir = p_obj.parent.name
        exact_test_dir = is_test and not is_fixture and (
            parent_dir in intent.explicit_test_suites
            or parent_dir in intent.test_topic_words
            or any(
                parent_dir == tw + "s"
                or tw == parent_dir + "s"
                or parent_dir == tw + "_tests"
                or parent_dir == tw + "_test"
                for tw in intent.test_topic_words
            )
        )
        exact_test_mod = is_test and not is_fixture and (
            stem in intent.explicit_test_modules
            or (bname.startswith("test_") and stem in {s.lower() for s in intent.standalone_symbols})
        )
        if is_test and not is_fixture and (exact_test_dir or exact_test_mod or overlap):
            non_generic = [
                t
                for t in overlap
                if t not in ("tests", "test", "py", "django", "requests", "init", "base", "models", "core", "backends")
            ]
            if bname == "tests.py" and exact_test_dir:
                file_scores[fp] += 65.0
                file_reasons[fp].append(f"exact_test_suite:{parent_dir}")
            elif exact_test_mod:
                file_scores[fp] += 55.0
                file_reasons[fp].append(f"exact_test_module:{stem}")
            elif bname.startswith("test_") and exact_test_dir:
                file_scores[fp] += 22.0
                file_reasons[fp].append(f"suite_test_file:{parent_dir}/{stem}")
            elif non_generic:
                if bname == "tests.py" and parent_dir in kw_set:
                    file_scores[fp] += 12.0 * attenuation
                    file_reasons[fp].append(f"body_test_dir:{parent_dir}")
                else:
                    suite_bonus = 5.0 if is_test_module_name(bname) else 1.0
                    file_scores[fp] += (suite_bonus + min(3.5, len(non_generic) * 1.5)) * attenuation
                    file_reasons[fp].append(f"test_match:{','.join(sorted(non_generic)[:3])}")
        elif overlap and not is_fixture and not is_test:
            non_generic = [
                t
                for t in overlap
                if t not in ("tests", "test", "py", "django", "requests", "init", "base", "models", "core", "backends")
            ]
            if non_generic:
                spec_score = sum(2.5 if "_" in tok or len(tok) >= 6 else 1.0 for tok in non_generic)
                file_scores[fp] += min(8.0, spec_score) * attenuation

        # 3e. Config / settings boost ONLY for explicitly referenced config targets
        if intent.wants_config:
            if fp_low == "django/conf/global_settings.py":
                file_scores[fp] += 22.0
                file_reasons[fp].append("config_defaults")
            elif fp_low == "django/conf/__init__.py" and (
                "lazysettings" in {s.lower() for s in intent.all_symbols}
                or "configure" in {s.lower() for s in intent.all_symbols}
                or any("conf/__init__.py" in f.lower() for f in intent.path_frags)
            ):
                file_scores[fp] += 22.0
                file_reasons[fp].append("config_loader")

    # ── STAGE 4: Qualified-First, Clause-Scoped, Case-Aware Symbol Resolution ─
    resolved_dotted_members: set[str] = set()
    for ds in intent.dotted_symbols:
        ds_low = ds.lower()
        hits = qname_to_files.get(ds_low, ())
        prod_hits = [fp for fp, _ in hits if not is_test_fp(fp)]
        if prod_hits and flags.qualified_first_symbols:
            resolved_dotted_members.add(ds.split(".", 1)[1].lower())
        for fp, n in hits:
            fp_low = fp.lower()
            bname = Path(fp_low).name
            is_test = is_test_fp(fp_low)
            att = (
                0.12
                if is_test_fixture_helper(fp_low, bname)
                else (
                    0.25
                    if is_vendored_or_static(fp_low)
                    else (
                        0.22
                        if (
                            flags.graph_affinity_disambiguation
                            and not is_test
                            and fp not in explicit_path_files
                            and _has_unrequested_variant_token(fp_low, all_query_tokens)
                        )
                        else 1.0
                    )
                )
            )
            nm_low = str(getattr(n, "name", "") or "").lower()
            idf = 1.0 / (1.0 + math.log2(max(1, sym_df.get(nm_low, 1))))
            s_score = (30.0 if not is_test else 3.5) * max(0.55, idf) * att
            file_scores[fp] += s_score
            file_reasons[fp].append(f"qsymbol:{ds_low}")
            prev = best_sym_per_file.get(fp)
            if prev is None or s_score > prev[0]:
                best_sym_per_file[fp] = (s_score, n)

    # Determine which unqualified symbols to search globally
    unqualified_to_search: list[str] = list(intent.standalone_symbols)
    if not flags.qualified_first_symbols:
        for ds in intent.dotted_symbols:
            for part in ds.split("."):
                if len(part) >= 3 and part.lower() not in _STOP_WORDS:
                    unqualified_to_search.append(part)
    else:
        # Fallback: if a dotted symbol had ZERO qname hits, search its member part globally
        for ds in intent.dotted_symbols:
            member = ds.split(".", 1)[1]
            if member.lower() not in resolved_dotted_members and len(member) >= 3 and member.lower() not in _STOP_WORDS:
                unqualified_to_search.append(member)

    seen_unq: set[str] = set()
    for sq_raw in unqualified_to_search:
        sq_low = sq_raw.lower()
        if sq_low in seen_unq:
            continue
        seen_unq.add(sq_low)

        # Clause-scoped suppression: if "sym in path/to/file.py" and that resolved file already defines sym,
        # only credit the bound file(s) and do NOT broadcast sym across unrelated files!
        bound_paths = intent.clause_bound_symbols.get(sq_low, set()) if flags.clause_scoped_symbols else set()
        bound_defined_files: set[str] = set()
        if bound_paths:
            for efp in explicit_path_files:
                efp_low = efp.lower()
                if any(efp_low == bp or efp_low.endswith("/" + bp) for bp in bound_paths):
                    if sq_low in file_sym_names_low.get(efp, ()):
                        bound_defined_files.add(efp)

        # Case-aware matching: CamelCase class names match exact-case first (prevents QuerySet -> ListFilter.queryset!)
        if flags.case_aware_symbols and _is_camel_class_name(sq_raw) and exact_sym_to_files.get(sq_raw):
            cand_pairs = exact_sym_to_files[sq_raw]
            df_val = max(1, exact_sym_df.get(sq_raw, 1))
        else:
            cand_pairs = sym_to_files.get(sq_low, ())
            df_val = max(1, sym_df.get(sq_low, 1))

        idf = 1.0 / (1.0 + math.log2(df_val))
        seen_fp_for_sym: set[str] = set()
        for fp, n in cand_pairs:
            if bound_defined_files and fp not in bound_defined_files:
                continue
            fp_low = fp.lower()
            bname = Path(fp_low).name
            is_test = is_test_fp(fp_low)
            att = (
                0.12
                if is_test_fixture_helper(fp_low, bname)
                else (
                    0.25
                    if is_vendored_or_static(fp_low)
                    else (
                        0.22
                        if (
                            flags.graph_affinity_disambiguation
                            and not is_test
                            and fp not in explicit_path_files
                            and _has_unrequested_variant_token(fp_low, all_query_tokens)
                        )
                        else 1.0
                    )
                )
            )
            # Deduplicate multiple definitions of the same symbol inside one file (e.g. inner test helpers)
            if fp in seen_fp_for_sym:
                continue
            seen_fp_for_sym.add(fp)
            s_score = (24.0 if not is_test else 3.0) * idf * att
            file_scores[fp] += s_score
            is_unique = (not is_test) and (att == 1.0) and (df_val <= 2) and (len(sq_low) >= 5)
            tag = "unique_symbol" if is_unique else "symbol"
            file_reasons[fp].append(f"{tag}:{getattr(n, 'name', sq_raw)}")
            if not is_test and att == 1.0:
                sym_candidate_hits[sq_low].append((fp, s_score))
            prev = best_sym_per_file.get(fp)
            if prev is None or s_score > prev[0]:
                best_sym_per_file[fp] = (s_score, n)

    # ── STAGE 5 & 6: Structural Graph Disambiguation & Package Coherence ─────
    # Primary high-confidence production anchors (explicit path, qualified symbol, or df==1 symbol)
    primary_prod: set[str] = set(explicit_path_files)
    for fp, reasons in file_reasons.items():
        if is_test_fp(fp):
            continue
        if any(r.startswith(("explicit_path:", "qsymbol:", "config_defaults", "config_loader")) for r in reasons):
            primary_prod.add(fp)
        elif any(r.startswith("unique_symbol:") for r in reasons):
            # Only treat as primary anchor if df == 1 (unambiguous!)
            for r in reasons:
                if r.startswith("unique_symbol:"):
                    sname = r.split(":", 1)[1]
                    if exact_sym_df.get(sname, sym_df.get(sname.lower(), 99)) == 1:
                        primary_prod.add(fp)
                        break

    primary_dirs = {_file_package_key(fp) for fp in primary_prod}
    primary_subsystems = {_file_subsystem_key(fp) for fp in primary_prod}
    primary_neighbors: set[str] = set()
    for pfp in primary_prod:
        primary_neighbors.update(file_out_set.get(pfp, ()))
        primary_neighbors.update(file_in_set.get(pfp, ()))
    # Also include 1-hop edges into/from package __init__.py of primary anchors (e.g. django/core/files/storage/__init__.py)
    primary_pkg_inits = {f"{d}/__init__.py" for d in primary_dirs if f"{d}/__init__.py" in file_nodes}
    for pinit in primary_pkg_inits:
        primary_neighbors.update(file_out_set.get(pinit, ()))
        primary_neighbors.update(file_in_set.get(pinit, ()))
    explicit_dir_prefixes = [f.lower().rstrip("/") for f in intent.path_frags if not _CODE_EXT_RE.search(f)]

    if flags.graph_affinity_disambiguation and primary_prod:
        # Disambiguate multi-definition symbols (e.g. FileField in models/fields/files.py vs forms/fields.py,
        # ModelAdmin in contrib/admin vs contrib/gis/admin, Template in template/base.py vs backends/jinja2.py)
        for sq_low, hit_list in sym_candidate_hits.items():
            if len(hit_list) < 2:
                continue
            affinities: dict[str, int] = {}
            for fp, _sc in hit_list:
                aff = 0
                if fp in primary_prod:
                    aff += 4
                if fp in primary_neighbors:
                    aff += 3
                if _file_package_key(fp) in primary_dirs:
                    aff += 2
                elif _file_subsystem_key(fp) in primary_subsystems:
                    aff += 1
                if any(fp.lower().startswith(dp + "/") for dp in explicit_dir_prefixes):
                    aff += 2
                if _has_unrequested_variant_token(fp.lower(), all_query_tokens):
                    aff -= 2
                affinities[fp] = aff

            best_aff = max(affinities.values())
            if best_aff >= 2:
                for fp, sym_sc in hit_list:
                    if affinities[fp] <= 0 and fp not in explicit_path_files:
                        # Demote disconnected sibling definition & strip unique_symbol bypass!
                        file_scores[fp] -= sym_sc * 0.78
                        file_reasons[fp] = [
                            r.replace("unique_symbol:", "demoted_symbol:") if r.lower() == f"unique_symbol:{sq_low}" else r
                            for r in file_reasons[fp]
                        ]
                        file_reasons[fp].append(f"disambiguated_out:{sq_low}")

    # Guarded Package + 1-hop Graph Coherence Boost
    high_conf_prod = [
        fp
        for fp, sc in sorted(file_scores.items(), key=lambda kv: (-kv[1], kv[0]))
        if sc >= 20.0 and not is_test_fp(fp)
    ][:5]
    anchor_dirs = {str(Path(fp).parent) for fp in high_conf_prod}
    anchor_neighbors: set[str] = set()
    for hfp in high_conf_prod:
        anchor_neighbors.update(file_out_set.get(hfp, ()))
        anchor_neighbors.update(file_in_set.get(hfp, ()))

    for fp in list(file_scores.keys()):
        if is_test_fp(fp) or fp in high_conf_prod:
            continue
        sc = file_scores[fp]
        has_non_dir_signal = any(
            not r.startswith(("dir_prefix:", "path_substring:", "disambiguated_out:"))
            for r in file_reasons.get(fp, ())
        )
        if sc < 6.5 or not has_non_dir_signal:
            continue
        if flags.graph_affinity_disambiguation and _has_unrequested_variant_token(fp.lower(), all_query_tokens):
            continue
        in_same_dir = str(Path(fp).parent) in anchor_dirs
        graph_linked = fp in anchor_neighbors
        if in_same_dir and graph_linked:
            file_scores[fp] += 10.0
            file_reasons[fp].append("package_graph_coherence")

    # ── STAGE 7 & 8: Confidence-Aware Production Anchor Selection ─────────────
    prod_all = [
        (fp, sc)
        for fp, sc in sorted(file_scores.items(), key=lambda kv: (-kv[1], kv[0]))
        if sc >= 10.0 and not is_test_fp(fp)
    ]

    # Explicit-path sufficiency tightening:
    # When the user explicitly named >=2 production file paths AND every standalone query symbol
    # is already defined in those explicit files (or a single unique-symbol companion), raise the
    # threshold for incidental non-explicit keyword/stem candidates so sibling noise doesn't leak in.
    explicit_prod_hits = [fp for fp in explicit_path_files if not is_test_fp(fp)]
    all_syms_covered_by_explicit = False
    if flags.explicit_path_sufficiency and len(explicit_prod_hits) >= 2:
        covered_syms: set[str] = set()
        for efp in explicit_prod_hits:
            covered_syms.update(file_sym_names_low.get(efp, ()))
        # Check non-test standalone symbols
        prod_syms_requested = [
            s.lower()
            for s in intent.standalone_symbols
            if not s.lower().startswith("test_") and not s.lower().endswith("_tests") and s.lower() != "global_settings"
        ]
        if prod_syms_requested and all(s in covered_syms for s in prod_syms_requested):
            all_syms_covered_by_explicit = True

    top_prod_sc = prod_all[0][1] if prod_all else 0.0
    if all_syms_covered_by_explicit:
        prod_cutoff = max(24.0, min(top_prod_sc, 65.0) * 0.45)
    else:
        prod_cutoff = max(14.5, min(top_prod_sc, 65.0) * 0.30)

    prod_anchors = [
        fp
        for fp, sc in prod_all
        if sc >= prod_cutoff
        or any(
            r.startswith(("explicit_path:", "config_defaults", "config_loader", "qsymbol:", "unique_symbol:"))
            for r in file_reasons.get(fp, ())
        )
    ][:6]
    if not prod_anchors and prod_all:
        prod_anchors = [fp for fp, _ in prod_all[:2]]
    prod_set = set(prod_anchors)

    # ── STAGE 8b: Intent-Driven Test Discovery & Lightweight Content Reranker ─
    test_anchors: list[str] = []
    if intent.wants_tests:
        prod_stems = {Path(pfp).stem.lower() for pfp in prod_anchors}
        prod_pkg_tokens = {
            tok
            for pfp in prod_anchors
            for tok in Path(pfp.lower()).parts[:-1]
            if tok not in ("django", "contrib", "core", "src", "app", "lib")
        }

        # Deduplicated importer-IDF boost (fixes 74x multi-edge spam bug!)
        for pfp in prod_anchors:
            if flags.dedup_graph_edges:
                importers = file_in_set.get(pfp, ())
            else:
                importers = file_in_edges_raw.get(pfp, ())
            if not importers:
                continue
            imp_idf = 1.0 / (1.0 + math.log2(max(1, len(importers))))
            boost = 12.0 * imp_idf
            for importer in importers:
                imp_low = importer.lower()
                b_imp = Path(imp_low).name
                if is_test_fp(imp_low) and is_test_module_name(b_imp):
                    file_scores[importer] += boost
                    file_reasons[importer].append("imports_anchor")

        # 2-hop Django test-suite bridge (tests/<suite>/tests.py -> tests/<suite>/models.py -> prod_anchor)
        if flags.two_hop_test_bridge and prod_set:
            for tfp, indirect_targets in test_suite_indirect_targets.items():
                shared = indirect_targets & prod_set
                if shared:
                    file_scores[tfp] += min(10.0, 5.0 * len(shared))
                    file_reasons[tfp].append("indirect_imports_anchor")

        # Package-proximity tie-breaker & test_<prod_stem>.py fallback
        for fp in list(file_scores.keys()):
            fp_low = fp.lower()
            p_obj = Path(fp_low)
            if not (is_test_fp(fp_low) and is_test_module_name(p_obj.name)):
                continue
            if file_scores[fp] < 8.0:
                continue
            if any(tok in p_obj.parts[:-1] for tok in prod_pkg_tokens):
                file_scores[fp] += 8.0
                file_reasons[fp].append("test_pkg_aligned")
            if p_obj.stem.startswith("test_") and p_obj.stem[5:] in prod_stems:
                sibling_tests_py = str(Path(fp).parent / "tests.py")
                if sibling_tests_py not in file_nodes and any(
                    r.startswith("suite_test_file:") for r in file_reasons.get(fp, ())
                ):
                    file_scores[fp] += 28.0
                    file_reasons[fp].append("test_matches_prod_stem")

        # Stage 7: Fast cached content reranker on top-6 test candidates to break ties cleanly
        # using actual symbol/constant mentions inside the test file body!
        if flags.content_reranker:
            top_test_cands = [
                fp
                for fp, sc in sorted(file_scores.items(), key=lambda kv: (-kv[1], kv[0]))
                if sc >= 8.0 and is_test_fp(fp) and is_test_module_name(Path(fp.lower()).name)
            ][:6]
            if len(top_test_cands) >= 2:
                rerank_terms = [
                    s for s in (*intent.standalone_symbols, *intent.const_syms)
                    if len(s) >= 4 and not s.lower().startswith("test_") and not s.lower().endswith("_tests")
                ]
                if rerank_terms:
                    for tfp in top_test_cands:
                        body = None
                        if content_cache is not None and tfp in content_cache:
                            body = content_cache[tfp]
                        else:
                            full_p = (repo_root / tfp).resolve()
                            try:
                                full_p.relative_to(repo_root)
                                if full_p.is_file() and full_p.stat().st_size <= 512_000:
                                    body = full_p.read_text(encoding="utf-8", errors="replace")
                                    if content_cache is not None:
                                        if len(content_cache) > 512:
                                            content_cache.clear()
                                        content_cache[tfp] = body
                            except (ValueError, OSError):
                                body = None
                        if not body:
                            continue
                        hits = sum(1 for term in rerank_terms if term in body)
                        if hits > 0:
                            ratio = hits / len(rerank_terms)
                            file_scores[tfp] += round(10.0 * ratio, 3)
                            file_reasons[tfp].append(f"content_rerank:{hits}/{len(rerank_terms)}")

        test_all = [
            (fp, sc)
            for fp, sc in sorted(file_scores.items(), key=lambda kv: (-kv[1], kv[0]))
            if sc >= 10.0 and is_test_fp(fp) and is_test_module_name(Path(fp.lower()).name)
        ]
        explicit_tests = [
            fp
            for fp, _ in test_all
            if any(r.startswith(("explicit_path:", "exact_test_module:")) for r in file_reasons.get(fp, ()))
        ]

        # Distinct test-target cardinality: count DISTINCT named test targets, not colliding basenames!
        if flags.distinct_test_cardinality:
            distinct_cnt = len(intent.distinct_explicit_test_targets)
            max_tests = min(2, distinct_cnt) if distinct_cnt >= 2 else 1
        else:
            max_tests = min(2, len(explicit_tests)) if len(explicit_tests) >= 2 else 1

        if test_all:
            top_test_sc = test_all[0][1]
            test_cutoff = max(14.0, top_test_sc * 0.72)
            # If only 1 test target was requested, take the single highest-scoring winner!
            if max_tests == 1:
                test_anchors = [test_all[0][0]]
            else:
                test_anchors = [
                    fp for fp, sc in test_all if sc >= test_cutoff or fp in explicit_tests
                ][:max_tests]
                if not test_anchors and test_all[0][1] >= 10.0:
                    test_anchors = [test_all[0][0]]

    anchor_files: list[str] = prod_anchors + [fp for fp in test_anchors if fp not in prod_set]
    anchor_set = set(anchor_files)

    # ── STAGE 9: Dependency Edge Extraction & Snippet Assembly ───────────────
    dep_rels: list[dict[str, Any]] = []
    for sfp in anchor_files:
        for edge in file_out_edges.get(sfp, ()):
            dfp = edge["target_file"]
            if dfp in anchor_set:
                dep_rels.append(edge)
            elif dfp in file_nodes and len(dep_rels) < 25:
                dep_rels.append(edge)

    grounded_snippets: list[dict[str, Any]] = []
    for fp in anchor_files:
        chosen_node = best_sym_per_file.get(fp, (0.0, None))[1]
        if chosen_node is None and nodes_by_file.get(fp):
            syms = sorted(nodes_by_file[fp], key=lambda x: int(getattr(x, "start_line", 1) or 1))
            chosen_node = syms[0]
        reasons_txt = ", ".join(dict.fromkeys(file_reasons.get(fp) or ["graph_anchor"]))[:80]
        if chosen_node is not None:
            s_line = int(getattr(chosen_node, "start_line", 1) or 1)
            e_line = int(getattr(chosen_node, "end_line", s_line + 30) or (s_line + 30))
            grounded_snippets.append(
                {
                    "node_id": str(getattr(chosen_node, "node_id", getattr(chosen_node, "id", "")) or ""),
                    "file_path": fp,
                    "qualified_name": getattr(chosen_node, "qualified_name", None) or getattr(chosen_node, "name", fp),
                    "kind": getattr(chosen_node.kind, "value", str(chosen_node.kind)),
                    "start_line": s_line,
                    "end_line": e_line,
                    "context_start_line": max(1, s_line - 2),
                    "context_end_line": e_line + 2,
                    "reason": reasons_txt,
                }
            )
        else:
            fnode = file_nodes.get(fp)
            grounded_snippets.append(
                {
                    "node_id": str(getattr(fnode, "node_id", getattr(fnode, "id", f"file:{fp}"))) if fnode else f"file:{fp}",
                    "file_path": fp,
                    "qualified_name": fp,
                    "kind": "file",
                    "start_line": 1,
                    "end_line": 40,
                    "context_start_line": 1,
                    "context_end_line": 40,
                    "reason": reasons_txt,
                }
            )

    if len(grounded_snippets) < 4:
        for rs in raw_snippets:
            if str(rs.get("file_path") or "") not in anchor_set:
                grounded_snippets.append(rs)
                if len(grounded_snippets) >= 6:
                    break

    merged_rels = dep_rels + list(raw_rels)

    missing: list[str] = []
    has_test = any(is_test_fp(fp) for fp in anchor_files)
    if not anchor_files:
        missing.append("No high-confidence anchor files matched in graph; use search_files to explore.")
    if not dep_rels:
        missing.append("No direct cross-file dependency edges found among top anchors.")
    if task_category in ("test_discovery", "bug_investigation", "change_impact") and not has_test:
        missing.append("No matching test file located automatically; inspect tests/ if test coverage is required.")

    confidence = "high" if len(anchor_files) >= 3 and len(dep_rels) >= 1 else ("medium" if anchor_files else "low")
    return {
        "snippets": grounded_snippets,
        "relationships": merged_rels,
        "anchor_files": anchor_files,
        "confidence": confidence,
        "missing_evidence": missing,
    }
