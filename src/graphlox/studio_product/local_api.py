"""Localhost-only Local API server for GraphLox Studio & local tooling.

Implements all 16 core REST endpoints plus config endpoints and serves the
interactive GraphLox Studio SPA at ``/``. Uses Python stdlib
``ThreadingHTTPServer`` so it runs with zero extra dependencies today, and also
provides an optional ``create_fastapi_app`` factory when ``graphlox[product]``
is installed.
"""

from __future__ import annotations

import json
import mimetypes
import re
import signal
import socket
import threading
import urllib.error
import urllib.parse
import urllib.request
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from graphlox.studio_product.security_util import redact_secrets, validate_repo_relative_path
from graphlox.studio_product.config import DEFAULT_API_HOST, DEFAULT_API_PORT
from graphlox.studio_product.service import PRODUCT_VERSION, GraphLoxProductService

STUDIO_UI_DIR = Path(__file__).resolve().parent / "studio_ui"
STUDIO_DIST_DIR = Path(__file__).resolve().parent / "studio_dist"
MAX_REQUEST_BODY_BYTES = 1_048_576  # 1 MiB
_LOCAL_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})


def _parse_int_param(qs: dict[str, list[str]], key: str, default: int, minimum: int, maximum: int) -> int:
    raw = qs.get(key, [None])[0]
    if raw is None or raw == "":
        return default
    try:
        val = int(raw)
    except ValueError as exc:
        raise ValueError(f"Query parameter '{key}' must be an integer.") from exc
    if val < minimum or val > maximum:
        raise ValueError(f"Query parameter '{key}' must be between {minimum} and {maximum}.")
    return val


def _parse_str_param(qs: dict[str, list[str]], key: str) -> str | None:
    vals = qs.get(key)
    if not vals:
        return None
    s = vals[0].strip()
    return s if s else None


