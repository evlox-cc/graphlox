# Task Telemetry & Local Storage

GraphLox stores developer-local telemetry separately from all frozen research benchmark artifacts.

- **Location:** `<repo>/.graphlox/telemetry.sqlite` (SQLite WAL mode, foreign keys enabled).
- **Schema Version:** `1` (tracked in `schema_migrations`).
- **Git Ignore:** `graphlox init` writes `.graphlox/.gitignore` ignoring `*.sqlite`, `*.sqlite-wal`, `*.sqlite-shm`, `*.lock`, `sessions/`, and `logs/`.

## Entities
1. `repositories` — Repository ID, name, root path, default engine, last indexed time.
2. `index_runs` — Mode (`full_rebuild` / `incremental`), status, file/symbol/edge counts, duration, errors.
3. `tasks` — Safe task title/description, SHA-256 hash, source (`mcp`, `studio`, `api`, `cli`).
4. `retrieval_events` — Engine, status (`success` / `empty` / `failed`), token budget/used, counts, latency, warnings, config snapshot.
5. `retrieved_entities` — Selected symbols with file path, line range, score, and selection reason.
6. `context_snapshots` — Optional redacted rendered context with SHA-256 and truncation flag.
7. `verification_runs` — External patch/test/resolution outcomes when explicitly attached.
8. `metric_snapshots` — Reserved for persisted periodic metric snapshots.

## Privacy Modes
- `redacted` *(default)* — Scrubs detected secrets/tokens from task text, warnings, and context snapshots; caps description length.
- `summary_only` — Keeps only the redacted first line of task descriptions and omits stored context snapshots.
- `full` — Keeps fuller redacted text (still scrubs detected secret patterns).

## Retention Pruning
After each recorded retrieval event, events older than `telemetry_retention_days` (default `30`) or exceeding `telemetry_max_events` (default `500`) are pruned automatically along with orphaned tasks.

## Honest Metrics Policy
Ground-truth quality metrics (recall, precision, F1, dependency coverage) always report `measured: false` / `"Not measured"` on live repository usage because no ground-truth labels exist. Task outcomes report `"Not measured"` unless `verification_runs` rows are explicitly recorded.
