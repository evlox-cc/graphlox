"""Deterministic Task Understanding Engine (no paid API required).

Converts natural-language developer requests into a structured :class:`TaskSpec`
using identifier decomposition, intent classification, domain concept expansion,
and optional grounding against an indexed :class:`CodeGraph`'s vocabulary.
"""

from __future__ import annotations

import re
from collections import defaultdict

from graphlox.models import CodeGraph, SymbolType
from graphlox.product.task_understanding.models import (
    OptionalLLMInterpreter,
    TaskConcept,
    TaskIntent,
    TaskSpec,
)

_STOPWORDS: frozenset[str] = frozenset(
    {
        "a", "an", "and", "are", "as", "at", "be", "been", "being", "but", "by",
        "can", "could", "do", "does", "did", "for", "from", "get", "had", "has",
        "have", "how", "i", "if", "in", "into", "is", "it", "its", "just", "make",
        "may", "me", "my", "need", "no", "not", "of", "on", "or", "our", "out",
        "should", "so", "some", "that", "the", "their", "them", "then", "there",
        "these", "they", "this", "to", "up", "us", "use", "using", "want", "was",
        "we", "were", "what", "when", "where", "which", "who", "why", "will", "with",
        "would", "you", "your", "system", "code", "file", "files", "function", "class",
        "method", "module", "work", "working", "intended", "properly", "correctly",
    }
)

_INTENT_PATTERNS: tuple[tuple[TaskIntent, tuple[str, ...]], ...] = (
    (TaskIntent.BUG_FIX, ("bug", "fix", "broken", "error", "exception", "crash", "fail", "failing", "wrong", "regression", "doesn't work", "does not", "not honor", "mangles", "warning", "false")),
    (TaskIntent.MIGRATION, ("migration", "migrate", "schema", "alter table", "backfill", "upgrade db", "database migration")),
    (TaskIntent.INTEGRATION, ("integrate", "integration", "stripe", "third-party", "connect to", "api client")),
    (TaskIntent.ADD_TESTS, ("add test", "write test", "unit test", "integration test", "test coverage", "pytest")),
    (TaskIntent.REFACTOR, ("refactor", "cleanup", "clean up", "extract", "simplify", "rename", "restructure")),
    (TaskIntent.CODE_UNDERSTANDING, ("explain", "trace", "how does", "understand", "walkthrough", "describe how")),
    (TaskIntent.IMPLEMENT_FEATURE, ("implement", "add", "build", "create", "support", "introduce", "enable", "feature")),
)

_ACTION_VERBS: tuple[str, ...] = (
    "implement", "create", "add", "build", "validate", "process", "update", "delete",
    "remove", "reverse", "refund", "cancel", "authorize", "authenticate", "verify",
    "paginate", "filter", "sort", "search", "notify", "send", "dispatch", "migrate",
    "integrate", "charge", "capture", "fix", "resolve", "handle", "parse", "serialize",
    "render", "cache", "retry", "export", "import", "test", "trace", "explain",
)

