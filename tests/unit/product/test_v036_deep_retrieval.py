"""Regression & architectural unit tests for GraphLox 0.3.6 Deep Retrieval Intelligence."""

from __future__ import annotations

from pathlib import Path

from graphlox.studio_product.adaptive_context import classify_task_category
from graphlox.studio_product.retrieval_pipeline import (
    RetrievalFlags,
    _has_unrequested_variant_token,
    analyze_query_intent,
    build_retrieval_index,
    retrieve_deep_graph_grounded,
)
from graphlox.studio_product.service import GraphLoxProductService


def _build_django_like_repo(root: Path) -> Path:
    """Create a realistic mini Django-architecture repository covering all 0.3.6 failure classes."""
    files = {
        "django/core/handlers/base.py": (
            "from django.core.handlers.exception import convert_exception_to_response\n"
            "class BaseHandler:\n"
            "    def load_middleware(self): return []\n"
            "    def get_response_async(self, req): return convert_exception_to_response(req)\n"
        ),
        "django/core/handlers/wsgi.py": (
            "from django.core.handlers.base import BaseHandler\n"
            "class WSGIHandler(BaseHandler):\n"
            "    def __call__(self, env, start): return self.load_middleware()\n"
        ),
        "django/core/handlers/exception.py": (
            "def convert_exception_to_response(req): return req\n"
        ),
        "django/contrib/staticfiles/handlers.py": (
            "class StaticFilesHandlerMixin:\n"
            "    def load_middleware(self): return []\n"
            "    def get_response_async(self, req): return req\n"
        ),
        "django/db/models/query.py": (
            "class QuerySet:\n"
            "    def filter(self, **kw): return self\n"
            "    def select_related(self): return self\n"
        ),
        "django/contrib/admin/filters.py": (
            "class ListFilter:\n"
            "    def queryset(self, req, qs): return qs\n"
        ),
        "django/contrib/auth/hashers.py": (
            "def make_password(pw): return pw\n"
            "def check_password(pw, enc): return pw == enc\n"
        ),
        "django/contrib/auth/base_user.py": (
            "from django.contrib.auth.hashers import check_password\n"
            "class AbstractBaseUser:\n"
            "    def check_password(self, raw): return check_password(raw, '')\n"
        ),
        "django/contrib/auth/templatetags/auth.py": (
            "def render_password_as_hash(v): return str(v)\n"
        ),
        "django/core/files/storage/__init__.py": (
            "from django.core.files.storage.base import Storage\n"
            "from django.core.files.storage.filesystem import FileSystemStorage\n"
        ),
        "django/core/files/storage/base.py": (
            "class Storage:\n"
            "    def save(self, name, content): return name\n"
        ),
        "django/core/files/storage/filesystem.py": (
            "from django.core.files.storage.base import Storage\n"
            "class FileSystemStorage(Storage):\n"
            "    def path(self, name): return name\n"
        ),
        "django/db/models/fields/files.py": (
            "from django.core.files.storage import FileSystemStorage\n"
            "class FileField:\n"
            "    storage = FileSystemStorage()\n"
        ),
        "django/forms/fields.py": (
            "class FileField:\n"
            "    def clean(self, data): return data\n"
        ),
        "django/middleware/security.py": (
            "class SecurityMiddleware:\n"
            "    def process_request(self, req): return None\n"
        ),
        "django/core/cache/backends/locmem.py": (
            "class LocMemCache:\n"
            "    def get(self, key): return None\n"
        ),
        "django/contrib/postgres/serializers.py": (
            "class Serializer:\n"
            "    def serialize(self, obj): return str(obj)\n"
        ),
        "django/core/serializers/__init__.py": (
            "from django.core.serializers.base import Serializer\n"
            "def serialize(fmt, qs): return Serializer()\n"
        ),
        "django/core/serializers/base.py": (
            "class Serializer:\n"
            "    def serialize(self, qs): return ''\n"
        ),
        "django/core/serializers/json.py": (
            "from django.core.serializers.base import Serializer as BaseSerializer\n"
            "class Serializer(BaseSerializer):\n"
            "    def end_object(self, obj): pass\n"
        ),
        # Test suites: handlers, middleware/test_security vs check_framework/test_security,
        # plus a 2-hop test fixture bridge (tests/bridge_suite/tests.py -> helper.py -> storage)
        "tests/handlers/tests.py": (
            "from django.core.handlers.wsgi import WSGIHandler\n"
            "def test_wsgi(): assert WSGIHandler is not None\n"
        ),
        "tests/urlpatterns_reverse/tests.py": (
            "from django.core.handlers.base import BaseHandler\n"
            + "\n".join(f"def test_spam_{i}(): return BaseHandler()" for i in range(25))
            + "\n"
        ),
        "tests/middleware/test_security.py": (
            "from django.middleware.security import SecurityMiddleware\n"
            "def test_hsts(): assert SecurityMiddleware is not None\n"
        ),
        "tests/check_framework/test_security.py": (
            "def test_check_cookie(): assert True\n"
        ),
        "tests/bridge_suite/models.py": (
            "from django.core.files.storage.filesystem import FileSystemStorage\n"
            "STORAGE = FileSystemStorage()\n"
        ),
        "tests/bridge_suite/tests.py": (
            "from tests.bridge_suite.models import STORAGE\n"
            "def test_bridge(): assert STORAGE is not None\n"
        ),
    }
    for rel, content in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    return root


