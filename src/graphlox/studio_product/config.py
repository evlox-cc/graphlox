"""Local-first configuration schema and persistence for GraphLox Product Layer."""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

DEFAULT_STATE_DIR = ".graphlox"
DEFAULT_CONFIG_FILENAME = "config.json"
DEFAULT_GRAPH_DB = "repo_graph.sqlite"
DEFAULT_TELEMETRY_DB = "telemetry.sqlite"
DEFAULT_API_HOST = "127.0.0.1"
DEFAULT_API_PORT = 8765

DEFAULT_IGNORE_PATTERNS: tuple[str, ...] = (
    ".git/",
    ".graphlox/",
    ".venv/",
    "venv/",
    "env/",
    "node_modules/",
    "__pycache__/",
    ".mypy_cache/",
    ".pytest_cache/",
    ".ruff_cache/",
    "dist/",
    "build/",
    "target/",
    "out/",
    "coverage/",
    ".next/",
    ".nuxt/",
    "*.pyc",
    "*.pyo",
    "*.so",
    "*.dylib",
    "*.dll",
    "*.min.js",
    "*.lock",
)

DEFAULT_SECRET_PATTERNS: tuple[str, ...] = (
    ".env",
    ".env.*",
    ".npmrc",
    ".pypirc",
    ".netrc",
    "id_rsa*",
    "id_ed25519*",
    "*.pem",
    "*.key",
    "*.p12",
    "*.pfx",
    "*.jks",
    "credentials.json",
    "service-account*.json",
    "*secret*.json",
)

VALID_PRIVACY_MODES = ("redacted", "summary_only", "full")
VALID_LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR")
VALID_RETRIEVAL_ENGINES = ("repo_intel", "hybrid_v27", "adco_v1_1", "adco_v1_2_1")


@dataclass(frozen=True, slots=True)
class ProductConfig:
    """Validated local configuration stored in `<repo>/.graphlox/config.json`."""

    schema_version: str = "1.0"
    repository_name: str = ""
    state_dir: str = DEFAULT_STATE_DIR
    graph_db_path: str = DEFAULT_GRAPH_DB
    telemetry_db_path: str = DEFAULT_TELEMETRY_DB
    ignore_patterns: tuple[str, ...] = DEFAULT_IGNORE_PATTERNS
    secret_exclusion_patterns: tuple[str, ...] = DEFAULT_SECRET_PATTERNS
    respect_gitignore: bool = True
    max_file_size_bytes: int = 1_048_576
    retrieval_engine: str = "repo_intel"
    tokenizer: str = "cl100k_base"
    default_context_budget: int = 4096
    max_context_budget: int = 32_768
    mcp_transport: str = "stdio"
    mcp_timeout_seconds: float = 30.0
    api_host: str = DEFAULT_API_HOST
    api_port: int = DEFAULT_API_PORT
    api_allowed_origins: tuple[str, ...] = (
        "http://127.0.0.1:8765",
        "http://localhost:8765",
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    )
    telemetry_enabled: bool = True
    telemetry_privacy_mode: str = "redacted"
    telemetry_store_context_snapshot: bool = True
    telemetry_max_context_chars: int = 24_000
    telemetry_retention_days: int = 30
    telemetry_max_events: int = 500
    logging_level: str = "INFO"

    def validate(self) -> ProductConfig:
        if self.default_context_budget < 100 or self.default_context_budget > self.max_context_budget:
            raise ValueError(
                f"default_context_budget ({self.default_context_budget}) must be between 100 and {self.max_context_budget}"
            )
        if self.api_port < 0 or self.api_port > 65535:
            raise ValueError(f"api_port must be 0..65535, got {self.api_port}")
        if self.api_host not in ("127.0.0.1", "localhost", "::1"):
            raise ValueError(
                f"Refusing non-localhost api_host={self.api_host!r}; GraphLox local API binds to localhost only."
            )
        if self.telemetry_privacy_mode not in VALID_PRIVACY_MODES:
            raise ValueError(f"telemetry_privacy_mode must be one of {VALID_PRIVACY_MODES}")
        if self.logging_level not in VALID_LOG_LEVELS:
            raise ValueError(f"logging_level must be one of {VALID_LOG_LEVELS}")
        if self.retrieval_engine not in VALID_RETRIEVAL_ENGINES:
            raise ValueError(f"retrieval_engine must be one of {VALID_RETRIEVAL_ENGINES}")
        if self.telemetry_retention_days < 1:
            raise ValueError("telemetry_retention_days must be >= 1")
        if self.telemetry_max_events < 10:
            raise ValueError("telemetry_max_events must be >= 10")
        return self

    def to_dict(self) -> dict[str, Any]:
        raw = asdict(self)
        for key in ("ignore_patterns", "secret_exclusion_patterns", "api_allowed_origins"):
            raw[key] = list(raw[key])
        return raw

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ProductConfig:
        allowed_fields = set(cls.__dataclass_fields__.keys())
        kwargs: dict[str, Any] = {}
        for k, v in data.items():
            if k not in allowed_fields:
                continue
            if k in ("ignore_patterns", "secret_exclusion_patterns", "api_allowed_origins") and isinstance(v, list):
                kwargs[k] = tuple(str(x) for x in v)
            else:
                kwargs[k] = v
        return cls(**kwargs).validate()

    def state_dir_path(self, repo_root: Path) -> Path:
        return (repo_root.resolve() / self.state_dir).resolve()

    def config_file_path(self, repo_root: Path) -> Path:
        return self.state_dir_path(repo_root) / DEFAULT_CONFIG_FILENAME

    def graph_db_file(self, repo_root: Path) -> Path:
        return self.state_dir_path(repo_root) / self.graph_db_path

    def telemetry_db_file(self, repo_root: Path) -> Path:
        return self.state_dir_path(repo_root) / self.telemetry_db_path


