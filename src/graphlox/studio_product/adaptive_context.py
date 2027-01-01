"""Adaptive Context & Cost Optimization Engine for GraphLox Product Layer (v0.3.1).

Isolated product capability built on top of `RepoIntelligenceEngine` without
modifying frozen ADCO v1.1/v1.2.1 algorithms or historical research files.

Provides:
  - Retrieval modes: `minimal`, `balanced`, `deep`, `adaptive` (with recall guardrails)
  - 8-category task-aware graph-grounded retrieval (resolves explicit paths, symbols,
    1-hop graph dependencies, configuration modules, and matching tests)
  - Complexity-, repo-size-, and confidence-aware adaptive token budgeting
  - Per-snippet body line caps so large classes never starve companion files
  - Overlapping-span & dependency-edge deduplication
  - Distinct multi-layer caching (retrieval-result cache, symbol-span cache,
    repo-stable prefix cache) with strict SHA-256 & graph-mtime invalidation
  - Anthropic prompt-caching payload builder (`build_anthropic_cached_payload`)
  - Verified official provider pricing snapshots & transparent cost accounting
"""

from __future__ import annotations

import hashlib
import re
import threading
import time
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from graphlox.optimization.tokenizer import TiktokenTokenizer
from graphlox.studio_product.retrieval_pipeline import (
    RetrievalFlags,
    build_retrieval_index,
    retrieve_deep_graph_grounded,
)
from graphlox.studio_product.security_util import redact_secrets

VALID_OPTIMIZATION_MODES = ("minimal", "balanced", "deep", "adaptive")

TASK_CATEGORIES = (
    "feature_flow",
    "cross_module_deps",
    "bug_investigation",
    "change_impact",
    "api_route_tracing",
    "data_flow",
    "test_discovery",
    "config_investigation",
    "general",
)

# Official verified pricing snapshots (USD per 1M tokens) — verified 2026-12-31 on claude.com
PRICING_SNAPSHOTS: dict[str, dict[str, Any]] = {
    "claude-sonnet-5-6": {
        "snapshot_date": "2026-12-31",
        "source": "claude.com official pricing",
        "currency": "USD",
        "input_per_1m": 2.00,
        "output_per_1m": 10.00,
        "cache_creation_per_1m": 2.50,  # 1.25x input (5-min TTL)
        "cache_read_per_1m": 0.10,      # 0.05x input (95% discount)
        "min_cacheable_tokens": 1024,
    },
    "claude-haiku-5-5": {
        "snapshot_date": "2026-12-31",
        "source": "claude.com official pricing (<=100K)",
        "currency": "USD",
        "input_per_1m": 0.10,
        "output_per_1m": 0.50,
        "cache_creation_per_1m": 0.125,
        "cache_read_per_1m": 0.01,
        "min_cacheable_tokens": 1024,
    },
    "claude-opus-5-6": {
        "snapshot_date": "2026-12-31",
        "source": "claude.com official pricing",
        "currency": "USD",
        "input_per_1m": 4.00,
        "output_per_1m": 20.00,
        "cache_creation_per_1m": 5.00,
        "cache_read_per_1m": 0.20,
        "min_cacheable_tokens": 1024,
    },
    "claude-sonnet-4-5": {
        "snapshot_date": "2026-12-30",
        "source": "Anthropic historical snapshot",
        "currency": "USD",
        "input_per_1m": 3.00,
        "output_per_1m": 15.00,
        "cache_creation_per_1m": 3.75,
        "cache_read_per_1m": 0.30,
        "min_cacheable_tokens": 1024,
    },
}

_DEEP_KEYWORDS = re.compile(
    r"\b(refactor|architecture|cross-module|migration|security|trace|end-to-end|workflow|multi-file|integration|implement|impact|lifecycle)\b",
    re.I,
)
_MINIMAL_KEYWORDS = re.compile(
    r"\b(explain|what does|where is|find|signature|docstring|define|definition)\b",
    re.I,
)

_CATEGORY_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("test_discovery", re.compile(r"\b(find.*tests?|relevant tests?|test suites?|unit tests?|test_)\b", re.I)),
    ("config_investigation", re.compile(r"\b(config|configuration|settings|global_settings|LazySettings|env|configure\(\))\b", re.I)),
    ("change_impact", re.compile(r"\b(change[- ]impact|impact of|affected.*files|adding a new|hypothetical.*change|downstream effects)\b", re.I)),
    ("bug_investigation", re.compile(r"\b(bug|rejects?|fails?|error|exception|crash|broken|issue|probable cause|duplicate.*delivery)\b", re.I)),
    ("api_route_tracing", re.compile(r"\b(route|routing|url|urlpatterns|endpoint|reverse\(\)|api request|webhook)\b", re.I)),
    ("data_flow", re.compile(r"\b(data[- ]flow|validation|form.*save|ModelForm|full_clean|pipeline|transform|serialize)\b", re.I)),
    ("cross_module_deps", re.compile(r"\b(cross-module|interacts?.*with|dependency|dependencies|callers?|callees?|compiler|backend)\b", re.I)),
    ("feature_flow", re.compile(r"\b(lifecycle|feature[- ]flow|trace.*complete|entry point|workflow|middleware chain|dispatch)\b", re.I)),
)

