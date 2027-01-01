"""Separate local-first SQLite task telemetry store for GraphLox Product Layer.

Strictly separated from frozen research benchmark records (`experiments/` and `research/`).
Persists:
  - `repositories`
  - `index_runs`
  - `tasks`
  - `retrieval_events`
  - `retrieved_entities`
  - `context_snapshots`
  - `verification_runs`
  - `metric_snapshots`

Includes schema migrations, privacy modes (`redacted`, `summary_only`, `full`),
retention pruning, and thread-safe SQLite WAL connections.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from graphlox.studio_product.security_util import redact_secrets

TELEMETRY_SCHEMA_VERSION = 2

_MIGRATIONS: tuple[tuple[int, str], ...] = (
    (
        1,
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            applied_at_utc TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS repositories (
            repo_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            root_path TEXT NOT NULL,
            default_engine TEXT NOT NULL,
            created_at_utc TEXT NOT NULL,
            last_indexed_at_utc TEXT
        );

        CREATE TABLE IF NOT EXISTS index_runs (
            index_run_id TEXT PRIMARY KEY,
            repo_id TEXT NOT NULL,
            started_at_utc TEXT NOT NULL,
            finished_at_utc TEXT NOT NULL,
            mode TEXT NOT NULL,
            status TEXT NOT NULL,
            files_scanned INTEGER NOT NULL DEFAULT 0,
            files_indexed INTEGER NOT NULL DEFAULT 0,
            files_reused INTEGER NOT NULL DEFAULT 0,
            symbols_count INTEGER NOT NULL DEFAULT 0,
            relationships_count INTEGER NOT NULL DEFAULT 0,
            errors_count INTEGER NOT NULL DEFAULT 0,
            duration_ms REAL NOT NULL DEFAULT 0.0,
            errors_json TEXT NOT NULL DEFAULT '[]',
            FOREIGN KEY (repo_id) REFERENCES repositories(repo_id)
        );

        CREATE TABLE IF NOT EXISTS tasks (
            task_id TEXT PRIMARY KEY,
            repo_id TEXT NOT NULL,
            title TEXT NOT NULL,
            description_safe TEXT NOT NULL,
            description_sha256 TEXT NOT NULL,
            source TEXT NOT NULL,
            created_at_utc TEXT NOT NULL,
            FOREIGN KEY (repo_id) REFERENCES repositories(repo_id)
        );

        CREATE TABLE IF NOT EXISTS retrieval_events (
            event_id TEXT PRIMARY KEY,
            task_id TEXT NOT NULL,
            repo_id TEXT NOT NULL,
            created_at_utc TEXT NOT NULL,
            source TEXT NOT NULL,
            engine TEXT NOT NULL,
            status TEXT NOT NULL,
            token_budget INTEGER NOT NULL,
            tokens_used INTEGER NOT NULL,
            selected_files_count INTEGER NOT NULL DEFAULT 0,
            selected_symbols_count INTEGER NOT NULL DEFAULT 0,
            relationships_count INTEGER NOT NULL DEFAULT 0,
            duration_ms REAL NOT NULL DEFAULT 0.0,
            warnings_json TEXT NOT NULL DEFAULT '[]',
            config_json TEXT NOT NULL DEFAULT '{}',
            selected_files_json TEXT NOT NULL DEFAULT '[]',
            relationships_json TEXT NOT NULL DEFAULT '[]',
            error_message TEXT,
            FOREIGN KEY (task_id) REFERENCES tasks(task_id),
            FOREIGN KEY (repo_id) REFERENCES repositories(repo_id)
        );

        CREATE TABLE IF NOT EXISTS retrieved_entities (
            entity_id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_id TEXT NOT NULL,
            node_id TEXT NOT NULL,
            qualified_name TEXT NOT NULL,
            kind TEXT NOT NULL,
            file_path TEXT NOT NULL,
            start_line INTEGER,
            end_line INTEGER,
            score REAL,
            selected_in_context INTEGER NOT NULL DEFAULT 1,
            reason TEXT NOT NULL DEFAULT '',
            FOREIGN KEY (event_id) REFERENCES retrieval_events(event_id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS context_snapshots (
            snapshot_id TEXT PRIMARY KEY,
            event_id TEXT NOT NULL UNIQUE,
            context_sha256 TEXT NOT NULL,
            rendered_context TEXT NOT NULL,
            truncated INTEGER NOT NULL DEFAULT 0,
            original_chars INTEGER NOT NULL DEFAULT 0,
            stored_chars INTEGER NOT NULL DEFAULT 0,
            created_at_utc TEXT NOT NULL,
            FOREIGN KEY (event_id) REFERENCES retrieval_events(event_id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS verification_runs (
            verification_id TEXT PRIMARY KEY,
            task_id TEXT NOT NULL,
            event_id TEXT,
            source TEXT NOT NULL,
            patch_generated INTEGER,
            patch_applied INTEGER,
            tests_executed INTEGER,
            tests_passed INTEGER,
            official_resolved INTEGER,
            summary TEXT NOT NULL DEFAULT '',
            created_at_utc TEXT NOT NULL,
            FOREIGN KEY (task_id) REFERENCES tasks(task_id)
        );

        CREATE TABLE IF NOT EXISTS metric_snapshots (
            snapshot_id TEXT PRIMARY KEY,
            repo_id TEXT NOT NULL,
            event_id TEXT,
            metric_scope TEXT NOT NULL,
            metrics_json TEXT NOT NULL,
            created_at_utc TEXT NOT NULL,
            FOREIGN KEY (repo_id) REFERENCES repositories(repo_id)
        );

        CREATE INDEX IF NOT EXISTS idx_index_runs_repo ON index_runs(repo_id, finished_at_utc DESC);
        CREATE INDEX IF NOT EXISTS idx_tasks_repo ON tasks(repo_id, created_at_utc DESC);
        CREATE INDEX IF NOT EXISTS idx_events_task ON retrieval_events(task_id, created_at_utc DESC);
        CREATE INDEX IF NOT EXISTS idx_events_repo ON retrieval_events(repo_id, created_at_utc DESC);
        CREATE INDEX IF NOT EXISTS idx_entities_event ON retrieved_entities(event_id);
        """,
    ),
    (
        2,
        """
        CREATE TABLE IF NOT EXISTS optimization_metrics (
            opt_id TEXT PRIMARY KEY,
            event_id TEXT NOT NULL,
            repo_id TEXT NOT NULL,
            mode TEXT NOT NULL,
            baseline_tokens INTEGER NOT NULL DEFAULT 0,
            optimized_tokens INTEGER NOT NULL DEFAULT 0,
            duplicate_symbols_removed INTEGER NOT NULL DEFAULT 0,
            duplicate_relationships_removed INTEGER NOT NULL DEFAULT 0,
            symbols_retrieved INTEGER NOT NULL DEFAULT 0,
            dependencies_retrieved INTEGER NOT NULL DEFAULT 0,
            cache_reused INTEGER NOT NULL DEFAULT 0,
            stable_prefix_tokens INTEGER NOT NULL DEFAULT 0,
            stable_prefix_sha256 TEXT NOT NULL DEFAULT '',
            measurement_source TEXT NOT NULL DEFAULT 'graphlox_telemetry',
            created_at_utc TEXT NOT NULL,
            FOREIGN KEY (event_id) REFERENCES retrieval_events(event_id) ON DELETE CASCADE,
            FOREIGN KEY (repo_id) REFERENCES repositories(repo_id)
        );

        CREATE TABLE IF NOT EXISTS provider_usage_records (
            usage_id TEXT PRIMARY KEY,
            repo_id TEXT NOT NULL,
            experiment_id TEXT,
            task_id TEXT,
            condition TEXT NOT NULL DEFAULT 'graphlox',
            provider TEXT NOT NULL,
            model TEXT NOT NULL,
            input_tokens INTEGER NOT NULL DEFAULT 0,
            output_tokens INTEGER NOT NULL DEFAULT 0,
            cache_creation_tokens INTEGER NOT NULL DEFAULT 0,
            cache_read_tokens INTEGER NOT NULL DEFAULT 0,
            request_count INTEGER NOT NULL DEFAULT 1,
            billed_cost_usd REAL,
            currency TEXT NOT NULL DEFAULT 'USD',
            pricing_snapshot_json TEXT NOT NULL DEFAULT '{}',
            task_outcome TEXT,
            quality_score REAL,
            measurement_source TEXT NOT NULL DEFAULT 'actual_provider_usage',
            created_at_utc TEXT NOT NULL,
            FOREIGN KEY (repo_id) REFERENCES repositories(repo_id)
        );

        CREATE INDEX IF NOT EXISTS idx_opt_repo ON optimization_metrics(repo_id, created_at_utc DESC);
        CREATE INDEX IF NOT EXISTS idx_usage_repo ON provider_usage_records(repo_id, created_at_utc DESC);
        """,
    ),
)