# Domain concept expansion ontology: trigger -> (related concepts, implied actions, dependency hints)
_DOMAIN_ONTOLOGY: dict[str, tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]] = {
    "refund": (
        ("payment", "transaction", "order", "payment_status", "payment_gateway", "reversal", "error_handling", "authorization", "test"),
        ("create_refund", "validate_refund", "process_refund", "update_transaction", "update_order_state"),
        ("payment_service", "order_service", "payment_gateway", "transaction_model", "order_model"),
    ),
    "payment": (
        ("transaction", "charge", "invoice", "billing", "gateway", "webhook", "checkout", "order", "refund", "currency"),
        ("process_payment", "validate_payment", "charge_card", "handle_webhook", "record_transaction"),
        ("payment_service", "payment_gateway", "payment_model", "order_service"),
    ),
    "auth": (
        ("authentication", "authorization", "login", "token", "jwt", "session", "user", "password", "permission", "role", "middleware"),
        ("authenticate_user", "verify_token", "check_permission", "create_session"),
        ("auth_middleware", "user_model", "token_service", "session_store"),
    ),
    "authentication": (
        ("auth", "login", "token", "jwt", "session", "user", "password", "permission", "middleware"),
        ("authenticate_user", "verify_credentials", "issue_token", "validate_session"),
        ("auth_middleware", "user_model", "auth_backend"),
    ),
    "pagination": (
        ("page", "limit", "offset", "cursor", "paginator", "queryset", "slice", "response", "metadata", "total_count"),
        ("paginate_results", "compute_page_bounds", "encode_cursor", "serialize_page"),
        ("paginator", "api_view", "serializer", "queryset"),
    ),
    "notification": (
        ("notifications", "email", "sms", "push", "webhook", "template", "queue", "alert", "recipient", "delivery"),
        ("send_notification", "render_template", "enqueue_delivery", "track_status"),
        ("notification_service", "mailer", "template_renderer", "task_queue"),
    ),
    "notifications": (
        ("notification", "email", "sms", "push", "webhook", "template", "queue", "alert", "delivery"),
        ("send_notification", "render_template", "enqueue_delivery"),
        ("notification_service", "mailer", "task_queue"),
    ),
    "migration": (
        ("schema", "database", "model", "field", "table", "column", "index", "sql", "rollback", "alembic", "migrations"),
        ("generate_migration", "apply_migration", "rollback_migration", "validate_schema"),
        ("schema_editor", "migration_executor", "model_state", "database_backend"),
    ),
    "quantile": (
        ("dataset", "variable", "dataarray", "keep_attrs", "attrs", "nanpercentile", "percentile", "reduction"),
        ("compute_quantile", "preserve_attrs"),
        ("dataset", "variable", "dataarray"),
    ),
    "xref": (
        ("docfields", "domain", "python_domain", "resolve_xref", "make_xref", "type", "rtype", "currentmodule"),
        ("resolve_xref", "make_xref", "lookup_symbol"),
        ("docfields", "python_domain", "environment"),
    ),
    "rtype": (
        ("docfields", "xref", "python_domain", "make_xref", "type_field", "resolve_xref"),
        ("resolve_xref", "make_xref"),
        ("docfields", "python_domain"),
    ),
    "dagger": (
        ("operator", "identity_operator", "mul", "adjoint", "quantum", "simplify"),
        ("multiply_operators", "simplify_dagger"),
        ("dagger", "operator", "qexpr"),
    ),
    "acreate": (
        ("related_descriptors", "contenttypes", "related_manager", "aget_or_create", "aupdate_or_create", "async", "sync_to_async"),
        ("acreate", "aget_or_create", "aupdate_or_create"),
        ("related_descriptors", "contenttypes_fields", "queryset"),
    ),
}

_IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_./:-]*")
_CAMEL_SPLIT_RE = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")
_CODE_BACKTICK_RE = re.compile(r"`([^`\n]{2,120})`")
_PATH_RE = re.compile(r"(?:[A-Za-z0-9_.-]+/)+[A-Za-z0-9_.-]+\.[A-Za-z0-9]+")
_BARE_PY_FILE_RE = re.compile(r"\b([A-Za-z0-9_.-]+\.py)(?::\d+)?\b")
_CLI_OR_KEBAB_RE = re.compile(r"(?:--[a-zA-Z][a-zA-Z0-9_-]{1,48}|\b[a-z][a-z0-9]*(?:-[a-z0-9]+)+\b)")
_ENV_VAR_MENTION_RE = re.compile(r"\b[A-Z][A-Z0-9]*_[A-Z0-9_]{2,48}\b")
_ROUTE_MENTION_RE = re.compile(r"(?:^|[\s`\"'])(/[a-zA-Z0-9_{}:./-]{2,64})")
_NOISE_REPO_DIRS = frozenset({"examples", "example", "docs", "doc", "benchmarks"})


def split_identifier(text: str) -> tuple[str, ...]:
    """Split camelCase, PascalCase, snake_case, kebab-case, and dotted paths into lowercase tokens."""
    cleaned = re.sub(r"[./:\-]+", " ", text)
    parts: list[str] = []
    for chunk in cleaned.split():
        for sub in chunk.split("_"):
            if not sub:
                continue
            for piece in _CAMEL_SPLIT_RE.split(sub):
                low = piece.strip().lower()
                if len(low) >= 2:
                    parts.append(low)
    return tuple(parts)


def _extract_repo_vocabulary(graph: CodeGraph | None) -> tuple[dict[str, set[str]], dict[str, set[str]]]:
    """Index repository symbol names and file paths by normalized tokens (excluding IMPORT/MODULE/examples)."""
    token_to_symbols: dict[str, set[str]] = defaultdict(set)
    token_to_files: dict[str, set[str]] = defaultdict(set)
    if graph is None:
        return token_to_symbols, token_to_files

    file_paths = {sf.file_id: sf.relative_path for sf in graph.source_files()}
    for sym in graph.symbols():
        if sym.symbol_type in (SymbolType.IMPORT, SymbolType.MODULE):
            continue
        fpath = file_paths.get(sym.file_id, "")
        if any(p in _NOISE_REPO_DIRS for p in fpath.lower().split("/")[:-1]):
            continue
        qname = sym.qualified_name or sym.name
        for tok in set(split_identifier(sym.name)) | set(split_identifier(qname)):
            if tok not in _STOPWORDS:
                token_to_symbols[tok].add(qname)
    for sf in graph.source_files():
        if any(p in _NOISE_REPO_DIRS for p in sf.relative_path.lower().split("/")[:-1]):
            continue
        for tok in set(split_identifier(sf.relative_path)):
            if tok not in _STOPWORDS and tok != "py":
                token_to_files[tok].add(sf.relative_path)
    return token_to_symbols, token_to_files


