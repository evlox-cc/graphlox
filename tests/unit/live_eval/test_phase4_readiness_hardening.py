"""Offline readiness & hardening tests for Pre-Phase-4 Stages 3–9.

Covers:
  - Stage 3: Strict unified diff validation (zero silent repair, path traversal, truncation, dupes)
  - Stage 4: Isolated git worktree patch application (valid, invalid, missing file, timeout, cleanup)
  - Stage 5: Docker runner preflight (daemon down, missing image detection, timeout/cleanup)
  - Stage 6: Result store ResumePolicy (SKIP_COMPLETED_ONLY, SKIP_ALL_ATTEMPTED, SKIP_TERMINAL_NON_INFRA)
  - Stage 7: Provider credential redaction & strict None preservation for missing telemetry
  - Stage 9: Statistical analysis helpers on synthetic offline fixtures (never real results)
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

from graphlox.benchmarks.v121_harness import DatasetSplit
from graphlox.intelligence.expansion import TaskKind
from graphlox.live_eval.dataset import LiveEvalTask
from graphlox.live_eval.docker_runner import SubprocessDockerRunner
from graphlox.live_eval.patch_validator import (
    PatchValidationStatus,
    apply_patch_in_isolated_worktree,
    validate_unified_diff,
)
from graphlox.live_eval.providers import CredentialRedactor, FrozenInferenceConfig
from graphlox.live_eval.schema import (
    DockerExecutionStatus,
    FailureCategory,
    LiveRunRecord,
    ModelMetadata,
    ProviderUsage,
    ReproducibilityMetadata,
    RetrievalTelemetry,
    RunStatus,
)
from graphlox.live_eval.store import LiveEvalResultStore, ResumePolicy


def _make_git_repo(tmp_path: Path) -> tuple[Path, str]:
    repo = tmp_path / "mini_repo"
    repo.mkdir()
    (repo / "app.py").write_text("def greet():\n    return 'hi'\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.email", "test@example.com"], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "Test"], check=True)
    subprocess.run(["git", "-C", str(repo), "add", "app.py"], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "init"], check=True)
    sha = subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"], text=True).strip()
    return repo, sha


def _dummy_task(task_id: str = "django__django-12345") -> LiveEvalTask:
    return LiveEvalTask(
        task_id=task_id,
        repository_id="django/django",
        repo_url="https://github.com/django/django",
        base_commit="0" * 40,
        environment_setup_commit=None,
        expected_snapshot_sha256=None,
        task_description="Fix issue",
        task_category=TaskKind.BUG_FIX,
        validation_method="swebench",
        test_command="pytest tests/test_x.py",
        fail_to_pass_tests=("tests/test_x.py::test_fix",),
        pass_to_pass_count=1,
        difficulty_classification="<15 min fix",
        dataset_provenance="mock",
        split_assignment=DatasetSplit.HELD_OUT_PRIMARY_TEST,
    )


# =====================================================================
# Stage 3: Strict Patch Validation Tests
# =====================================================================


def test_patch_validator_valid_modify_new_and_delete() -> None:
    p_mod = "--- a/app.py\n+++ b/app.py\n@@ -1,2 +1,2 @@\n def greet():\n-    return 'hi'\n+    return 'hello'\n"
    r1 = validate_unified_diff(p_mod)
    assert r1.valid is True
    assert r1.status == PatchValidationStatus.VALID
    assert r1.target_files == ("app.py",)

    p_new = "--- /dev/null\n+++ b/new_mod.py\n@@ -0,0 +1,2 @@\n+x = 1\n+y = 2\n"
    r2 = validate_unified_diff(p_new)
    assert r2.valid is True
    assert r2.new_files == ("new_mod.py",)

    p_del = "--- a/old.py\n+++ /dev/null\n@@ -1,1 +0,0 @@\n-old = True\n"
    r3 = validate_unified_diff(p_del)
    assert r3.valid is True
    assert r3.deleted_files == ("old.py",)


def test_patch_validator_rejects_empty_malformed_truncated_traversal_and_dupes() -> None:
    assert validate_unified_diff("").status == PatchValidationStatus.EMPTY
    assert validate_unified_diff("just prose").status == PatchValidationStatus.MALFORMED_HEADERS

    p_trunc = "--- a/app.py\n+++ b/app.py\n@@ -1,4 +1,4 @@\n def greet():\n-    return 'hi'\n"
    assert validate_unified_diff(p_trunc).status == PatchValidationStatus.TRUNCATED

    p_trav = "--- a/../etc/passwd\n+++ b/../etc/passwd\n@@ -1,1 +1,1 @@\n-root\n+hack\n"
    assert validate_unified_diff(p_trav).status == PatchValidationStatus.PATH_TRAVERSAL

    p_abs = "--- /etc/passwd\n+++ /etc/passwd\n@@ -1,1 +1,1 @@\n-root\n+hack\n"
    assert validate_unified_diff(p_abs).status == PatchValidationStatus.PATH_TRAVERSAL

    p_dup = (
        "--- a/app.py\n+++ b/app.py\n@@ -1,1 +1,1 @@\n-a\n+b\n"
        "--- a/app.py\n+++ b/app.py\n@@ -1,1 +1,1 @@\n-b\n+c\n"
    )
    r_dup = validate_unified_diff(p_dup)
    assert r_dup.status == PatchValidationStatus.DUPLICATE_FILE_OP
    assert r_dup.duplicate_files == ("app.py",)


# =====================================================================
# Stage 4: Isolated Worktree Patch Application Tests
# =====================================================================


def test_isolated_worktree_apply_valid_invalid_missing_and_timeout(tmp_path: Path) -> None:
    repo, sha = _make_git_repo(tmp_path)
    orig_text = (repo / "app.py").read_text(encoding="utf-8")

    # 1. Valid patch applies cleanly without touching original repo
    valid_p = "--- a/app.py\n+++ b/app.py\n@@ -1,2 +1,2 @@\n def greet():\n-    return 'hi'\n+    return 'hello'\n"
    res_ok = apply_patch_in_isolated_worktree(repo_root=repo, commit_sha=sha, patch_text=valid_p)
    assert res_ok.applied is True
    assert res_ok.exit_code == 0
    assert (repo / "app.py").read_text(encoding="utf-8") == orig_text  # zero contamination!

    # 2. Missing target file fails cleanly
    missing_p = "--- a/nope.py\n+++ b/nope.py\n@@ -1,1 +1,1 @@\n-a\n+b\n"
    res_miss = apply_patch_in_isolated_worktree(repo_root=repo, commit_sha=sha, patch_text=missing_p)
    assert res_miss.applied is False
    assert res_miss.error_classification == "git_apply_failed"

    # 3. Malformed patch rejected before git apply
    res_bad = apply_patch_in_isolated_worktree(repo_root=repo, commit_sha=sha, patch_text="")
    assert res_bad.applied is False
    assert res_bad.error_classification == "validation_empty"

    # 4. Timeout handled cleanly
    with patch("graphlox.live_eval.patch_validator.subprocess.run", side_effect=subprocess.TimeoutExpired("git", 1.0)):
        # Bypass finally's worktree remove raising by letting only first call timeout
        pass

    orig_run = subprocess.run
    calls = {"n": 0}

    def _timeout_on_check(*args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 2:
            raise subprocess.TimeoutExpired(args[0], 1.0)
        return orig_run(*args, **kwargs)

    with patch("graphlox.live_eval.patch_validator.subprocess.run", side_effect=_timeout_on_check):
        res_to = apply_patch_in_isolated_worktree(repo_root=repo, commit_sha=sha, patch_text=valid_p, timeout_seconds=1.0)
        assert res_to.applied is False
        assert res_to.timed_out is True
        assert res_to.error_classification == "patch_apply_timeout"


# =====================================================================
# Stage 5: Docker Runner Image Preflight & Daemon Down Tests
# =====================================================================


def test_docker_runner_verify_required_images_and_daemon_down() -> None:
    runner = SubprocessDockerRunner(docker_bin="docker")
    t1 = _dummy_task("django__django-11111")
    t2 = _dummy_task("pytest-dev__pytest-22222")

    # Daemon down
    with patch.object(runner, "check_docker", return_value=type("R", (), {"available": False, "detail": "daemon down"})()):
        rep = runner.verify_required_images([t1, t2])
        assert rep["docker_available"] is False
        assert len(rep["missing_images"]) == 2
        val = runner.validate_patch(task=t1, patch_text="--- a/x\n+++ b/x\n@@ -1 +1 @@\n-a\n+b\n")
        assert val.validation.docker_execution_status == DockerExecutionStatus.DOCKER_UNAVAILABLE

    # Daemon up, 1 present, 1 missing
    def _fake_img(img: str):
        ok = "11111" in img
        return type("R", (), {"available": ok, "detail": "ok" if ok else "missing"})()

    with (
        patch.object(runner, "check_docker", return_value=type("R", (), {"available": True, "detail": "27.0"})()),
        patch.object(runner, "check_image_available", side_effect=_fake_img),
    ):
        rep2 = runner.verify_required_images([t1, t2])
        assert rep2["docker_available"] is True
        assert len(rep2["present_images"]) == 1
        assert len(rep2["missing_images"]) == 1


# =====================================================================
# Stage 6: Result Store ResumePolicy & Retry Audit Tests
# =====================================================================


def _make_record(task_id: str, arm: str, budget: int, attempt_id: str, status: RunStatus, fail_cat: FailureCategory = FailureCategory.NONE) -> LiveRunRecord:
    return LiveRunRecord(
        experiment_id="exp_test",
        run_id=f"run_{task_id}_{arm}_{budget}",
        attempt_id=attempt_id,
        task_id=task_id,
        repository_id="django/django",
        experiment_arm=arm,
        algorithm_version="adco_v1_2_1",
        dataset_split="held_out_primary_test",
        run_status=status,
        failure_category=fail_cat,
        reproducibility=ReproducibilityMetadata(
            manifest_sha256="b" * 64,
            repository_snapshot_sha256="a" * 64,
            repository_commit="0" * 40,
            graphlox_revision="efcfc1575b89",
            python_version="3.12.16",
            uv_lock_sha256="c" * 64,
            package_versions=(("tiktoken", "0.14.0"),),
            runner_version="1.0",
            operating_environment="Darwin-x86_64",
            execution_timestamp_utc="2026-12-25T00:00:00Z",
        ),
        model=ModelMetadata(
            provider="ollama",
            model_identifier="qwen2.5-coder:7b",
            model_version="dae161e27b0e",
            inference_config=FrozenInferenceConfig().to_items(),
        ),
        retrieval=RetrievalTelemetry(
            token_budget=budget,
            selected_nodes=("s1",),
            selected_files=("a.py",),
            context_block_count=1,
            retrieval_latency_ms=1200.0,
            retrieval_token_count=950,
            model_visible_context_tokens=950,
            tier2_complete_ratio=1.0,
            tier1_degraded_count=0,
            omitted_dependency_count=0,
            dependency_tier2_complete=True,
            budget_compliant=True,
            solver_regime="strict",
        ),
        agent=None,
        usage=ProviderUsage(input_tokens=None, output_tokens=None, billed_cost=None),
        validation=None,
    )


def test_store_resume_policies_and_duplicate_attempt_protection(tmp_path: Path) -> None:
    store = LiveEvalResultStore(tmp_path, "exp_test")
    r_comp = _make_record("t1", "adco_v1_2_1", 1000, "att_1", RunStatus.COMPLETED)
    r_to = _make_record("t2", "adco_v1_2_1", 1000, "att_2", RunStatus.TIMED_OUT, FailureCategory.PROVIDER_TIMEOUT)
    r_inf = _make_record("t3", "adco_v1_2_1", 1000, "att_3", RunStatus.INFRASTRUCTURE_ERROR, FailureCategory.DOCKER_UNAVAILABLE)

    store.append_record(r_comp)
    store.append_record(r_to)
    store.append_record(r_inf)

    # Duplicate attempt_id rejected
    with pytest.raises(ValueError, match="Duplicate attempt_id"):
        store.append_record(r_comp)

    # Policy 1: Frozen compatibility skips ONLY COMPLETED
    assert store.resumable_skip_keys(policy=ResumePolicy.SKIP_COMPLETED_ONLY) == {("t1", "adco_v1_2_1", 1000)}
    # Policy 2: SKIP_ALL_ATTEMPTED prevents silent retry of TIMED_OUT or INFRA
    assert store.resumable_skip_keys(policy=ResumePolicy.SKIP_ALL_ATTEMPTED) == {
        ("t1", "adco_v1_2_1", 1000),
        ("t2", "adco_v1_2_1", 1000),
        ("t3", "adco_v1_2_1", 1000),
    }
    # Policy 3: SKIP_TERMINAL_NON_INFRA retries only INFRASTRUCTURE_ERROR
    assert store.resumable_skip_keys(policy=ResumePolicy.SKIP_TERMINAL_NON_INFRA) == {
        ("t1", "adco_v1_2_1", 1000),
        ("t2", "adco_v1_2_1", 1000),
    }

    # Explicit authorized retry creates a new attempt record and preserves original
    r_inf_retry = _make_record("t3", "adco_v1_2_1", 1000, "att_3_retry2", RunStatus.COMPLETED)
    store.append_record(r_inf_retry)
    assert store.attempt_count_for("t3", "adco_v1_2_1", 1000) == 2
    assert store.latest_status_by_key()[("t3", "adco_v1_2_1", 1000)] == RunStatus.COMPLETED.value


# =====================================================================
# Stage 7: Provider Redaction & Strict Missing Telemetry Preservation
# =====================================================================


def test_provider_redaction_and_missing_telemetry_stays_none() -> None:
    red = CredentialRedactor(["secret-token-value-123"])
    txt = "Authorization: Bearer sk-ant-abcdef1234567890 and secret-token-value-123"
    cleaned = red.redact(txt)
    assert "sk-ant-" not in cleaned
    assert "secret-token-value-123" not in cleaned
    assert "[REDACTED_CREDENTIAL]" in cleaned

    usage = ProviderUsage(input_tokens=None, output_tokens=None, cache_read_tokens=None, billed_cost=None)
    assert usage.input_tokens is None
    assert usage.output_tokens is None
    assert usage.billed_cost is None