_STOP_WORDS = {
    "the", "and", "for", "with", "from", "that", "this", "into", "across", "how",
    "what", "where", "when", "does", "using", "through", "including", "identify",
    "trace", "investigate", "analyze", "explain", "complete", "relevant", "files",
    "file", "code", "source", "class", "classes", "method", "methods", "function",
    "functions", "module", "modules", "django", "repository", "provide", "concise",
    "change", "impact", "adding", "option", "would", "need", "updates", "modify",
    "reported", "valid", "behind", "check", "find", "plus", "all", "new", "its",
}


def classify_task_category(task_description: str) -> str:
    """Classify a natural-language task into one of 8 GraphLox retrieval categories."""
    text = (task_description or "").strip()
    for cat, pat in _CATEGORY_PATTERNS:
        if pat.search(text):
            return cat
    return "general"


def calculate_provider_cost(
    *,
    model: str,
    input_tokens: int,
    output_tokens: int,
    cache_creation_tokens: int = 0,
    cache_read_tokens: int = 0,
    pricing_override: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Calculate exact cost breakdown from provider-reported token counts."""
    snap = pricing_override or PRICING_SNAPSHOTS.get(model)
    if not snap:
        return {
            "priced": False,
            "model": model,
            "total_cost_usd": None,
            "input_cost_usd": None,
            "output_cost_usd": None,
            "cache_creation_cost_usd": None,
            "cache_read_cost_usd": None,
            "currency": "USD",
            "note": f"No pricing snapshot registered for model {model!r}.",
        }
    in_c = (max(0, int(input_tokens)) / 1_000_000.0) * float(snap["input_per_1m"])
    out_c = (max(0, int(output_tokens)) / 1_000_000.0) * float(snap["output_per_1m"])
    cc_c = (max(0, int(cache_creation_tokens)) / 1_000_000.0) * float(
        snap.get("cache_creation_per_1m", snap["input_per_1m"] * 1.25)
    )
    cr_c = (max(0, int(cache_read_tokens)) / 1_000_000.0) * float(
        snap.get("cache_read_per_1m", snap["input_per_1m"] * 0.05)
    )
    total = in_c + out_c + cc_c + cr_c
    return {
        "priced": True,
        "model": model,
        "total_cost_usd": round(total, 8),
        "input_cost_usd": round(in_c, 8),
        "output_cost_usd": round(out_c, 8),
        "cache_creation_cost_usd": round(cc_c, 8),
        "cache_read_cost_usd": round(cr_c, 8),
        "currency": str(snap.get("currency", "USD")),
        "pricing_snapshot": dict(snap),
    }


def estimate_adaptive_budget(
    task_description: str,
    max_budget: int,
    mode: str = "adaptive",
    *,
    task_category: str | None = None,
    repo_file_count: int = 0,
    anchor_count: int = 0,
) -> tuple[int, str]:
    """Choose a task-, category-, and repo-size-appropriate token budget with recall safety."""
    cap = max(300, int(max_budget))
    cat = task_category or classify_task_category(task_description)

    if mode == "minimal":
        # Recall-safe floor (600 tokens minimum) so symbol index + dependency map are never starved
        return min(cap, max(600, int(cap * 0.42))), "minimal_recall_safe_42pct"
    if mode == "balanced":
        return min(cap, max(900, int(cap * 0.62))), "balanced_62pct"
    if mode == "deep":
        return cap, "deep_full_budget"

    text = task_description.strip()
    words = len(text.split())
    has_deep = bool(_DEEP_KEYWORDS.search(text)) or cat in (
        "feature_flow",
        "cross_module_deps",
        "change_impact",
        "data_flow",
    )
    has_minimal = bool(_MINIMAL_KEYWORDS.search(text)) and not has_deep
    path_mentions = len(re.findall(r"[\w\-]+/[\w\-./]+", text))
    sym_mentions = len(re.findall(r"`?[A-Z][A-Za-z0-9_]+`?", text))

    # Scale slightly for large repositories (>500 files) where cross-module evidence needs room
    scale = 1.05 if repo_file_count >= 500 else 1.0

    if has_minimal and words <= 18 and path_mentions <= 1 and sym_mentions <= 2 and anchor_count <= 2:
        target = min(cap, max(650, int(cap * 0.42 * scale)))
        return target, f"adaptive_simple_{cat}"
    if has_deep or words >= 40 or path_mentions >= 2 or sym_mentions >= 4 or anchor_count >= 4:
        target = min(cap, max(1400, int(cap * 0.72 * scale)))
        return target, f"adaptive_complex_{cat}"
    target = min(cap, max(1000, int(cap * 0.56 * scale)))
    return target, f"adaptive_standard_{cat}"


def deduplicate_snippets(snippets: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    """Eliminate duplicate symbols and overlapping line ranges within the same file."""
    seen_ids: set[str] = set()
    by_file: dict[str, list[dict[str, Any]]] = {}
    ordered_files: list[str] = []
    removed = 0

    for sn in snippets:
        nid = str(sn.get("node_id") or "")
        if nid and nid in seen_ids:
            removed += 1
            continue
        if nid:
            seen_ids.add(nid)
        fp = str(sn.get("file_path") or "")
        if fp not in by_file:
            by_file[fp] = []
            ordered_files.append(fp)
        s1 = int(sn.get("start_line") or 0)
        e1 = int(sn.get("end_line") or s1)
        contained = False
        replaced_idx: int | None = None
        for idx, existing in enumerate(by_file[fp]):
            s0 = int(existing.get("start_line") or 0)
            e0 = int(existing.get("end_line") or s0)
            if s0 > 0 and s1 > 0:
                if s1 >= s0 and e1 <= e0:
                    contained = True
                    break
                if s1 <= s0 and e1 >= e0:
                    replaced_idx = idx
                    break
        if contained:
            removed += 1
        elif replaced_idx is not None:
            by_file[fp][replaced_idx] = sn
            removed += 1
        else:
            by_file[fp].append(sn)

    deduped: list[dict[str, Any]] = []
    for fp in ordered_files:
        deduped.extend(by_file[fp])
    return deduped, removed


def deduplicate_relationships(rels: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    """Remove duplicate dependency edges across multiple graph paths."""
    seen: set[tuple[str, str, str]] = set()
    out: list[dict[str, Any]] = []
    removed = 0
    for r in rels:
        key = (
            str(r.get("source") or r.get("source_id") or ""),
            str(r.get("relationship") or r.get("kind") or ""),
            str(r.get("target") or r.get("target_id") or ""),
        )
        if key in seen:
            removed += 1
            continue
        seen.add(key)
        out.append(r)
    return out, removed


def _extract_query_signals(task_description: str) -> dict[str, Any]:
    """Extract explicit file paths, CamelCase/snake_case symbols, config constants, and keywords."""
    text = task_description or ""
    # Explicit path fragments (e.g. django/middleware/csrf.py, sql/compiler.py, tests/handlers/tests.py)
    path_frags = sorted(
        {
            m.strip("`'\".,:;()[]")
            for m in re.findall(r"[A-Za-z0-9_.\-]+/[A-Za-z0-9_.\-/]+(?:\.[A-Za-z0-9]+)?", text)
            if len(m) >= 4
        }
    )
    # Explicit .py/.js/.ts/.go basenames (e.g. global_settings.py, request.py)
    file_basenames = sorted(
        {
            m.strip("`'\".,:;()[]")
            for m in re.findall(r"\b[A-Za-z0-9_]+\.(?:py|js|ts|tsx|go|rs|java)\b", text)
        }
    )
    # Dotted expressions like BaseHandler.load_middleware or HttpResponse.set_cookie
    dotted_syms: list[str] = []
    for m in re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*\.[A-Za-z_][A-Za-z0-9_]*)\b", text):
        if not re.search(r"\.(?:py|js|ts|tsx|go|rs|java)$", m):
            dotted_syms.append(m)
            parts = m.split(".")
            dotted_syms.extend(parts)
    # CamelCase class names (including acronym-prefixed names like WSGIHandler, URLResolver, SQLCompiler, ASGIHandler)
    camel_syms = re.findall(r"\b[A-Z][A-Za-z0-9]*[a-z][A-Za-z0-9]*\b", text)
    # snake_case / dunder / private method identifiers
    snake_syms = re.findall(r"\b_?[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b", text)
    # UPPER_SNAKE config constants (e.g. CSRF_TRUSTED_ORIGINS)
    const_syms = re.findall(r"\b[A-Z][A-Z0-9]+(?:_[A-Z0-9]+)+\b", text)
    # Call-syntax functions like path(), include(), reverse(), configure()
    call_syms = re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(", text)

    symbols = sorted(
        {
            s
            for s in (*dotted_syms, *camel_syms, *snake_syms, *const_syms, *call_syms)
            if len(s) >= 3 and s.lower() not in _STOP_WORDS
        }
    )
    keywords = sorted(
        {
            w.lower()
            for w in re.findall(r"[A-Za-z_][A-Za-z0-9_]{2,}", text)
            if w.lower() not in _STOP_WORDS
        }
    )
    return {
        "path_frags": path_frags,
        "file_basenames": file_basenames,
        "symbols": symbols,
        "const_syms": const_syms,
        "keywords": keywords,
    }


def build_anthropic_cached_payload(
    *,
    model: str,
    system_prompt: str,
    stable_repo_prefix: str,
    dynamic_task_prompt: str,
    tools: list[dict[str, Any]] | None = None,
    max_tokens: int = 2048,
) -> dict[str, Any]:
    """Construct an Anthropic Messages API request with verified `cache_control` breakpoints.

    Places `{"type": "ephemeral"}` on:
      1. Stable system prompt block
      2. Last tool definition (if tools are supplied)
      3. Stable repository prefix block inside the initial user message (separated from dynamic task)
    Checks official `min_cacheable_tokens` (1,024) eligibility without fabricating provider cache hits.
    """
    tok = TiktokenTokenizer()
    snap = PRICING_SNAPSHOTS.get(model, PRICING_SNAPSHOTS["claude-sonnet-5-6"])
    min_tok = int(snap.get("min_cacheable_tokens", 1024))

    sys_tokens = tok.count_tokens(system_prompt)
    prefix_tokens = tok.count_tokens(stable_repo_prefix)
    tool_tokens = tok.count_tokens(str(tools)) if tools else 0
    combined_cacheable = sys_tokens + tool_tokens + prefix_tokens
    prefix_sha = hashlib.sha256(f"{system_prompt}\n{stable_repo_prefix}".encode("utf-8")).hexdigest()

    system_blocks: list[dict[str, Any]] = [
        {"type": "text", "text": system_prompt, "cache_control": {"type": "ephemeral"}}
    ]
    cached_tools: list[dict[str, Any]] = []
    if tools:
        for i, t in enumerate(tools):
            td = dict(t)
            if i == len(tools) - 1:
                td["cache_control"] = {"type": "ephemeral"}
            cached_tools.append(td)

    user_blocks: list[dict[str, Any]] = []
    if stable_repo_prefix.strip():
        user_blocks.append(
            {
                "type": "text",
                "text": stable_repo_prefix,
                "cache_control": {"type": "ephemeral"},
            }
        )
    user_blocks.append({"type": "text", "text": dynamic_task_prompt})

    payload: dict[str, Any] = {
        "model": model,
        "max_tokens": max_tokens,
        "system": system_blocks,
        "messages": [{"role": "user", "content": user_blocks}],
    }
    if cached_tools:
        payload["tools"] = cached_tools

    return {
        "payload": payload,
        "cache_metadata": {
            "model": model,
            "min_cacheable_tokens": min_tok,
            "system_tokens": sys_tokens,
            "tool_schema_tokens": tool_tokens,
            "stable_prefix_tokens": prefix_tokens,
            "combined_cacheable_tokens": combined_cacheable,
            "cache_eligible": combined_cacheable >= min_tok,
            "stable_prefix_sha256": prefix_sha,
            "breakpoints_count": 1 + (1 if cached_tools else 0) + (1 if stable_repo_prefix.strip() else 0),
            "provider_verified": False,  # Becomes True only after real Anthropic API returns cache_read/write > 0
        },
    }


@dataclass
class _CacheEntry:
    cache_key: str
    file_hashes: dict[str, str]
    graph_mtime_ns: int
    payload: dict[str, Any]
    created_at: float


class AdaptiveContextOptimizer:
    """Product-layer adaptive context optimization with 5-layer cache separation & graph-grounded retrieval."""

    def __init__(self, repo_root: Path, *, max_cache_entries: int = 64) -> None:
        self._root = repo_root.resolve()
        self._tokenizer = TiktokenTokenizer()
        self._lock = threading.RLock()
        # Distinct caching layers:
        # Layer 2: retrieval-result cache
        self._cache: dict[str, _CacheEntry] = {}
        # Layer 3: symbol-span cache keyed by (rel_path, s, e, max_lines, sha256)
        self._symbol_cache: dict[tuple[str, int, int, int, str], str] = {}
        # Layer 4: repo-stable prefix cache keyed by (repo_name, graph_mtime_ns)
        self._prefix_cache: dict[tuple[str, int], tuple[str, int, str]] = {}
        # Pre-indexed graph lookup cache keyed by graph_mtime_ns (eliminates O(V+E) scans per query)
        self._graph_index_cache: dict[int, dict[str, Any]] = {}
        # Lightweight content cache for Stage 7 reranker (invalidated with graph_mtime_ns)
        self._content_cache: dict[str, str] = {}
        self._content_cache_mtime: int = -1
        self._max_entries = max(8, max_cache_entries)

    def _file_sha256(self, rel_path: str) -> str | None:
        p = (self._root / rel_path).resolve()
        try:
            p.relative_to(self._root)
        except ValueError:
            return None
        if not p.is_file():
            return None
        return hashlib.sha256(p.read_bytes()).hexdigest()

    def _graph_mtime(self, graph_db: Path) -> int:
        """Return a WAL-aware integer fingerprint of the graph database (mtime + size + WAL state).

        In SQLite WAL mode, incremental writes may modify ``<db>-wal`` without changing the
        main database file's mtime until checkpointing. Incorporating both files' mtime_ns and
        byte sizes guarantees immediate cache invalidation across every file/edge/graph mutation.
        """
        parts: list[int] = []
        for p in (graph_db, Path(f"{graph_db}-wal")):
            try:
                st = p.stat()
                parts.append(st.st_mtime_ns)
                parts.append(st.st_size)
            except OSError:
                parts.append(0)
                parts.append(0)
        digest = hashlib.blake2b(
            "|".join(str(x) for x in parts).encode("ascii"),
            digest_size=8,
        ).digest()
        return int.from_bytes(digest, "big")

    def _make_cache_key(self, task_description: str, mode: str, budget: int, cache_friendly: bool) -> str:
        norm = " ".join(task_description.strip().lower().split())
        raw = f"{norm}|{mode}|{budget}|{int(cache_friendly)}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]

    def invalidate_all(self) -> None:
        with self._lock:
            self._cache.clear()
            self._symbol_cache.clear()
            self._prefix_cache.clear()
            self._graph_index_cache.clear()
            self._content_cache.clear()
            self._content_cache_mtime = -1

    def try_get_cached(
        self,
        *,
        task_description: str,
        graph_db: Path,
        max_budget: int,
        mode: str = "adaptive",
        enable_dedup: bool = True,
        cache_friendly: bool = True,
        enable_task_aware_retrieval: bool = True,
    ) -> dict[str, Any] | None:
        """Fast pre-retrieval cache lookup with strict graph-mtime and per-file SHA-256 validation."""
        t0 = time.perf_counter()
        cur_mtime = self._graph_mtime(graph_db)
        cache_key = self._make_cache_key(
            f"{task_description}|{int(enable_task_aware_retrieval)}|{int(enable_dedup)}",
            mode,
            max_budget,
            cache_friendly,
        )
        with self._lock:
            entry = self._cache.get(cache_key)
            if entry is None or entry.graph_mtime_ns != cur_mtime:
                return None
            still_fresh = all(
                self._file_sha256(fp) == expected_h
                for fp, expected_h in entry.file_hashes.items()
            )
            if not still_fresh:
                self._cache.pop(cache_key, None)
                return None
            reused = dict(entry.payload)
            reused["cache_reused"] = True
            reused["optimization_duration_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
            return reused

    def _get_graph_index(self, graph: Any, graph_mtime_ns: int) -> dict[str, Any]:
        """Build or reuse O(1) symbol/file/edge lookup structures keyed by graph_mtime_ns."""
        with self._lock:
            cached = self._graph_index_cache.get(graph_mtime_ns)
            if cached is not None:
                return cached

        idx = build_retrieval_index(graph)
        with self._lock:
            self._graph_index_cache.clear()
            self._graph_index_cache[graph_mtime_ns] = idx
            if self._content_cache_mtime != graph_mtime_ns:
                self._content_cache.clear()
                self._content_cache_mtime = graph_mtime_ns
        return idx

    def cache_stats(self) -> dict[str, int]:
        with self._lock:
            return {
                "retrieval_cache_entries": len(self._cache),
                "symbol_cache_entries": len(self._symbol_cache),
                "prefix_cache_entries": len(self._prefix_cache),
            }

    def _read_symbol_span(self, sn: dict[str, Any], *, tight: bool, max_lines: int = 45) -> str:
        raw_inline = sn.get("content") or sn.get("code") or sn.get("source")
        if isinstance(raw_inline, str) and raw_inline.strip():
            lines = raw_inline.splitlines()
            if len(lines) > max_lines:
                lines = lines[:max_lines] + [f"... ({len(lines) - max_lines} more lines omitted)"]
            return redact_secrets("\n".join(lines))
        rel = str(sn.get("file_path") or "")
        if not rel:
            return ""
        sha = self._file_sha256(rel)
        if sha is None:
            return ""
        p = (self._root / rel).resolve()
        s_key = "start_line" if tight else "context_start_line"
        e_key = "end_line" if tight else "context_end_line"
        s_raw = int(sn.get(s_key) or sn.get("start_line") or 1)
        e_raw = int(sn.get(e_key) or sn.get("end_line") or (s_raw + max_lines - 1))

        sym_key = (rel, s_raw, e_raw, max_lines, sha)
        with self._lock:
            cached = self._symbol_cache.get(sym_key)
            if cached is not None:
                return cached

        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        if not lines:
            return ""
        s = max(1, min(s_raw, len(lines)))
        e = max(s, min(e_raw, len(lines)))
        span = lines[s - 1 : e]
        if len(span) > max_lines:
            omitted = len(span) - max_lines
            span = span[:max_lines] + [f"# ... ({omitted} lines omitted; read {rel}:{s + max_lines}-{e} if needed)"]
        text = redact_secrets("\n".join(span))
        with self._lock:
            if len(self._symbol_cache) > 1024:
                self._symbol_cache.clear()
            self._symbol_cache[sym_key] = text
        return text

    def _retrieve_graph_grounded(
        self,
        *,
        task_description: str,
        task_category: str,
        graph: Any,
        raw_snippets: list[dict[str, Any]],
        raw_rels: list[dict[str, Any]],
        graph_mtime_ns: int = 0,
        flags: RetrievalFlags = RetrievalFlags(),
    ) -> dict[str, Any]:
        """Task-aware deep graph-grounded retrieval using the 0.3.6 10-stage pipeline."""
        if graph is None:
            return {
                "snippets": raw_snippets,
                "relationships": raw_rels,
                "anchor_files": sorted({str(s.get("file_path") or "") for s in raw_snippets if s.get("file_path")}),
                "confidence": "medium" if raw_snippets else "low",
                "missing_evidence": [] if raw_snippets else ["No graph available for symbol/dependency resolution."],
            }

        idx = self._get_graph_index(graph, graph_mtime_ns)
        return retrieve_deep_graph_grounded(
            repo_root=self._root,
            task_description=task_description,
            task_category=task_category,
            idx=idx,
            raw_snippets=raw_snippets,
            raw_rels=raw_rels,
            flags=flags,
            content_cache=self._content_cache,
        )

    def get_stable_repo_prefix(
        self,
        *,
        repo_name: str,
        major_modules: list[dict[str, Any]],
        graph_mtime_ns: int,
    ) -> tuple[str, int, str]:
        """Layer 4: Truly repository-stable prefix (independent of task query for prompt-cache hits)."""
        key = (repo_name, graph_mtime_ns)
        with self._lock:
            cached = self._prefix_cache.get(key)
            if cached is not None:
                return cached
        mod_lines = [f"- `{m['module']}` ({m['files']}f/{m['symbols']}s)" for m in major_modules[:8]]
        prefix = f"# Repo: {repo_name}\nModules: " + (", ".join(mod_lines) if mod_lines else "single-module")
        toks = self._tokenizer.count_tokens(prefix)
        sha = hashlib.sha256(prefix.encode("utf-8")).hexdigest()
        with self._lock:
            self._prefix_cache[key] = (prefix, toks, sha)
        return prefix, toks, sha

    def format_cache_friendly_context(
        self,
        *,
        repo_name: str,
        major_modules: list[dict[str, Any]],
        snippets: list[dict[str, Any]],
        relationships: list[dict[str, Any]],
        task_description: str,
        token_budget: int,
        tight_spans: bool = False,
        graph_mtime_ns: int = 0,
        task_category: str = "general",
        confidence: str = "medium",
        missing_evidence: list[str] | None = None,
    ) -> dict[str, Any]:
        """Render compact, recall-safe Stable Prefix -> Dynamic Task Context layout."""
        stable_prefix, stable_tokens, stable_sha = self.get_stable_repo_prefix(
            repo_name=repo_name,
            major_modules=major_modules,
            graph_mtime_ns=graph_mtime_ns,
        )

        # Always emit compact file/symbol index + dependency map FIRST (recall guardrail!)
        idx_lines = [
            f"- `{s['file_path']}:{s.get('start_line', 1)}-{s.get('end_line', '?')}` `{s['qualified_name']}` ({s.get('reason', 'match')})"
            for s in snippets[:12]
        ]
        rel_lines = sorted(
            {
                f"- `{r.get('source', r.get('source_id', ''))}` -[{r.get('relationship', r.get('kind', 'rel'))}]-> `{r.get('target', r.get('target_id', ''))}`"
                for r in relationships[:15]
            }
        )

        header_parts = [
            f"## Task Context ({task_category} | confidence={confidence})",
            "### Relevant Files & Symbols\n" + ("\n".join(idx_lines) if idx_lines else "- (none)"),
        ]
        if rel_lines:
            header_parts.append("### Established Dependencies\n" + "\n".join(rel_lines))
        if missing_evidence:
            header_parts.append("### Missing / Follow-up\n" + "\n".join(f"- {m}" for m in missing_evidence))

        header_block = "\n\n".join(header_parts)
        used_tokens = stable_tokens + self._tokenizer.count_tokens(header_block) + 20

        # Dynamically bound per-snippet lines so every anchor file gets source representation
        max_lines_per_snippet = 18 if tight_spans else (28 if len(snippets) >= 5 else 40)
        code_parts: list[str] = []
        included_snippets: list[dict[str, Any]] = []
        indexed_only_snippets: list[dict[str, Any]] = []

        for sn in snippets[:12]:
            code = self._read_symbol_span(sn, tight=tight_spans, max_lines=max_lines_per_snippet)
            if not code:
                indexed_only_snippets.append(sn)
                continue
            blk = (
                f"### `{sn['file_path']}` L{sn.get('start_line', 1)}-{sn.get('end_line', '?')} `{sn['qualified_name']}`\n"
                f"```\n{code}\n```"
            )
            b_toks = self._tokenizer.count_tokens(blk)
            if used_tokens + b_toks > token_budget:
                # Try a compact 10-line signature excerpt before skipping body
                short_code = self._read_symbol_span(sn, tight=True, max_lines=10)
                short_blk = f"### `{sn['file_path']}` L{sn.get('start_line', 1)}-{sn.get('end_line', '?')} `{sn['qualified_name']}`\n```\n{short_code}\n```"
                sb_toks = self._tokenizer.count_tokens(short_blk)
                if short_code and used_tokens + sb_toks <= token_budget:
                    code_parts.append(short_blk)
                    used_tokens += sb_toks
                    included_snippets.append(sn)
                else:
                    indexed_only_snippets.append(sn)
                continue
            code_parts.append(blk)
            used_tokens += b_toks
            included_snippets.append(sn)

        # True when every selected snippet has its full untruncated body already included (no follow-up read needed!)
        truncated_any = any("lines omitted" in p for p in code_parts)
        complete_source_included = bool(included_snippets) and len(indexed_only_snippets) == 0 and not truncated_any

        # Recall guardrail: selected_snippets always preserves all indexed anchor snippets
        all_preserved = included_snippets + indexed_only_snippets
        dyn_sections = [header_block]
        if code_parts:
            dyn_sections.append("### Source Excerpts\n" + "\n\n".join(code_parts))
        dynamic_suffix = "\n\n".join(dyn_sections)
        rendered = f"{stable_prefix}\n\n{dynamic_suffix}"
        total_tokens = self._tokenizer.count_tokens(rendered)
        return {
            "rendered_context": rendered,
            "stable_prefix": stable_prefix,
            "dynamic_suffix": dynamic_suffix,
            "tokens_used": total_tokens,
            "stable_prefix_tokens": stable_tokens,
            "stable_prefix_sha256": stable_sha,
            "dynamic_suffix_tokens": max(0, total_tokens - stable_tokens),
            "included_snippets": all_preserved,
            "body_snippets_count": len(included_snippets),
            "complete_source_included": complete_source_included,
        }

    def optimize(
        self,
        *,
        task_description: str,
        raw_result: dict[str, Any],
        repo_name: str,
        major_modules: list[dict[str, Any]],
        graph_db: Path,
        max_budget: int,
        mode: str = "adaptive",
        enable_dedup: bool = True,
        enable_reuse: bool = True,
        cache_friendly: bool = True,
        graph: Any = None,
        repo_file_count: int = 0,
        enable_task_aware_retrieval: bool = True,
        bypass_cache: bool = False,
    ) -> dict[str, Any]:
        """Run adaptive optimization with task-aware graph retrieval & strict hash-based cache invalidation."""
        if mode not in VALID_OPTIMIZATION_MODES:
            raise ValueError(f"Unsupported optimization mode {mode!r}; expected one of {VALID_OPTIMIZATION_MODES}")

        t0 = time.perf_counter()
        task_category = classify_task_category(task_description)
        cur_mtime = self._graph_mtime(graph_db)

        # Pre-check retrieval cache (keyed by task + mode + max_budget + flags)
        cache_key = self._make_cache_key(
            f"{task_description}|{int(enable_task_aware_retrieval)}|{int(enable_dedup)}",
            mode,
            max_budget,
            cache_friendly,
        )
        if enable_reuse and not bypass_cache:
            with self._lock:
                entry = self._cache.get(cache_key)
                if entry is not None and entry.graph_mtime_ns == cur_mtime:
                    still_fresh = all(
                        self._file_sha256(fp) == expected_h
                        for fp, expected_h in entry.file_hashes.items()
                    )
                    if still_fresh:
                        reused = dict(entry.payload)
                        reused["cache_reused"] = True
                        reused["optimization_duration_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
                        return reused
                    self._cache.pop(cache_key, None)

        baseline_rendered = redact_secrets(str(raw_result.get("rendered_context") or ""))
        baseline_tokens = self._tokenizer.count_tokens(baseline_rendered) if baseline_rendered else 0

        raw_snippets = list(raw_result.get("selected_snippets") or [])
        raw_rels = list(raw_result.get("relationships") or [])

        if enable_task_aware_retrieval and graph is not None:
            grounded = self._retrieve_graph_grounded(
                task_description=task_description,
                task_category=task_category,
                graph=graph,
                raw_snippets=raw_snippets,
                raw_rels=raw_rels,
                graph_mtime_ns=cur_mtime,
            )
            cand_snippets = grounded["snippets"]
            cand_rels = grounded["relationships"]
            confidence = grounded["confidence"]
            missing_evidence = grounded["missing_evidence"]
            anchor_count = len(grounded["anchor_files"])
        else:
            cand_snippets = raw_snippets
            cand_rels = raw_rels
            confidence = "medium" if raw_snippets else "low"
            missing_evidence = []
            anchor_count = len({str(s.get("file_path") or "") for s in raw_snippets if s.get("file_path")})

        eff_budget, budget_reason = estimate_adaptive_budget(
            task_description,
            max_budget,
            mode=mode,
            task_category=task_category,
            repo_file_count=repo_file_count,
            anchor_count=anchor_count,
        )

        if enable_dedup:
            snippets, dup_syms_removed = deduplicate_snippets(cand_snippets)
            rels, dup_rels_removed = deduplicate_relationships(cand_rels)
        else:
            snippets, dup_syms_removed = cand_snippets, 0
            rels, dup_rels_removed = cand_rels, 0

        if cache_friendly:
            tight = mode == "minimal" or budget_reason.startswith("adaptive_simple_")
            formatted = self.format_cache_friendly_context(
                repo_name=repo_name,
                major_modules=major_modules,
                snippets=snippets,
                relationships=rels,
                task_description=task_description,
                token_budget=eff_budget,
                tight_spans=tight,
                graph_mtime_ns=cur_mtime,
                task_category=task_category,
                confidence=confidence,
                missing_evidence=missing_evidence,
            )
            opt_rendered = formatted["rendered_context"]
            opt_tokens = formatted["tokens_used"]
            stable_toks = formatted["stable_prefix_tokens"]
            stable_sha = formatted["stable_prefix_sha256"]
            final_snippets = formatted["included_snippets"]
            complete_source = bool(formatted.get("complete_source_included", False))
        else:
            opt_rendered = baseline_rendered
            opt_tokens = baseline_tokens
            stable_toks = 0
            stable_sha = ""
            final_snippets = snippets
            complete_source = False

        selected_files = sorted({str(s["file_path"]) for s in final_snippets if s.get("file_path")})
        tokens_saved = max(0, baseline_tokens - opt_tokens)
        sufficient = confidence == "high" and not missing_evidence

        payload = {
            "mode": mode,
            "task_category": task_category,
            "confidence": confidence,
            "sufficient_to_proceed": sufficient,
            "complete_source_included": complete_source,
            "missing_evidence": missing_evidence,
            "budget_reason": budget_reason,
            "requested_max_budget": max_budget,
            "effective_budget": eff_budget,
            "baseline_tokens": baseline_tokens,
            "optimized_tokens": opt_tokens,
            "tokens_saved": tokens_saved,
            "duplicate_symbols_removed": dup_syms_removed,
            "duplicate_relationships_removed": dup_rels_removed,
            "symbols_selected": len(final_snippets),
            "dependencies_selected": len(rels),
            "selected_files": selected_files,
            "selected_snippets": final_snippets,
            "relationships": rels,
            "rendered_context": opt_rendered,
            "stable_prefix_tokens": stable_toks,
            "stable_prefix_sha256": stable_sha,
            "cache_reused": False,
            "measurement_source": "graphlox_telemetry",
            "optimization_duration_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }

        if enable_reuse and selected_files:
            f_hashes = {fp: h for fp in selected_files if (h := self._file_sha256(fp)) is not None}
            with self._lock:
                if len(self._cache) >= self._max_entries:
                    oldest = min(self._cache.items(), key=lambda kv: kv[1].created_at)[0]
                    self._cache.pop(oldest, None)
                self._cache[cache_key] = _CacheEntry(
                    cache_key=cache_key,
                    file_hashes=f_hashes,
                    graph_mtime_ns=cur_mtime,
                    payload=dict(payload),
                    created_at=time.time(),
                )

        return payload