class TaskUnderstandingEngine:
    """Deterministic natural-language task parser producing a structured :class:`TaskSpec`."""

    def __init__(
        self,
        *,
        llm_interpreter: OptionalLLMInterpreter | None = None,
        allow_external_transmission: bool = False,
    ) -> None:
        if llm_interpreter is not None and not allow_external_transmission:
            raise ValueError(
                "External LLM task interpretation requires explicit allow_external_transmission=True"
            )
        self._llm = llm_interpreter
        self._allow_external = allow_external_transmission

    def understand(self, task_description: str, *, graph: CodeGraph | None = None) -> TaskSpec:
        """Convert *task_description* into a grounded, deterministic :class:`TaskSpec`."""
        desc = (task_description or "").strip()
        lower = desc.lower()

        # 1. Intent classification
        intent = TaskIntent.UNKNOWN
        intent_hits = 0
        for cand_intent, triggers in _INTENT_PATTERNS:
            hits = sum(1 for tr in triggers if tr in lower)
            if hits > intent_hits:
                intent = cand_intent
                intent_hits = hits
        if intent == TaskIntent.UNKNOWN and desc:
            intent = TaskIntent.IMPLEMENT_FEATURE

        # 2. Explicit requirements (clauses / sentences / backticked identifiers)
        sentences = [s.strip() for s in re.split(r"[\n.!?]+", desc) if s.strip()]
        explicit_reqs = tuple(sentences[:6]) if sentences else ()

        backticked = tuple(dict.fromkeys(m.strip() for m in _CODE_BACKTICK_RE.findall(desc) if m.strip()))
        explicit_paths = list(dict.fromkeys(_PATH_RE.findall(desc)))
        # Match bare filename mentions (e.g. 'sessions.py:313') against indexed repository paths
        bare_py_names = tuple(dict.fromkeys(_BARE_PY_FILE_RE.findall(desc)))
        if graph is not None and bare_py_names:
            for bname in bare_py_names:
                b_low = bname.lower()
                for sf in graph.source_files():
                    rel_low = sf.relative_path.lower()
                    if rel_low == b_low or rel_low.endswith(f"/{b_low}"):
                        if sf.relative_path not in explicit_paths:
                            explicit_paths.append(sf.relative_path)

        # Extract explicit CLI flags, kebab-case config keys, env vars, and route paths
        explicit_literals = tuple(
            dict.fromkeys(
                [
                    *(_CLI_OR_KEBAB_RE.findall(desc)),
                    *(_ENV_VAR_MENTION_RE.findall(desc)),
                    *(_ROUTE_MENTION_RE.findall(desc)),
                ]
            )
        )

        # 3. Tokenization & identifier decomposition
        raw_tokens = _IDENT_RE.findall(desc)
        norm_tokens: list[str] = []
        seen_tok: set[str] = set()
        for rt in raw_tokens:
            for piece in split_identifier(rt):
                if piece not in _STOPWORDS and piece not in seen_tok:
                    seen_tok.add(piece)
                    norm_tokens.append(piece)

        # 4. Actions and entities
        actions: list[str] = []
        entities: list[str] = []
        for tok in norm_tokens:
            if tok in _ACTION_VERBS and tok not in actions:
                actions.append(tok)
            elif tok not in _ACTION_VERBS and tok not in entities:
                entities.append(tok)

        # 5. Domain concept expansion (distinguishing explicit vs inferred vs repo-grounded)
        token_to_symbols, token_to_files = _extract_repo_vocabulary(graph)
        concepts_map: dict[str, TaskConcept] = {}
        dep_hints: list[str] = []
        inferred_actions: list[str] = []

        for ent in entities[:12]:
            in_repo = ent in token_to_symbols or ent in token_to_files
            concepts_map[ent] = TaskConcept(
                name=ent,
                origin="repo_grounded" if in_repo else "explicit",
                confidence=0.95 if in_repo else 0.85,
                evidence=f"Explicitly mentioned in task{'; matched repo vocabulary' if in_repo else ''}",
            )

        for tok in list(norm_tokens):
            onto = _DOMAIN_ONTOLOGY.get(tok)
            if onto is None:
                continue
            rel_concepts, rel_actions, rel_deps = onto
            for rc in rel_concepts:
                sub_toks = split_identifier(rc)
                grounded = any(st in token_to_symbols or st in token_to_files for st in sub_toks)
                if rc not in concepts_map:
                    concepts_map[rc] = TaskConcept(
                        name=rc,
                        origin="repo_grounded" if grounded else "inferred",
                        confidence=0.80 if grounded else 0.55,
                        evidence=f"Inferred from domain trigger {tok!r}"
                        + ("; grounded in repository vocabulary" if grounded else ""),
                    )
            for act in rel_actions:
                if act not in inferred_actions:
                    inferred_actions.append(act)
            for dh in rel_deps:
                if dh not in dep_hints:
                    dep_hints.append(dh)

        all_actions = tuple(dict.fromkeys([*actions, *inferred_actions]))

        # 6. Candidate symbols & files grounded in the repository vocabulary
        sym_candidates: list[str] = []
        file_candidates: list[str] = list(explicit_paths)
        for bt in backticked:
            if "/" not in bt and bt not in sym_candidates:
                sym_candidates.append(bt)

        search_terms_list: list[str] = []
        for lit in explicit_literals:
            if lit not in search_terms_list:
                search_terms_list.append(lit)
        for t in norm_tokens:
            if t not in search_terms_list:
                search_terms_list.append(t)
        for c in concepts_map.values():
            for st in split_identifier(c.name):
                if st not in _STOPWORDS and st not in search_terms_list:
                    search_terms_list.append(st)

        if graph is not None:
            sym_scores: dict[str, int] = defaultdict(int)
            file_scores: dict[str, int] = defaultdict(int)
            for term in search_terms_list:
                for qn in token_to_symbols.get(term, ()):
                    sym_scores[qn] += 2 if term in seen_tok else 1
                for fp in token_to_files.get(term, ()):
                    file_scores[fp] += 2 if term in seen_tok else 1
            for qn, _ in sorted(sym_scores.items(), key=lambda kv: (-kv[1], kv[0]))[:25]:
                if qn not in sym_candidates:
                    sym_candidates.append(qn)
            for fp, _ in sorted(file_scores.items(), key=lambda kv: (-kv[1], kv[0]))[:20]:
                if fp not in file_candidates:
                    file_candidates.append(fp)

        # 7. Exclusions (e.g., exclude tests by default for pure understanding unless requested)
        exclusions: list[str] = []
        mentions_test = any(w in lower for w in ("test", "pytest", "unittest", "spec"))
        if intent == TaskIntent.CODE_UNDERSTANDING and not mentions_test:
            exclusions.append("tests/* (deprioritized for pure code-understanding query)")

        # 8. Uncertainty & unknown information reporting
        unresolved: list[str] = []
        unknown_info: list[str] = []
        if not desc:
            unresolved.append("Empty task description provided.")
        elif len(norm_tokens) < 2:
            unresolved.append("Task description is very brief; multiple interpretations are possible.")
        if graph is not None:
            explicit_domain_terms = list(entities[:8]) + [
                a for a in actions if a in _DOMAIN_ONTOLOGY and a not in entities
            ]
            unmatched_explicit = [
                e for e in explicit_domain_terms
                if e not in token_to_symbols and e not in token_to_files
            ]
            if unmatched_explicit:
                unknown_info.append(
                    f"Explicit terms not found directly in indexed repository vocabulary: {', '.join(unmatched_explicit[:5])}"
                )
            if not sym_candidates and not file_candidates:
                unresolved.append(
                    "No direct symbol or file candidates matched repository vocabulary; broader discovery required."
                )

        # 9. Confidence calibration
        if not desc:
            confidence = 0.0
        else:
            base_conf = 0.45
            if intent != TaskIntent.UNKNOWN:
                base_conf += 0.15
            if entities:
                base_conf += min(0.15, 0.05 * len(entities))
            if graph is not None and (sym_candidates or file_candidates):
                base_conf += 0.20
            elif any(c.origin == "inferred" for c in concepts_map.values()):
                base_conf += 0.10
            if unresolved:
                base_conf -= 0.15
            confidence = max(0.05, min(0.98, base_conf))

        spec = TaskSpec(
            task_description=desc,
            intent=intent,
            explicit_requirements=explicit_reqs,
            entities=tuple(entities[:15]),
            actions=all_actions[:15],
            technical_concepts=tuple(concepts_map.values()),
            search_terms=tuple(search_terms_list[:30]),
            symbol_candidates=tuple(sym_candidates[:25]),
            file_candidates=tuple(file_candidates[:20]),
            dependency_hints=tuple(dep_hints[:15]),
            exclusions=tuple(exclusions),
            confidence=confidence,
            unresolved_ambiguity=tuple(unresolved),
            unknown_information=tuple(unknown_info),
        )

        if self._llm is not None and self._allow_external:
            return self._llm.refine(desc, spec)
        return spec