def load_product_config(repo_root: Path | str) -> ProductConfig:
    """Load `.graphlox/config.json` if present, otherwise return validated defaults."""
    root = Path(repo_root).resolve()
    default = ProductConfig(repository_name=root.name)
    cfg_path = default.config_file_path(root)
    if not cfg_path.is_file():
        return default
    try:
        raw = json.loads(cfg_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(
            f"Malformed or unreadable GraphLox config JSON at {cfg_path}: {exc}. "
            "Fix the file or run `graphlox init --force` to regenerate defaults."
        ) from exc
    if not isinstance(raw, dict):
        raise ValueError(f"Invalid GraphLox config JSON at {cfg_path}: expected object")
    if not raw.get("repository_name"):
        raw["repository_name"] = root.name
    return ProductConfig.from_dict(raw)


def save_product_config(
    repo_root: Path | str,
    config: ProductConfig,
    *,
    overwrite: bool = True,
) -> Path:
    """Atomically write `.graphlox/config.json` inside the repository state directory."""
    cfg = config.validate()
    root = Path(repo_root).resolve()
    sdir = cfg.state_dir_path(root)
    # Confine state dir inside repo root
    sdir.relative_to(root)
    sdir.mkdir(parents=True, exist_ok=True)
    cfg_path = cfg.config_file_path(root)
    if cfg_path.exists() and not overwrite:
        return cfg_path
    text = json.dumps(cfg.to_dict(), indent=2, sort_keys=True) + "\n"
    fd, tmp_name = tempfile.mkstemp(dir=str(sdir), prefix=".config.", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, cfg_path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise
    return cfg_path


def write_state_gitignore(repo_root: Path | str, *, overwrite: bool = False) -> Path:
    """Create `.graphlox/.gitignore` ignoring local DBs, locks, and telemetry."""
    root = Path(repo_root).resolve()
    sdir = (root / DEFAULT_STATE_DIR).resolve()
    sdir.mkdir(parents=True, exist_ok=True)
    gi = sdir / ".gitignore"
    if gi.exists() and not overwrite:
        return gi
    content = (
        "# GraphLox generated local state (do not commit)\n"
        "*.sqlite\n"
        "*.sqlite-wal\n"
        "*.sqlite-shm\n"
        "*.lock\n"
        "repo_graph.json\n"
        "sessions/\n"
        "logs/\n"
    )
    gi.write_text(content, encoding="utf-8")
    return gi