def _utc_now() -> str:
    return datetime.now(UTC).isoformat()


def make_repo_id(repo_root: Path) -> str:
    digest = hashlib.sha256(str(repo_root.resolve()).encode("utf-8")).hexdigest()[:12]
    return f"{repo_root.name}-{digest}"


def _sanitize_text(text: str, privacy_mode: str, *, max_summary_chars: int = 140) -> str:
    scrubbed = redact_secrets(text or "")
    if privacy_mode == "summary_only":
        first = scrubbed.strip().splitlines()[0] if scrubbed.strip() else ""
        if len(first) > max_summary_chars:
            return first[:max_summary_chars] + "..."
        return first
    if privacy_mode == "redacted":
        return scrubbed[:4000]
    return scrubbed[:16_000]


class TelemetryStore:
    """Thread-safe local SQLite store for GraphLox product indexing & retrieval telemetry."""

    def __init__(self, db_path: Path | str) -> None:
        self._db_path = Path(db_path).resolve()
        self._lock = threading.RLock()
        self._ensure_schema()

    @property
    def db_path(self) -> Path:
        return self._db_path

    def _connect(self) -> sqlite3.Connection:
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self._db_path), timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    def _ensure_schema(self) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY, applied_at_utc TEXT NOT NULL)"
                )
                applied = {
                    int(r[0]) for r in conn.execute("SELECT version FROM schema_migrations").fetchall()
                }
                for ver, sql in _MIGRATIONS:
                    if ver not in applied:
                        conn.executescript(sql)
                        conn.execute(
                            "INSERT OR IGNORE INTO schema_migrations(version, applied_at_utc) VALUES (?, ?)",
                            (ver, _utc_now()),
                        )
                conn.commit()
            finally:
                conn.close()

    def schema_version(self) -> int:
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute("SELECT MAX(version) FROM schema_migrations").fetchone()
                return int(row[0] or 0) if row else 0
            finally:
                conn.close()

    def upsert_repository(
        self,
        *,
        repo_id: str,
        name: str,
        root_path: str,
        default_engine: str,
        last_indexed_at_utc: str | None = None,
    ) -> None:
        now = _utc_now()
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    """
                    INSERT INTO repositories(repo_id, name, root_path, default_engine, created_at_utc, last_indexed_at_utc)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(repo_id) DO UPDATE SET
                        name = excluded.name,
                        root_path = excluded.root_path,
                        default_engine = excluded.default_engine,
                        last_indexed_at_utc = COALESCE(excluded.last_indexed_at_utc, repositories.last_indexed_at_utc)
                    """,
                    (repo_id, name, root_path, default_engine, now, last_indexed_at_utc),
                )
                conn.commit()
            finally:
                conn.close()

    def record_index_run(
        self,
        *,
        repo_id: str,
        mode: str,
        status: str,
        files_scanned: int,
        files_indexed: int,
        files_reused: int,
        symbols_count: int,
        relationships_count: int,
        duration_ms: float,
        errors: list[str] | None = None,
        started_at_utc: str | None = None,
    ) -> str:
        run_id = f"idx_{uuid.uuid4().hex[:12]}"
        finished = _utc_now()
        started = started_at_utc or finished
        errs = list(errors or [])
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    """
                    INSERT INTO index_runs(
                        index_run_id, repo_id, started_at_utc, finished_at_utc, mode, status,
                        files_scanned, files_indexed, files_reused, symbols_count, relationships_count,
                        errors_count, duration_ms, errors_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        run_id, repo_id, started, finished, mode, status,
                        int(files_scanned), int(files_indexed), int(files_reused),
                        int(symbols_count), int(relationships_count), len(errs),
                        round(float(duration_ms), 2), json.dumps(errs[:50]),
                    ),
                )
                if status == "success":
                    conn.execute(
                        "UPDATE repositories SET last_indexed_at_utc = ? WHERE repo_id = ?",
                        (finished, repo_id),
                    )
                conn.commit()
            finally:
                conn.close()
        return run_id

    def record_retrieval_event(
        self,
        *,
        repo_id: str,
        task_description: str,
        source: str,
        engine: str,
        status: str,
        token_budget: int,
        tokens_used: int,
        selected_files: list[str],
        selected_entities: list[dict[str, Any]],
        relationships: list[dict[str, Any]],
        duration_ms: float,
        warnings: list[str] | None = None,
        config: dict[str, Any] | None = None,
        rendered_context: str = "",
        error_message: str | None = None,
        privacy_mode: str = "redacted",
        store_snapshot: bool = True,
        max_context_chars: int = 24_000,
        task_id: str | None = None,
    ) -> tuple[str, str]:
        """Persist a traceable Task + RetrievalEvent + RetrievedEntities + optional ContextSnapshot."""
        now = _utc_now()
        tid = task_id or f"task_{uuid.uuid4().hex[:12]}"
        eid = f"evt_{uuid.uuid4().hex[:12]}"
        desc_safe = _sanitize_text(task_description, privacy_mode)
        desc_sha = hashlib.sha256((task_description or "").encode("utf-8")).hexdigest()
        title = (desc_safe.strip().splitlines()[0] if desc_safe.strip() else "Untitled task")[:100]
        warn_list = [redact_secrets(str(w)) for w in (warnings or [])]
        safe_err = redact_secrets(error_message) if error_message else None

        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO tasks(
                        task_id, repo_id, title, description_safe, description_sha256, source, created_at_utc
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (tid, repo_id, title, desc_safe, desc_sha, source, now),
                )
                conn.execute(
                    """
                    INSERT INTO retrieval_events(
                        event_id, task_id, repo_id, created_at_utc, source, engine, status,
                        token_budget, tokens_used, selected_files_count, selected_symbols_count,
                        relationships_count, duration_ms, warnings_json, config_json,
                        selected_files_json, relationships_json, error_message
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        eid, tid, repo_id, now, source, engine, status,
                        int(token_budget), int(tokens_used), len(selected_files),
                        len(selected_entities), len(relationships), round(float(duration_ms), 2),
                        json.dumps(warn_list[:50]), json.dumps(config or {}, sort_keys=True),
                        json.dumps(selected_files), json.dumps(relationships[:100]), safe_err,
                    ),
                )
                for ent in selected_entities[:250]:
                    conn.execute(
                        """
                        INSERT INTO retrieved_entities(
                            event_id, node_id, qualified_name, kind, file_path,
                            start_line, end_line, score, selected_in_context, reason
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            eid,
                            str(ent.get("node_id", "")),
                            str(ent.get("qualified_name", "")),
                            str(ent.get("kind", "symbol")),
                            str(ent.get("file_path", "")),
                            ent.get("start_line"),
                            ent.get("end_line"),
                            ent.get("score"),
                            1 if ent.get("selected_in_context", True) else 0,
                            redact_secrets(str(ent.get("reason", "")))[:400],
                        ),
                    )
                if store_snapshot and privacy_mode != "summary_only" and rendered_context:
                    scrubbed_ctx = redact_secrets(rendered_context)
                    orig_chars = len(scrubbed_ctx)
                    truncated = orig_chars > max_context_chars
                    stored_ctx = scrubbed_ctx[:max_context_chars]
                    ctx_sha = hashlib.sha256(scrubbed_ctx.encode("utf-8")).hexdigest()
                    conn.execute(
                        """
                        INSERT INTO context_snapshots(
                            snapshot_id, event_id, context_sha256, rendered_context,
                            truncated, original_chars, stored_chars, created_at_utc
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            f"snap_{uuid.uuid4().hex[:12]}", eid, ctx_sha, stored_ctx,
                            1 if truncated else 0, orig_chars, len(stored_ctx), now,
                        ),
                    )
                conn.commit()
            finally:
                conn.close()
        return tid, eid

    def record_verification_run(
        self,
        *,
        task_id: str,
        source: str,
        event_id: str | None = None,
        patch_generated: bool | None = None,
        patch_applied: bool | None = None,
        tests_executed: bool | None = None,
        tests_passed: bool | None = None,
        official_resolved: bool | None = None,
        summary: str = "",
    ) -> str:
        vid = f"ver_{uuid.uuid4().hex[:12]}"
        def _b(v: bool | None) -> int | None:
            return None if v is None else (1 if v else 0)
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    """
                    INSERT INTO verification_runs(
                        verification_id, task_id, event_id, source,
                        patch_generated, patch_applied, tests_executed, tests_passed,
                        official_resolved, summary, created_at_utc
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        vid, task_id, event_id, source,
                        _b(patch_generated), _b(patch_applied), _b(tests_executed),
                        _b(tests_passed), _b(official_resolved), redact_secrets(summary)[:1000],
                        _utc_now(),
                    ),
                )
                conn.commit()
            finally:
                conn.close()
        return vid

    def list_index_runs(self, repo_id: str, *, limit: int = 20) -> list[dict[str, Any]]:
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(
                    "SELECT * FROM index_runs WHERE repo_id = ? ORDER BY finished_at_utc DESC LIMIT ?",
                    (repo_id, int(limit)),
                ).fetchall()
                out = []
                for r in rows:
                    d = dict(r)
                    d["errors"] = json.loads(d.pop("errors_json") or "[]")
                    out.append(d)
                return out
            finally:
                conn.close()

    def list_tasks(
        self,
        repo_id: str,
        *,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[dict[str, Any]], int]:
        with self._lock:
            conn = self._connect()
            try:
                total = int(
                    conn.execute("SELECT COUNT(*) FROM tasks WHERE repo_id = ?", (repo_id,)).fetchone()[0]
                )
                rows = conn.execute(
                    """
                    SELECT t.task_id, t.repo_id, t.title, t.description_safe, t.source, t.created_at_utc,
                           e.event_id, e.engine, e.status, e.token_budget, e.tokens_used,
                           e.selected_files_count, e.selected_symbols_count, e.relationships_count,
                           e.duration_ms, e.warnings_json, e.error_message
                    FROM tasks t
                    LEFT JOIN retrieval_events e ON e.event_id = (
                        SELECT e2.event_id FROM retrieval_events e2
                        WHERE e2.task_id = t.task_id ORDER BY e2.created_at_utc DESC LIMIT 1
                    )
                    WHERE t.repo_id = ?
                    ORDER BY t.created_at_utc DESC
                    LIMIT ? OFFSET ?
                    """,
                    (repo_id, int(limit), int(offset)),
                ).fetchall()
                items: list[dict[str, Any]] = []
                for r in rows:
                    d = dict(r)
                    d["warnings"] = json.loads(d.pop("warnings_json") or "[]")
                    items.append(d)
                return items, total
            finally:
                conn.close()

    def get_task_detail(self, task_id: str) -> dict[str, Any] | None:
        with self._lock:
            conn = self._connect()
            try:
                t_row = conn.execute("SELECT * FROM tasks WHERE task_id = ?", (task_id,)).fetchone()
                if t_row is None:
                    return None
                events = conn.execute(
                    "SELECT * FROM retrieval_events WHERE task_id = ? ORDER BY created_at_utc DESC",
                    (task_id,),
                ).fetchall()
                ev_list: list[dict[str, Any]] = []
                for er in events:
                    ed = dict(er)
                    ed["warnings"] = json.loads(ed.pop("warnings_json") or "[]")
                    ed["config"] = json.loads(ed.pop("config_json") or "{}")
                    ed["selected_files"] = json.loads(ed.pop("selected_files_json") or "[]")
                    ed["relationships"] = json.loads(ed.pop("relationships_json") or "[]")
                    ents = conn.execute(
                        "SELECT * FROM retrieved_entities WHERE event_id = ? ORDER BY entity_id ASC",
                        (ed["event_id"],),
                    ).fetchall()
                    ed["entities"] = [dict(x) for x in ents]
                    ev_list.append(ed)
                vers = conn.execute(
                    "SELECT * FROM verification_runs WHERE task_id = ? ORDER BY created_at_utc DESC",
                    (task_id,),
                ).fetchall()
                return {
                    **dict(t_row),
                    "events": ev_list,
                    "verifications": [dict(v) for v in vers],
                }
            finally:
                conn.close()

    def get_task_context(self, task_id: str) -> dict[str, Any] | None:
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute(
                    """
                    SELECT cs.snapshot_id, cs.event_id, cs.context_sha256, cs.rendered_context,
                           cs.truncated, cs.original_chars, cs.stored_chars, cs.created_at_utc,
                           e.token_budget, e.tokens_used, e.selected_files_json, e.warnings_json,
                           e.duration_ms, e.engine, e.status, e.config_json
                    FROM retrieval_events e
                    LEFT JOIN context_snapshots cs ON cs.event_id = e.event_id
                    WHERE e.task_id = ?
                    ORDER BY e.created_at_utc DESC
                    LIMIT 1
                    """,
                    (task_id,),
                ).fetchone()
                if row is None:
                    return None
                d = dict(row)
                d["selected_files"] = json.loads(d.pop("selected_files_json") or "[]")
                d["warnings"] = json.loads(d.pop("warnings_json") or "[]")
                d["config"] = json.loads(d.pop("config_json") or "{}")
                d["truncated"] = bool(d.get("truncated"))
                return d
            finally:
                conn.close()

    def compute_metrics(self, repo_id: str) -> dict[str, Any]:
        """Compute strictly real, evidence-backed metrics (never fabricated!)."""
        with self._lock:
            conn = self._connect()
            try:
                idx_row = conn.execute(
                    """
                    SELECT COUNT(*) AS runs,
                           AVG(duration_ms) AS avg_dur,
                           MAX(finished_at_utc) AS last_at
                    FROM index_runs WHERE repo_id = ?
                    """,
                    (repo_id,),
                ).fetchone()
                last_idx = conn.execute(
                    "SELECT status, mode, files_scanned, files_indexed, symbols_count, relationships_count, duration_ms, finished_at_utc "
                    "FROM index_runs WHERE repo_id = ? ORDER BY finished_at_utc DESC LIMIT 1",
                    (repo_id,),
                ).fetchone()
                ev_row = conn.execute(
                    """
                    SELECT COUNT(*) AS total,
                           SUM(CASE WHEN status = 'success' THEN 1 ELSE 0 END) AS ok_cnt,
                           SUM(CASE WHEN status = 'empty' THEN 1 ELSE 0 END) AS empty_cnt,
                           SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) AS fail_cnt,
                           AVG(duration_ms) AS avg_ms,
                           AVG(tokens_used) AS avg_tok,
                           SUM(tokens_used) AS sum_tok,
                           AVG(CASE WHEN token_budget > 0 THEN CAST(tokens_used AS REAL) / token_budget ELSE NULL END) AS avg_util,
                           AVG(selected_files_count) AS avg_files,
                           AVG(selected_symbols_count) AS avg_syms
                    FROM retrieval_events WHERE repo_id = ?
                    """,
                    (repo_id,),
                ).fetchone()
                series_rows = conn.execute(
                    """
                    SELECT event_id, created_at_utc, tokens_used, token_budget, duration_ms,
                           selected_files_count, selected_symbols_count, status
                    FROM retrieval_events WHERE repo_id = ?
                    ORDER BY created_at_utc DESC LIMIT 30
                    """,
                    (repo_id,),
                ).fetchall()
                ver_row = conn.execute(
                    """
                    SELECT COUNT(*) AS total,
                           SUM(CASE WHEN patch_generated = 1 THEN 1 ELSE 0 END) AS pg,
                           SUM(CASE WHEN patch_applied = 1 THEN 1 ELSE 0 END) AS pa,
                           SUM(CASE WHEN tests_executed = 1 THEN 1 ELSE 0 END) AS te,
                           SUM(CASE WHEN tests_passed = 1 THEN 1 ELSE 0 END) AS tp,
                           SUM(CASE WHEN official_resolved = 1 THEN 1 ELSE 0 END) AS res
                    FROM verification_runs v
                    JOIN tasks t ON t.task_id = v.task_id
                    WHERE t.repo_id = ?
                    """,
                    (repo_id,),
                ).fetchone()

                ver_total = int(ver_row["total"] or 0) if ver_row else 0
                ev_total = int(ev_row["total"] or 0) if ev_row else 0

                return {
                    "indexing": {
                        "total_runs": int(idx_row["runs"] or 0),
                        "avg_duration_ms": round(float(idx_row["avg_dur"]), 2) if idx_row["avg_dur"] is not None else None,
                        "last_run": dict(last_idx) if last_idx else None,
                    },
                    "retrieval": {
                        "retrieval_count": ev_total,
                        "successful_count": int(ev_row["ok_cnt"] or 0),
                        "empty_count": int(ev_row["empty_cnt"] or 0),
                        "error_count": int(ev_row["fail_cnt"] or 0),
                        "avg_latency_ms": round(float(ev_row["avg_ms"]), 2) if ev_row["avg_ms"] is not None else None,
                        "avg_tokens_used": round(float(ev_row["avg_tok"]), 1) if ev_row["avg_tok"] is not None else None,
                        "total_tokens_used": int(ev_row["sum_tok"] or 0),
                        "avg_budget_utilization": round(float(ev_row["avg_util"]), 4) if ev_row["avg_util"] is not None else None,
                        "avg_files_selected": round(float(ev_row["avg_files"]), 2) if ev_row["avg_files"] is not None else None,
                        "avg_symbols_selected": round(float(ev_row["avg_syms"]), 2) if ev_row["avg_syms"] is not None else None,
                        "recent_series": [dict(r) for r in reversed(series_rows)],
                    },
                    "ground_truth_quality": {
                        "measured": False,
                        "file_recall": None,
                        "symbol_recall": None,
                        "precision": None,
                        "f1": None,
                        "dependency_coverage": None,
                        "note": "Not measured — no ground-truth labels are attached to live repository retrievals.",
                    },
                    "task_outcomes": {
                        "measured": ver_total > 0,
                        "verification_count": ver_total,
                        "patch_generated": int(ver_row["pg"] or 0) if ver_total else None,
                        "patch_applied": int(ver_row["pa"] or 0) if ver_total else None,
                        "tests_executed": int(ver_row["te"] or 0) if ver_total else None,
                        "tests_passed": int(ver_row["tp"] or 0) if ver_total else None,
                        "official_resolved": int(ver_row["res"] or 0) if ver_total else None,
                        "note": (
                            None if ver_total > 0
                            else "Not measured — GraphLox records retrieval events only unless external verification results are attached."
                        ),
                    },
                }
            finally:
                conn.close()

    def prune_old_events(self, *, retention_days: int = 30, max_events: int = 500) -> int:
        """Delete expired or excess retrieval events according to retention policy."""
        cutoff = (datetime.now(UTC) - timedelta(days=max(1, retention_days))).isoformat()
        with self._lock:
            conn = self._connect()
            try:
                cur1 = conn.execute("DELETE FROM retrieval_events WHERE created_at_utc < ?", (cutoff,))
                removed = int(cur1.rowcount or 0)
                excess_ids = [
                    r[0]
                    for r in conn.execute(
                        "SELECT event_id FROM retrieval_events ORDER BY created_at_utc DESC LIMIT -1 OFFSET ?",
                        (max(1, max_events),),
                    ).fetchall()
                ]
                for eid in excess_ids:
                    conn.execute("DELETE FROM retrieval_events WHERE event_id = ?", (eid,))
                    removed += 1
                conn.execute(
                    "DELETE FROM tasks WHERE task_id NOT IN (SELECT DISTINCT task_id FROM retrieval_events)"
                )
                conn.commit()
                return removed
            finally:
                conn.close()

    def record_optimization_metric(
        self,
        *,
        event_id: str,
        repo_id: str,
        mode: str,
        baseline_tokens: int,
        optimized_tokens: int,
        duplicate_symbols_removed: int = 0,
        duplicate_relationships_removed: int = 0,
        symbols_retrieved: int = 0,
        dependencies_retrieved: int = 0,
        cache_reused: bool = False,
        stable_prefix_tokens: int = 0,
        stable_prefix_sha256: str = "",
        measurement_source: str = "graphlox_telemetry",
    ) -> str:
        opt_id = f"opt_{uuid.uuid4().hex[:12]}"
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    """
                    INSERT INTO optimization_metrics(
                        opt_id, event_id, repo_id, mode, baseline_tokens, optimized_tokens,
                        duplicate_symbols_removed, duplicate_relationships_removed,
                        symbols_retrieved, dependencies_retrieved, cache_reused,
                        stable_prefix_tokens, stable_prefix_sha256, measurement_source, created_at_utc
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        opt_id, event_id, repo_id, mode, int(baseline_tokens), int(optimized_tokens),
                        int(duplicate_symbols_removed), int(duplicate_relationships_removed),
                        int(symbols_retrieved), int(dependencies_retrieved), 1 if cache_reused else 0,
                        int(stable_prefix_tokens), str(stable_prefix_sha256), measurement_source, _utc_now(),
                    ),
                )
                conn.commit()
            finally:
                conn.close()
        return opt_id

    def record_provider_usage(
        self,
        *,
        repo_id: str,
        provider: str,
        model: str,
        input_tokens: int,
        output_tokens: int,
        cache_creation_tokens: int = 0,
        cache_read_tokens: int = 0,
        request_count: int = 1,
        billed_cost_usd: float | None = None,
        currency: str = "USD",
        pricing_snapshot: dict[str, Any] | None = None,
        experiment_id: str | None = None,
        task_id: str | None = None,
        condition: str = "graphlox",
        task_outcome: str | None = None,
        quality_score: float | None = None,
        measurement_source: str = "actual_provider_usage",
        request_id: str | None = None,
    ) -> str:
        # Idempotent deduplication by provider request_id prevents double-counting API spend!
        uid = f"req_{hashlib.sha256(request_id.encode('utf-8')).hexdigest()[:16]}" if request_id else f"usg_{uuid.uuid4().hex[:12]}"
        with self._lock:
            conn = self._connect()
            try:
                if request_id:
                    existing = conn.execute(
                        "SELECT usage_id FROM provider_usage_records WHERE usage_id = ?",
                        (uid,),
                    ).fetchone()
                    if existing is not None:
                        return str(existing["usage_id"])
                conn.execute(
                    """
                    INSERT INTO provider_usage_records(
                        usage_id, repo_id, experiment_id, task_id, condition, provider, model,
                        input_tokens, output_tokens, cache_creation_tokens, cache_read_tokens,
                        request_count, billed_cost_usd, currency, pricing_snapshot_json,
                        task_outcome, quality_score, measurement_source, created_at_utc
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        uid, repo_id, experiment_id, task_id, condition, provider, model,
                        max(0, int(input_tokens)), max(0, int(output_tokens)),
                        max(0, int(cache_creation_tokens)), max(0, int(cache_read_tokens)),
                        max(1, int(request_count)),
                        round(float(billed_cost_usd), 8) if billed_cost_usd is not None else None,
                        currency, json.dumps(pricing_snapshot or {}, sort_keys=True),
                        task_outcome, float(quality_score) if quality_score is not None else None,
                        measurement_source, _utc_now(),
                    ),
                )
                conn.commit()
            finally:
                conn.close()
        return uid

    def compute_cost_optimization_summary(self, repo_id: str) -> dict[str, Any]:
        """Return strictly source-labeled AI Cost Optimization metrics (never fabricates unavailable data!)."""
        with self._lock:
            conn = self._connect()
            try:
                ev = conn.execute(
                    """
                    SELECT COUNT(*) AS total_events,
                           COUNT(DISTINCT task_id) AS sessions,
                           SUM(CASE WHEN source = 'mcp' THEN 1 ELSE 0 END) AS mcp_calls,
                           SUM(tokens_used) AS sum_est_tokens,
                           AVG(duration_ms) AS avg_latency_ms
                    FROM retrieval_events WHERE repo_id = ?
                    """,
                    (repo_id,),
                ).fetchone()
                opt = conn.execute(
                    """
                    SELECT COUNT(*) AS opt_runs,
                           SUM(baseline_tokens) AS sum_base,
                           SUM(optimized_tokens) AS sum_opt,
                           SUM(duplicate_symbols_removed) AS sum_dup_syms,
                           SUM(duplicate_relationships_removed) AS sum_dup_rels,
                           SUM(symbols_retrieved) AS sum_syms,
                           SUM(dependencies_retrieved) AS sum_deps,
                           SUM(cache_reused) AS sum_reused,
                           AVG(stable_prefix_tokens) AS avg_stable_prefix
                    FROM optimization_metrics WHERE repo_id = ?
                    """,
                    (repo_id,),
                ).fetchone()
                prov = conn.execute(
                    """
                    SELECT COUNT(*) AS rows,
                           SUM(input_tokens) AS sum_in,
                           SUM(output_tokens) AS sum_out,
                           SUM(cache_creation_tokens) AS sum_cc,
                           SUM(cache_read_tokens) AS sum_cr,
                           SUM(request_count) AS sum_req,
                           SUM(billed_cost_usd) AS sum_cost
                    FROM provider_usage_records WHERE repo_id = ?
                    """,
                    (repo_id,),
                ).fetchone()
                by_cond_rows = conn.execute(
                    """
                    SELECT condition,
                           COUNT(*) AS runs,
                           SUM(input_tokens) AS sum_in,
                           SUM(output_tokens) AS sum_out,
                           SUM(cache_creation_tokens) AS sum_cc,
                           SUM(cache_read_tokens) AS sum_cr,
                           SUM(request_count) AS sum_req,
                           SUM(billed_cost_usd) AS sum_cost
                    FROM provider_usage_records
                    WHERE repo_id = ?
                    GROUP BY condition
                    """,
                    (repo_id,),
                ).fetchall()
                exp_rows = conn.execute(
                    """
                    SELECT usage_id, experiment_id, task_id, condition, provider, model,
                           input_tokens, output_tokens, cache_creation_tokens, cache_read_tokens,
                           request_count, billed_cost_usd, currency, task_outcome, quality_score,
                           measurement_source, created_at_utc
                    FROM provider_usage_records
                    WHERE repo_id = ?
                    ORDER BY created_at_utc DESC LIMIT 50
                    """,
                    (repo_id,),
                ).fetchall()

                has_prov = bool(prov and int(prov["rows"] or 0) > 0)
                by_cond = {str(r["condition"]): dict(r) for r in by_cond_rows}
                base_c = by_cond.get("baseline")
                gx_c = by_cond.get("graphlox")

                comparison: dict[str, Any]
                if base_c and gx_c and base_c.get("sum_cost") is not None and gx_c.get("sum_cost") is not None:
                    b_cost = float(base_c["sum_cost"])
                    g_cost = float(gx_c["sum_cost"])
                    cost_diff = round(g_cost - b_cost, 6)
                    pct = round(((b_cost - g_cost) / b_cost) * 100.0, 2) if b_cost > 0 else None
                    comparison = {
                        "available": True,
                        "measurement_source": "actual_provider_usage",
                        "baseline_cost_usd": round(b_cost, 6),
                        "graphlox_cost_usd": round(g_cost, 6),
                        "cost_difference_usd": cost_diff,
                        "cost_reduction_pct": pct,
                        "input_token_diff": int((gx_c["sum_in"] or 0) - (base_c["sum_in"] or 0)),
                        "output_token_diff": int((gx_c["sum_out"] or 0) - (base_c["sum_out"] or 0)),
                        "cached_token_diff": int((gx_c["sum_cr"] or 0) - (base_c["sum_cr"] or 0)),
                        "request_count_diff": int((gx_c["sum_req"] or 0) - (base_c["sum_req"] or 0)),
                    }
                else:
                    comparison = {
                        "available": False,
                        "measurement_source": "unavailable",
                        "baseline_cost_usd": None,
                        "graphlox_cost_usd": None,
                        "cost_difference_usd": None,
                        "cost_reduction_pct": None,
                        "note": "Unavailable — requires matched baseline and GraphLox provider usage records.",
                    }

                opt_runs = int(opt["opt_runs"] or 0) if opt else 0
                return {
                    "overview": {
                        "observed_sessions": int(ev["sessions"] or 0),
                        "mcp_tool_calls": int(ev["mcp_calls"] or 0),
                        "context_events": int(ev["total_events"] or 0),
                        "estimated_context_tokens": int(ev["sum_est_tokens"] or 0),
                        "provider_input_tokens": int(prov["sum_in"] or 0) if has_prov else None,
                        "provider_output_tokens": int(prov["sum_out"] or 0) if has_prov else None,
                        "provider_cache_creation_tokens": int(prov["sum_cc"] or 0) if has_prov else None,
                        "provider_cache_read_tokens": int(prov["sum_cr"] or 0) if has_prov else None,
                        "actual_api_cost_usd": round(float(prov["sum_cost"]), 6) if (has_prov and prov["sum_cost"] is not None) else None,
                        "measured_cost_reduction_pct": comparison.get("cost_reduction_pct"),
                        "sources": {
                            "graphlox_telemetry": "observed_sessions, mcp_tool_calls, context_events",
                            "estimated_tokens": "estimated_context_tokens",
                            "actual_provider_usage": "provider_input_tokens, provider_output_tokens, actual_api_cost_usd" if has_prov else "Unavailable",
                        },
                    },
                    "context_optimization": {
                        "available": opt_runs > 0,
                        "measurement_source": "graphlox_telemetry",
                        "optimization_runs": opt_runs,
                        "tokens_before": int(opt["sum_base"] or 0) if opt_runs else None,
                        "tokens_after": int(opt["sum_opt"] or 0) if opt_runs else None,
                        "duplicate_symbols_removed": int(opt["sum_dup_syms"] or 0) if opt_runs else None,
                        "duplicate_relationships_removed": int(opt["sum_dup_rels"] or 0) if opt_runs else None,
                        "symbols_retrieved": int(opt["sum_syms"] or 0) if opt_runs else None,
                        "dependencies_retrieved": int(opt["sum_deps"] or 0) if opt_runs else None,
                        "cache_reuse_hits": int(opt["sum_reused"] or 0) if opt_runs else None,
                        "avg_stable_prefix_tokens": round(float(opt["avg_stable_prefix"]), 1) if (opt_runs and opt["avg_stable_prefix"] is not None) else None,
                        "avg_retrieval_latency_ms": round(float(ev["avg_latency_ms"]), 2) if ev["avg_latency_ms"] is not None else None,
                    },
                    "cost_comparison": comparison,
                    "experiment_history": [dict(r) for r in exp_rows],
                }
            finally:
                conn.close()
