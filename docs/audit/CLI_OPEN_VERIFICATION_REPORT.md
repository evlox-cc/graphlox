# CLI `graphlox open` Verification Report (`CLI_OPEN_VERIFICATION_REPORT.md`)

**Date:** 2026-12-31  
**Version:** `0.2.0`

## Verified Behaviors
| Requirement | Status | Evidence |
|---|---|---|
| Detect current/target repository & uninitialized/unindexed states | **PASS** | Prints clear guidance when `.graphlox/config.json` or index is absent; supports `--auto-index` |
| Reuse already-running Studio instance for the same repository | **PASS** | `find_running_studio_url()` verifies `GET /api/health` + `repository_root`; tested in `test_studio_open_port_selection_reuse_and_new_endpoints` |
| Automatic port selection when preferred port is occupied | **PASS** | `select_available_port()` scans upward; verified in both unit test AND live wheel subprocess (`task-2973`) |
| Safe browser opening (`--no-browser` & failure handling) | **PASS** | `open_browser_safe()` catches `webbrowser` errors and prints manual URL; tested via monkeypatch |
| Graceful shutdown on `Ctrl+C` / `SIGTERM` | **PASS** | Signal handler triggers `server.shutdown()` and `server.server_close()`; verified `rc=0` in live subprocess |
| Localhost-only binding (`127.0.0.1`, `localhost`, `::1`) | **PASS** | Non-localhost (`0.0.0.0`) refused with exit code `1` |
| Serves `studio_dist/` if built, else zero-build `studio_ui/` | **PASS** | `_active_studio_dir()` implemented & verified serving `studio_ui/index.html` from built wheel |
| Real desktop browser visual click-through | **NOT RUN** | Terminal-only verification environment; HTTP responses verified |