def test_query_intent_extracts_qualified_clause_bound_and_test_cardinality() -> None:
    prompt = (
        "Trace BaseHandler.load_middleware and check_password in django/contrib/auth/hashers.py "
        "plus test_security and handler tests."
    )
    intent = analyze_query_intent(prompt, classify_task_category(prompt))
    assert "BaseHandler.load_middleware" in intent.dotted_symbols
    assert "check_password" in intent.clause_bound_symbols
    assert "django/contrib/auth/hashers.py" in intent.clause_bound_symbols["check_password"]
    assert "handler" in intent.test_topic_words
    assert "test_security" in intent.explicit_test_modules
    assert len(intent.distinct_explicit_test_targets) == 1
    assert "auth" in intent.path_only_dir_tokens


def test_variant_token_allows_compound_camelcase_request_like_locmemcache() -> None:
    assert _has_unrequested_variant_token("django/core/cache/backends/locmem.py", {"locmemcache"}) is False
    assert _has_unrequested_variant_token("django/contrib/postgres/serializers.py", {"serializers", "json"}) is True
    assert _has_unrequested_variant_token("django/contrib/postgres/serializers.py", {"postgres", "serializers"}) is False


def test_qualified_first_and_dedup_edges_prevent_mixin_and_test_spam(tmp_path: Path) -> None:
    repo = _build_django_like_repo(tmp_path / "mini_django")
    svc = GraphLoxProductService(repo)
    svc.index_repository(force_full=True)
    g = svc._engine._ensure_graph()
    idx = build_retrieval_index(g)

    prompt = (
        "Trace WSGIHandler through BaseHandler.load_middleware and "
        "convert_exception_to_response, plus handler tests."
    )
    res = retrieve_deep_graph_grounded(
        repo_root=repo,
        task_description=prompt,
        task_category=classify_task_category(prompt),
        idx=idx,
        raw_snippets=[],
        raw_rels=[],
    )
    sel = set(res["anchor_files"])
    assert "django/core/handlers/wsgi.py" in sel
    assert "django/core/handlers/base.py" in sel
    assert "django/core/handlers/exception.py" in sel
    assert "tests/handlers/tests.py" in sel
    assert "django/contrib/staticfiles/handlers.py" not in sel
    assert "tests/urlpatterns_reverse/tests.py" not in sel


def test_case_aware_and_clause_scoped_symbols_eliminate_cross_app_leaks(tmp_path: Path) -> None:
    repo = _build_django_like_repo(tmp_path / "mini_django")
    svc = GraphLoxProductService(repo)
    svc.index_repository(force_full=True)
    g = svc._engine._ensure_graph()
    idx = build_retrieval_index(g)

    # Case-aware: QuerySet (class) must not pull in ListFilter.queryset (lowercase method)
    res_qs = retrieve_deep_graph_grounded(
        repo_root=repo,
        task_description="Investigate QuerySet in django/db/models/query.py for filter and select_related.",
        task_category="cross_module_deps",
        idx=idx,
        raw_snippets=[],
        raw_rels=[],
    )
    assert "django/db/models/query.py" in res_qs["anchor_files"]
    assert "django/contrib/admin/filters.py" not in res_qs["anchor_files"]

    # Clause-scoped + dir-token isolation: check_password in hashers.py must not pull base_user or templatetags/auth.py
    res_auth = retrieve_deep_graph_grounded(
        repo_root=repo,
        task_description="Inspect make_password and check_password in django/contrib/auth/hashers.py.",
        task_category="test_discovery",
        idx=idx,
        raw_snippets=[],
        raw_rels=[],
    )
    assert "django/contrib/auth/hashers.py" in res_auth["anchor_files"]
    assert "django/contrib/auth/base_user.py" not in res_auth["anchor_files"]
    assert "django/contrib/auth/templatetags/auth.py" not in res_auth["anchor_files"]


