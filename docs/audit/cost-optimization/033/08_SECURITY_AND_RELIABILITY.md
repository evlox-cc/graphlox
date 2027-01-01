# 08 — Security & Reliability Audit (0.3.3)

**Date:** 2026-12-31  
**Modified Files:** [security_util.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/security_util.py), [mcp_server.py](file:///Users/asifrec/Desktop/graphlox/src/graphlox/studio_product/mcp_server.py)  
**Regression Tests:** [test_v033_security_and_performance.py](file:///Users/asifrec/Desktop/graphlox/tests/unit/product/test_v033_security_and_performance.py)

---

## 1. High-Severity Security Vulnerabilities Fixed in 0.3.3

1. **Relative Symlink Escape (`ISS-01` — HIGH → FIXED):** Previously `validate_repo_relative_path()` and `mcp_server._validate_rel_path()` only called `.resolve()` on absolute paths, letting a relative symlink inside `repo_root` pointing outside (e.g., `repo/evil_link.py -> /etc/hosts`) bypass confinement. Now BOTH relative and absolute paths are resolved via `(repo_root / norm).resolve().relative_to(repo_root.resolve())`. Verified by `test_v033_symlink_escape_rejected_in_security_util_and_mcp` (**PASS**).
2. **LLM API Key & Bearer Token Leakage (`ISS-02` — HIGH → FIXED):** Added explicit redaction patterns for Anthropic (`sk-ant-...`), OpenRouter (`sk-or-v1-...`), and `Bearer <token>` headers alongside GitHub PATs, Slack tokens, HuggingFace tokens, URL credentials, and secret assignments. Verified by `test_v033_llm_api_keys_and_bearer_tokens_redacted` (**PASS**).

## 2. Concurrency & Reliability Verification

- **SQLite WAL + RLock safety:** `TelemetryStore` runs with `PRAGMA journal_mode=WAL`, `PRAGMA foreign_keys=ON`, `timeout=15.0`, and `threading.RLock`.
- **6-thread concurrent stress test (`test_v033_concurrent_retrieval_and_telemetry_sqlite_safety`):** 6 concurrent threads ran `get_adaptive_task_context()` + `record_provider_usage()` simultaneously with **`0` errors**, **`0` SQLite lock failures**, and exact `6,000` recorded input tokens (**PASS**).
- *Honest security caveat:* Passing unit/security regression tests does not guarantee absence of undiscovered vulnerabilities in untrusted repositories; external security review before public internet exposure remains recommended (GraphLox Studio binds strictly to `127.0.0.1`).