class GraphLoxLocalAPIRouter:
    """Framework-agnostic route dispatcher shared by the stdlib server and tests."""

    def __init__(self, service: GraphLoxProductService) -> None:
        self.service = service
        self._index_lock = threading.Lock()
        self._index_in_progress = False
        self._last_index_error: str | None = None

    def dispatch(
        self,
        method: str,
        raw_path: str,
        query_string: str = "",
        body: dict[str, Any] | None = None,
    ) -> tuple[int, dict[str, Any]]:
        """Dispatch an API call and return ``(http_status, json_payload)``."""
        path = urllib.parse.unquote(raw_path).rstrip("/") or "/"
        qs = urllib.parse.parse_qs(query_string, keep_blank_values=False)

        try:
            if method == "GET":
                return self._handle_get(path, qs)
            if method == "POST":
                return self._handle_post(path, body or {})
            if method == "PATCH":
                return self._handle_patch(path, body or {})
            return 405, {"error": f"Method {method} not allowed.", "code": "method_not_allowed"}
        except ValueError as exc:
            return 400, {"error": redact_secrets(str(exc)), "code": "bad_request"}
        except PermissionError as exc:
            return 403, {"error": redact_secrets(str(exc)), "code": "forbidden"}
        except FileNotFoundError as exc:
            return 404, {"error": redact_secrets(str(exc)), "code": "not_found"}
        except Exception as exc:  # noqa: BLE001
            return 500, {"error": redact_secrets(f"{type(exc).__name__}: {exc}"), "code": "internal_error"}

    def _handle_get(self, path: str, qs: dict[str, list[str]]) -> tuple[int, dict[str, Any]]:
        svc = self.service

        if path == "/api/health":
            summary = svc.get_repository_summary()
            return 200, {
                "status": "ok",
                "version": PRODUCT_VERSION,
                "repository_name": summary["name"],
                "repository_root": summary["root_path"],
                "indexed": summary["indexed"],
                "graph_status": summary["status"],
                "indexing_in_progress": self._index_in_progress,
                "telemetry_schema_version": svc.telemetry.schema_version(),
            }

        if path == "/api/doctor":
            return 200, svc.doctor()

        if path == "/api/index/status":
            return 200, {
                "in_progress": self._index_in_progress,
                "last_error": self._last_index_error,
            }

        if path == "/api/repository":
            return 200, svc.get_repository_summary()

        if path == "/api/repository/stats":
            s = svc.get_repository_summary()
            return 200, {
                "repo_id": s["repo_id"],
                "name": s["name"],
                "status": s["status"],
                "indexed": s["indexed"],
                "files_indexed": s["files_indexed"],
                "symbols_count": s["symbols_count"],
                "relationships_count": s["relationships_count"],
                "nodes_count": s["nodes_count"],
                "nodes_by_kind": s.get("nodes_by_kind", {}),
                "edges_by_kind": s.get("edges_by_kind", {}),
                "languages": s["languages"],
                "major_modules": s["major_modules"],
                "last_indexed_at_utc": s["last_indexed_at_utc"],
                "last_index_mode": s["last_index_mode"],
                "last_index_duration_ms": s.get("last_index_duration_ms"),
            }

        if path == "/api/graph":
            level = _parse_str_param(qs, "level") or "module"
            if level not in ("module", "file", "symbol"):
                raise ValueError("Parameter 'level' must be 'module', 'file', or 'symbol'.")
            module = validate_repo_relative_path(_parse_str_param(qs, "module"), svc.repo_root)
            return 200, svc.get_graph_data(
                level=level,
                module=module,
                entity_type=_parse_str_param(qs, "entity_type"),
                relationship_type=_parse_str_param(qs, "relationship_type"),
                search=_parse_str_param(qs, "search"),
                limit=_parse_int_param(qs, "limit", 120, 1, 500),
                offset=_parse_int_param(qs, "offset", 0, 0, 100_000),
            )

        if path == "/api/graph/nodes":
            level = _parse_str_param(qs, "level") or "file"
            if level not in ("module", "file", "symbol"):
                raise ValueError("Parameter 'level' must be 'module', 'file', or 'symbol'.")
            module = validate_repo_relative_path(_parse_str_param(qs, "module"), svc.repo_root)
            res = svc.get_graph_data(
                level=level,
                module=module,
                entity_type=_parse_str_param(qs, "entity_type"),
                search=_parse_str_param(qs, "search"),
                limit=_parse_int_param(qs, "limit", 100, 1, 500),
                offset=_parse_int_param(qs, "offset", 0, 0, 100_000),
            )
            return 200, {
                "items": res["nodes"],
                "total": res["total_nodes"],
                "truncated": res["truncated"],
                "warnings": res["warnings"],
            }

        m_node = re.fullmatch(r"/api/graph/nodes/(.+)", path)
        if m_node:
            node_id = m_node.group(1)
            if node_id.startswith("mod:"):
                mod = node_id[4:]
                return 200, svc.get_graph_data(level="file", module=mod, limit=200)
            det = svc.get_symbol_details(node_id, include_source=True)
            if not det.get("found"):
                return 404, {"error": det.get("error", f"Node not found: {node_id}"), "code": "not_found"}
            return 200, det

        if path == "/api/graph/edges":
            level = _parse_str_param(qs, "level") or "module"
            if level not in ("module", "file", "symbol"):
                raise ValueError("Parameter 'level' must be 'module', 'file', or 'symbol'.")
            res = svc.get_graph_data(
                level=level,
                module=_parse_str_param(qs, "module"),
                relationship_type=_parse_str_param(qs, "relationship_type"),
                limit=_parse_int_param(qs, "limit", 150, 1, 500),
                offset=_parse_int_param(qs, "offset", 0, 0, 100_000),
            )
            return 200, {
                "items": res["edges"],
                "total": res["total_edges"],
                "warnings": res["warnings"],
            }

        if path == "/api/symbols":
            return 200, svc.list_symbols(
                query=_parse_str_param(qs, "q") or _parse_str_param(qs, "query"),
                file_path=_parse_str_param(qs, "file_path"),
                entity_type=_parse_str_param(qs, "entity_type"),
                limit=_parse_int_param(qs, "limit", 50, 1, 200),
                offset=_parse_int_param(qs, "offset", 0, 0, 100_000),
            )

        m_sym = re.fullmatch(r"/api/symbols/(.+)", path)
        if m_sym:
            sym_id = m_sym.group(1)
            inc_src = (_parse_str_param(qs, "include_source") or "true").lower() != "false"
            det = svc.get_symbol_details(sym_id, include_source=inc_src)
            if not det.get("found"):
                return 404, {"error": det.get("error", f"Symbol not found: {sym_id}"), "code": "not_found"}
            return 200, det

        m_dep = re.fullmatch(r"/api/dependencies/(.+)", path)
        if m_dep:
            sym_id = m_dep.group(1)
            depth = _parse_int_param(qs, "max_depth", 2, 1, 4)
            dep = svc.get_dependencies(sym_id, max_depth=depth)
            if not dep.get("found"):
                return 404, {"error": dep.get("error", f"Entity not found: {sym_id}"), "code": "not_found"}
            return 200, dep

        m_rel = re.fullmatch(r"/api/related-files/(.+)", path)
        if m_rel:
            target = m_rel.group(1)
            if "/" in target or "\\" in target:
                validate_repo_relative_path(target, svc.repo_root)
            limit = _parse_int_param(qs, "limit", 25, 1, 100)
            rel = svc.get_related_files(target, limit=limit)
            if not rel.get("found"):
                return 404, {"error": rel.get("error", f"Entity not found: {target}"), "code": "not_found"}
            return 200, rel

        if path == "/api/tasks":
            return 200, svc.get_task_history(
                limit=_parse_int_param(qs, "limit", 50, 1, 200),
                offset=_parse_int_param(qs, "offset", 0, 0, 100_000),
            )

        m_task_ctx = re.fullmatch(r"/api/tasks/([^/]+)/context", path)
        if m_task_ctx:
            task_id = m_task_ctx.group(1)
            ctx = svc.telemetry.get_task_context(task_id)
            if ctx is None:
                return 404, {"error": f"Context snapshot not found for task: {task_id}", "code": "not_found"}
            return 200, ctx

        m_task = re.fullmatch(r"/api/tasks/([^/]+)", path)
        if m_task:
            task_id = m_task.group(1)
            det = svc.telemetry.get_task_detail(task_id)
            if det is None:
                return 404, {"error": f"Task not found: {task_id}", "code": "not_found"}
            return 200, det

        if path == "/api/metrics":
            return 200, svc.get_context_metrics()

        if path == "/api/cost-optimization":
            return 200, svc.get_cost_optimization_summary()

        if path == "/api/cost-optimization/strategy":
            task_q = _parse_str_param(qs, "task") or "Inspect repository architecture"
            budget = _parse_int_param(
                qs,
                "token_budget",
                svc.config.default_context_budget,
                100,
                svc.config.max_context_budget,
            )
            return 200, svc.recommend_retrieval_strategy(task_q, max_budget=budget)

        if path == "/api/config":
            return 200, svc.config.to_dict()

        return 404, {"error": f"Unknown API endpoint: {path}", "code": "not_found"}

    def _handle_post(self, path: str, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        svc = self.service

        if path == "/api/index":
            force_full = bool(body.get("force_full", False))
            with self._index_lock:
                self._index_in_progress = True
                self._last_index_error = None
                try:
                    res = svc.index_repository(force_full=force_full)
                    return 200, res
                except Exception as exc:  # noqa: BLE001
                    self._last_index_error = redact_secrets(str(exc))
                    raise
                finally:
                    self._index_in_progress = False

        if path == "/api/tasks/retrieve":
            task_desc = body.get("task_description") or body.get("task")
            if not isinstance(task_desc, str) or not task_desc.strip():
                raise ValueError("Request body must include non-empty 'task_description'.")
            budget = body.get("token_budget")
            if budget is not None:
                budget = int(budget)
            mode = body.get("mode")
            if mode is not None:
                res = svc.get_adaptive_task_context(
                    task_desc.strip(),
                    token_budget=budget,
                    mode=str(mode),
                    source="studio",
                )
                return 200, res
            engine = body.get("engine")
            if engine is not None:
                engine = str(engine)
            res = svc.get_task_context(
                task_desc.strip(),
                token_budget=budget,
                engine_override=engine,
                source="studio",
            )
            return 200, res

        if path == "/api/cost-optimization/usage":
            provider = str(body.get("provider") or "").strip()
            model = str(body.get("model") or "").strip()
            if not provider or not model:
                raise ValueError("Fields 'provider' and 'model' are required.")
            res = svc.record_provider_usage(
                provider=provider,
                model=model,
                input_tokens=int(body.get("input_tokens") or 0),
                output_tokens=int(body.get("output_tokens") or 0),
                cache_creation_tokens=int(body.get("cache_creation_tokens") or 0),
                cache_read_tokens=int(body.get("cache_read_tokens") or 0),
                request_count=int(body.get("request_count") or 1),
                billed_cost_usd=float(body["billed_cost_usd"]) if body.get("billed_cost_usd") is not None else None,
                experiment_id=body.get("experiment_id"),
                task_id=body.get("task_id"),
                condition=str(body.get("condition") or "graphlox"),
                task_outcome=body.get("task_outcome"),
                quality_score=float(body["quality_score"]) if body.get("quality_score") is not None else None,
                measurement_source=str(body.get("measurement_source") or "imported_usage"),
            )
            return 200, res

        return 404, {"error": f"Unknown POST endpoint: {path}", "code": "not_found"}

    def _handle_patch(self, path: str, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        if path == "/api/config":
            allowed_keys = {
                "retrieval_engine",
                "default_context_budget",
                "telemetry_enabled",
                "telemetry_privacy_mode",
                "telemetry_store_context_snapshot",
                "telemetry_retention_days",
                "telemetry_max_events",
                "logging_level",
            }
            filtered = {k: v for k, v in body.items() if k in allowed_keys}
            if not filtered:
                raise ValueError(f"No editable config keys provided. Allowed: {sorted(allowed_keys)}")
            updated = self.service.update_config(filtered)
            return 200, updated.to_dict()
        return 404, {"error": f"Unknown PATCH endpoint: {path}", "code": "not_found"}


def _active_studio_dir() -> Path:
    """Prefer compiled React Vite bundle (`studio_dist/`) if present, else zero-build `studio_ui/`."""
    if (STUDIO_DIST_DIR / "index.html").is_file():
        return STUDIO_DIST_DIR.resolve()
    return STUDIO_UI_DIR.resolve()


def _resolve_static_asset(rel_path: str) -> Path | None:
    base = _active_studio_dir()
    clean = rel_path.lstrip("/") or "index.html"
    if ".." in clean.split("/") or "\x00" in clean:
        return None
    target = (base / clean).resolve()
    try:
        target.relative_to(base)
    except ValueError:
        return None
    if target.is_file():
        return target
    return None


def create_local_http_server(
    service: GraphLoxProductService,
    *,
    host: str = DEFAULT_API_HOST,
    port: int = DEFAULT_API_PORT,
) -> ThreadingHTTPServer:
    """Create a localhost-only ``ThreadingHTTPServer`` serving the 16+ API routes & Studio UI."""
    if host not in _LOCAL_HOSTS:
        raise ValueError(
            f"Refusing to bind GraphLox Local API to non-localhost address {host!r}. "
            f"Use one of {sorted(_LOCAL_HOSTS)}."
        )
    router = GraphLoxLocalAPIRouter(service)
    allowed_origins = set(service.config.api_allowed_origins)

    class Handler(BaseHTTPRequestHandler):
        server_version = f"GraphLoxLocalAPI/{PRODUCT_VERSION}"

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            # Suppress noisy stdout access logs; keep API output quiet unless debugging.
            return

        def _cors_origin(self) -> str | None:
            origin = self.headers.get("Origin")
            if not origin:
                return None
            actual_port = self.server.server_address[1]  # type: ignore[attr-defined]
            dynamic = {
                f"http://127.0.0.1:{actual_port}",
                f"http://localhost:{actual_port}",
                f"http://[::1]:{actual_port}",
            }
            if origin in allowed_origins or origin in dynamic:
                return origin
            return None

        def _is_allowed_host(self) -> bool:
            host_hdr = (self.headers.get("Host") or "").strip().lower()
            if not host_hdr:
                return True
            # Strip port safely (supports IPv6 bracketed [::1]:8765)
            if host_hdr.startswith("["):
                hostname = host_hdr.split("]", 1)[0].lstrip("[")
            else:
                hostname = host_hdr.rsplit(":", 1)[0]
            return hostname in _LOCAL_HOSTS

        def _send_json(self, status: int, payload: dict[str, Any]) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            origin = self._cors_origin()
            if origin:
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Vary", "Origin")
            self.end_headers()
            self.wfile.write(raw)

        def _send_static(self, asset: Path) -> None:
            raw = asset.read_bytes()
            ctype, _ = mimetypes.guess_type(str(asset))
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", f"{ctype or 'text/html'}; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(raw)

        def _read_json_body(self) -> dict[str, Any]:
            length_str = self.headers.get("Content-Length") or "0"
            try:
                length = int(length_str)
            except ValueError as exc:
                raise ValueError("Invalid Content-Length header.") from exc
            if length < 0 or length > MAX_REQUEST_BODY_BYTES:
                raise ValueError(f"Request body exceeds limit ({MAX_REQUEST_BODY_BYTES} bytes).")
            if length == 0:
                return {}
            data = self.rfile.read(length)
            try:
                obj = json.loads(data.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise ValueError(f"Invalid JSON request body: {exc}") from exc
            if not isinstance(obj, dict):
                raise ValueError("JSON request body must be an object.")
            return obj

        def do_OPTIONS(self) -> None:  # noqa: N802
            origin = self._cors_origin()
            if origin:
                self.send_response(HTTPStatus.NO_CONTENT)
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Access-Control-Allow-Methods", "GET, POST, PATCH, OPTIONS")
                self.send_header("Access-Control-Allow-Headers", "Content-Type")
                self.send_header("Vary", "Origin")
                self.end_headers()
            else:
                self.send_response(HTTPStatus.FORBIDDEN)
                self.end_headers()

        def do_GET(self) -> None:  # noqa: N802
            if not self._is_allowed_host():
                self._send_json(403, {"error": "Invalid Host header (localhost only).", "code": "forbidden"})
                return
            parsed = urllib.parse.urlsplit(self.path)
            if parsed.path.startswith("/api/"):
                status, payload = router.dispatch("GET", parsed.path, parsed.query)
                self._send_json(status, payload)
                return
            # Serve Studio UI SPA
            asset = _resolve_static_asset(parsed.path)
            if asset is None:
                if ".." in parsed.path:
                    self._send_json(403, {"error": "Path traversal forbidden.", "code": "forbidden"})
                    return
                # SPA fallback only for non-file routes without extension
                if "." not in Path(parsed.path).name:
                    asset = _resolve_static_asset("index.html")
            if asset is None:
                self._send_json(404, {"error": "Studio UI asset not found.", "code": "not_found"})
                return
            self._send_static(asset)

        def do_POST(self) -> None:  # noqa: N802
            if not self._is_allowed_host():
                self._send_json(403, {"error": "Invalid Host header (localhost only).", "code": "forbidden"})
                return
            parsed = urllib.parse.urlsplit(self.path)
            if not parsed.path.startswith("/api/"):
                self._send_json(404, {"error": "Not found.", "code": "not_found"})
                return
            try:
                body = self._read_json_body()
            except ValueError as exc:
                self._send_json(400, {"error": str(exc), "code": "bad_request"})
                return
            status, payload = router.dispatch("POST", parsed.path, parsed.query, body)
            self._send_json(status, payload)

        def do_PATCH(self) -> None:  # noqa: N802
            if not self._is_allowed_host():
                self._send_json(403, {"error": "Invalid Host header (localhost only).", "code": "forbidden"})
                return
            parsed = urllib.parse.urlsplit(self.path)
            if not parsed.path.startswith("/api/"):
                self._send_json(404, {"error": "Not found.", "code": "not_found"})
                return
            try:
                body = self._read_json_body()
            except ValueError as exc:
                self._send_json(400, {"error": str(exc), "code": "bad_request"})
                return
            status, payload = router.dispatch("PATCH", parsed.path, parsed.query, body)
            self._send_json(status, payload)

    return ThreadingHTTPServer((host, port), Handler)


def find_running_studio_url(host: str, port: int, repo_root: Path) -> str | None:
    """If GraphLox Studio is already running on ``host:port`` for ``repo_root``, return its URL."""
    if port <= 0:
        return None
    url = f"http://{host}:{port}"
    try:
        req = urllib.request.Request(f"{url}/api/health", headers={"Host": f"{host}:{port}"})
        with urllib.request.urlopen(req, timeout=0.6) as resp:
            if resp.status != 200:
                return None
            data = json.loads(resp.read().decode("utf-8"))
            if data.get("status") == "ok" and data.get("repository_root") == str(repo_root.resolve()):
                return url
    except (OSError, urllib.error.URLError, ValueError, json.JSONDecodeError):
        return None
    return None


def select_available_port(host: str, preferred_port: int, *, max_scan: int = 50) -> int:
    """Return ``preferred_port`` if free, otherwise scan upward for an available localhost port."""
    if preferred_port == 0:
        return 0
    for candidate in range(preferred_port, min(65535, preferred_port + max_scan + 1)):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind((host, candidate))
                return candidate
            except OSError:
                continue
    return 0


def open_browser_safe(url: str) -> bool:
    """Attempt to open *url* in the system browser; never raises on headless or broken systems."""
    try:
        import webbrowser

        return bool(webbrowser.open(url))
    except Exception:  # noqa: BLE001
        return False


def serve_local_api(
    service: GraphLoxProductService,
    *,
    host: str = DEFAULT_API_HOST,
    port: int = DEFAULT_API_PORT,
    open_browser: bool = False,
    auto_index: bool = False,
) -> None:
    """Start (or reuse) GraphLox Local API + Studio UI and block until interrupted."""
    if host not in _LOCAL_HOSTS:
        raise ValueError(
            f"Refusing to bind GraphLox Local API to non-localhost address {host!r}. "
            f"Use one of {sorted(_LOCAL_HOSTS)}."
        )

    # 1. Reuse existing running GraphLox Studio instance for this repository
    existing_url = find_running_studio_url(host, port, service.repo_root)
    if existing_url is not None:
        print(f"GraphLox Studio is already running at {existing_url} (repository: {service.repo_root})", flush=True)
        if open_browser:
            if not open_browser_safe(existing_url):
                print(f"Could not open browser automatically. Open {existing_url} manually.", flush=True)
        return

    # 2. Check initialization / indexing state and inform user clearly
    summary = service.get_repository_summary()
    if not summary["config_exists"]:
        print(
            f"Note: Repository is not initialized yet ({service.repo_root}). "
            "Run `graphlox init` or click 'Index' in GraphLox Studio.",
            flush=True,
        )
    if not summary["indexed"]:
        if auto_index:
            print("Repository not indexed yet — running initial index...", flush=True)
            idx = service.index_repository(force_full=False)
            print(
                f"Indexed {idx['files_indexed']} files, {idx['symbols_count']} symbols "
                f"in {idx['duration_ms']} ms.",
                flush=True,
            )
        else:
            print("Note: Repository is not indexed yet. Click 'Index' in Studio or run `graphlox index --product`.", flush=True)

    # 3. Select available port (never crash on occupied default port!)
    chosen_port = select_available_port(host, port)
    if port > 0 and chosen_port != port:
        print(f"Port {port} is busy; starting GraphLox Studio on port {chosen_port}.", flush=True)

    server = create_local_http_server(service, host=host, port=chosen_port)
    actual_host, actual_port = server.server_address[:2]
    url = f"http://{actual_host}:{actual_port}"
    print(f"GraphLox Studio (by EVLOX) running at {url} (repository: {service.repo_root})", flush=True)
    print("Press Ctrl+C to stop.", flush=True)

    if open_browser:
        def _launch() -> None:
            if not open_browser_safe(url):
                print(f"Could not open browser automatically. Open {url} manually.")

        threading.Timer(0.35, _launch).start()

    stop_event = threading.Event()

    def _handle_sig(_signum: int, _frame: Any) -> None:
        stop_event.set()
        threading.Thread(target=server.shutdown, daemon=True).start()

    prev_sigterm = None
    if threading.current_thread() is threading.main_thread():
        prev_sigterm = signal.signal(signal.SIGTERM, _handle_sig)

    try:
        server.serve_forever(poll_interval=0.25)
    except KeyboardInterrupt:
        pass
    finally:
        if prev_sigterm is not None and threading.current_thread() is threading.main_thread():
            signal.signal(signal.SIGTERM, prev_sigterm)
        server.server_close()
        print("\nGraphLox Studio stopped cleanly.")


def create_fastapi_app(service: GraphLoxProductService) -> Any:
    """Optional FastAPI application factory exposing the exact same routes.

    Requires ``pip install "graphlox[product]"``.
    """
    try:
        from fastapi import FastAPI, Request  # type: ignore[import-not-found]
        from fastapi.middleware.cors import CORSMiddleware  # type: ignore[import-not-found]
        from fastapi.responses import FileResponse, JSONResponse  # type: ignore[import-not-found]
    except ImportError as exc:
        raise ImportError(
            "Optional package 'fastapi' is not installed. Run `pip install \"graphlox[product]\"` "
            "or use the built-in zero-dependency Local API via `graphlox open`."
        ) from exc

    app = FastAPI(title="GraphLox Local API", version=PRODUCT_VERSION)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(service.config.api_allowed_origins),
        allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
        allow_headers=["Content-Type"],
    )
    router = GraphLoxLocalAPIRouter(service)

    async def api_proxy(full_path: str, request: Any) -> Any:
        body: dict[str, Any] = {}
        if request.method in ("POST", "PATCH"):
            raw = await request.body()
            if raw:
                body = json.loads(raw.decode("utf-8"))
        status, payload = router.dispatch(request.method, f"/api/{full_path}", str(request.url.query), body)
        return JSONResponse(status_code=status, content=payload)

    # Resolve annotations BEFORE FastAPI registers the route (avoids `from __future__ import annotations`
    # looking up local `Request` in module globals).
    api_proxy.__annotations__ = {
        "full_path": str,
        "request": Request,
        "return": JSONResponse,
    }
    app.api_route("/api/{full_path:path}", methods=["GET", "POST", "PATCH"])(api_proxy)

    @app.get("/")
    async def studio_index() -> Any:
        index_html = _resolve_static_asset("index.html")
        if index_html is None:
            return JSONResponse(status_code=404, content={"error": "Studio UI missing."})
        return FileResponse(str(index_html))

    return app
