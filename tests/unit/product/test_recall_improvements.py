"""Regression tests for Task-Aware Retrieval Engine recall & literal-index upgrades."""

from __future__ import annotations

from pathlib import Path

from graphlox.product import (
    FilteredLiteralIndex,
    TaskAwareRetrievalEngine,
    classify_literal,
)


def _build_cli_config_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "app_repo"
    (repo / "app").mkdir(parents=True)
    (repo / "docs").mkdir(parents=True)

    # Function name does NOT mention cache, config key, env var, or error phrase
    (repo / "app" / "flags.py").write_text(
        "import os\n\n"
        "def register_options(parser):\n"
        '    parser.add_argument("--enable-cache", action="store_true")\n'
        '    parser.add_argument("--max-retry-limit", type=int, default=3)\n'
        '    ttl = os.environ.get("GRAPHLOX_CACHE_TTL", "60")\n'
        "    return ttl\n",
        encoding="utf-8",
    )
    (repo / "app" / "routes.py").write_text(
        "def register_handlers(router):\n"
        '    router.post("/api/v1/webhooks/refund", handle_event)\n'
        "    return router\n\n"
        "def handle_event(payload):\n"
        "    if payload.get('amount', 0) < 0:\n"
        '        raise ValueError("Transaction reversal exceeds settled amount")\n'
        "    return True\n",
        encoding="utf-8",
    )
    (repo / "app" / "sessions.py").write_text(
        "class SessionManager:\n"
        "    def dispatch(self, method: str, url: str) -> str:\n"
        "        return f'{method.upper()} {url}'\n",
        encoding="utf-8",
    )
    # Large noisy file that should NOT starve out other relevant files under diversity pass
    big_lines = ["class HugeHelper:"]
    for i in range(45):
        big_lines.append(f"    def helper_step_{i}(self, x):")
        big_lines.append(f"        return x + {i}")
    (repo / "app" / "huge_helper.py").write_text("\n".join(big_lines) + "\n", encoding="utf-8")

    # Docs file should be ignored by FilteredLiteralIndex
    (repo / "docs" / "sample_doc.py").write_text(
        'DOC_FLAG = "--enable-cache"\n',
        encoding="utf-8",
    )
    return repo


def test_classify_literal_filters_high_signal_types_only() -> None:
    assert classify_literal("--enable-cache") == "cli_flag"
    assert classify_literal("max-retry-limit") == "config_key"
    assert classify_literal("GRAPHLOX_CACHE_TTL") == "env_var"
    assert classify_literal("/api/v1/webhooks/refund") == "route_path"
    assert (
        classify_literal("Transaction reversal exceeds settled amount", in_error_call=True)
        == "error_message"
    )
    # Ordinary prose outside error calls must NOT be indexed
    assert classify_literal("just a regular sentence in a docstring", in_error_call=False) is None
    assert classify_literal("x") is None


def test_cli_flag_config_key_env_var_route_and_error_message_retrieval(tmp_path: Path) -> None:
    repo = _build_cli_config_repo(tmp_path)
    engine = TaskAwareRetrievalEngine.from_repository(repo)

    lit_idx = FilteredLiteralIndex.build(engine.graph, repo)
    # Docs file must be excluded from literal index
    assert all(not h.relative_path.startswith("docs/") for h in lit_idx.lookup_exact("--enable-cache"))

    # 1. CLI flag retrieval (--enable-cache)
    r_cli = engine.retrieve("Fix the --enable-cache CLI option.", token_budget=2000)
    assert "app/flags.py" in r_cli.budget_result.selected_files
    assert all(b.is_fresh and b.provenance == "disk_verified" for b in r_cli.budget_result.selected_blocks)

    # 2. Config key retrieval (max-retry-limit)
    r_cfg = engine.retrieve("The max-retry-limit option is ignored.", token_budget=2000)
    assert "app/flags.py" in r_cfg.budget_result.selected_files

    # 3. Environment variable retrieval (GRAPHLOX_CACHE_TTL)
    r_env = engine.retrieve("Respect GRAPHLOX_CACHE_TTL when reading settings.", token_budget=2000)
    assert "app/flags.py" in r_env.budget_result.selected_files

    # 4. Route path retrieval (/api/v1/webhooks/refund)
    r_route = engine.retrieve("Debug handler for /api/v1/webhooks/refund.", token_budget=2000)
    assert "app/routes.py" in r_route.budget_result.selected_files

    # 5. Error-message retrieval
    r_err = engine.retrieve(
        "Fix bug causing Transaction reversal exceeds settled amount error.",
        token_budget=2000,
    )
    assert "app/routes.py" in r_err.budget_result.selected_files


def test_bare_filename_with_line_number_resolution(tmp_path: Path) -> None:
    repo = _build_cli_config_repo(tmp_path)
    engine = TaskAwareRetrievalEngine.from_repository(repo)
    res = engine.retrieve("Crash in sessions.py:3 when dispatching unicode method", token_budget=2000)
    assert "app/sessions.py" in res.task_spec.file_candidates
    assert "app/sessions.py" in res.budget_result.selected_files


def test_diversity_pass_preserves_multi_file_coverage_and_budget(tmp_path: Path) -> None:
    repo = _build_cli_config_repo(tmp_path)
    engine = TaskAwareRetrievalEngine.from_repository(repo)
    res = engine.retrieve(
        "Fix helper_step_0 and --enable-cache and /api/v1/webhooks/refund",
        token_budget=1200,
        enable_diversity=True,
    )
    assert res.budget_result.tokens_used <= 1200
    assert len(res.budget_result.selected_files) >= 2
    assert "app/flags.py" in res.budget_result.selected_files
    assert "app/routes.py" in res.budget_result.selected_files