def test_graph_affinity_disambiguates_filefield_and_attenuates_unrequested_postgres(tmp_path: Path) -> None:
    repo = _build_django_like_repo(tmp_path / "mini_django")
    svc = GraphLoxProductService(repo)
    svc.index_repository(force_full=True)
    g = svc._engine._ensure_graph()
    idx = build_retrieval_index(g)

    res_ff = retrieve_deep_graph_grounded(
        repo_root=repo,
        task_description="Analyze change impact on FileSystemStorage and Storage in django/core/files/storage including FileField.",
        task_category="change_impact",
        idx=idx,
        raw_snippets=[],
        raw_rels=[],
    )
    sel_ff = set(res_ff["anchor_files"])
    assert "django/core/files/storage/filesystem.py" in sel_ff
    assert "django/core/files/storage/base.py" in sel_ff
    assert "django/db/models/fields/files.py" in sel_ff
    assert "django/forms/fields.py" not in sel_ff

    res_ser = retrieve_deep_graph_grounded(
        repo_root=repo,
        task_description="Trace serializers.serialize() in django/core/serializers/__init__.py through base.Serializer and json.Serializer.",
        task_category="data_flow",
        idx=idx,
        raw_snippets=[],
        raw_rels=[],
    )
    sel_ser = set(res_ser["anchor_files"])
    assert "django/core/serializers/__init__.py" in sel_ser
    assert "django/core/serializers/base.py" in sel_ser
    assert "django/core/serializers/json.py" in sel_ser
    assert "django/contrib/postgres/serializers.py" not in sel_ser


def test_distinct_test_cardinality_and_two_hop_bridge(tmp_path: Path) -> None:
    repo = _build_django_like_repo(tmp_path / "mini_django")
    svc = GraphLoxProductService(repo)
    svc.index_repository(force_full=True)
    g = svc._engine._ensure_graph()
    idx = build_retrieval_index(g)

    # Single named test_security must pick tests/middleware/test_security.py ONLY
    res_sec = retrieve_deep_graph_grounded(
        repo_root=repo,
        task_description="Investigate SecurityMiddleware in django/middleware/security.py and test_security.",
        task_category="bug_investigation",
        idx=idx,
        raw_snippets=[],
        raw_rels=[],
    )
    assert "tests/middleware/test_security.py" in res_sec["anchor_files"]
    assert "tests/check_framework/test_security.py" not in res_sec["anchor_files"]

    # 2-hop Django test fixture bridge should be indexed cleanly
    assert "django/core/files/storage/filesystem.py" in idx["test_suite_indirect_targets"].get(
        "tests/bridge_suite/tests.py", set()
    )


def test_cache_invalidation_and_token_budget_on_file_modification(tmp_path: Path) -> None:
    from graphlox.studio_product.mcp_server import GraphLoxProductMCPServer

    repo = _build_django_like_repo(tmp_path / "mini_django")
    svc = GraphLoxProductService(repo)
    svc.index_repository(force_full=True)
    mcp = GraphLoxProductMCPServer(svc, tool_profile="compact")

    def call_mcp(req_id: int) -> dict:
        resp = mcp.handle_request(
            {
                "jsonrpc": "2.0",
                "id": req_id,
                "method": "tools/call",
                "params": {
                    "name": "get_task_context",
                    "arguments": {
                        "task_description": "Investigate SecurityMiddleware in django/middleware/security.py and test_security.",
                        "mode": "adaptive",
                        "token_budget": 1600,
                    },
                },
            }
        )
        return resp["result"]["structuredContent"]

    r1 = call_mcp(1)
    assert r1["optimization"]["cache_reused"] is False
    assert r1["optimization"]["optimized_tokens"] <= 1600

    r2 = call_mcp(2)
    assert r2["optimization"]["cache_reused"] is True

    # Modify file -> must invalidate cache cleanly
    target = repo / "django/middleware/security.py"
    target.write_text(target.read_text() + "\n# updated\n", encoding="utf-8")
    r3 = call_mcp(3)
    assert r3["optimization"]["cache_reused"] is False
