"""Enhanced secret scrubbing & boundary validation for GraphLox Product Layer.

Wraps ``graphlox.product.security`` without modifying it, adding scrubbing for:
  - URL-embedded credentials (e.g. ``postgres://user:pass@host``, ``redis://:pass@host``)
  - Common secret assignments (e.g. ``AWS_SECRET_ACCESS_KEY=...``, ``DB_PASSWORD=...``)
  - Additional token prefixes (``github_pat_``, ``xox[baprs]-``, ``hf_``)
  - Relative/absolute path confinement helpers for API and MCP inputs.
"""

from __future__ import annotations

import re
from pathlib import Path

from graphlox.product.security import is_sensitive_file as _base_is_sensitive_file
from graphlox.product.security import redact_secrets as _base_redact_secrets

_EXTRA_PATTERNS: tuple[re.Pattern[str], ...] = (
    # URL-embedded credentials: scheme://user:password@host or scheme://:password@host
    re.compile(r"([a-zA-Z][a-zA-Z0-9+.\-]*://[^:/\s@\"']*:)([^@/\s\"']+)(@)"),
    # Assignment-style secrets (only redacts values >= 8 chars to avoid trivial placeholders)
    re.compile(
        r"(?i)(\b(?:aws_secret_access_key|db_password|database_password|client_secret|"
        r"secret_key|private_key|api_secret|access_token|auth_token|password)\b\s*[:=]\s*['\"]?)"
        r"([^\s'\",;]{8,})"
    ),
    # Additional token formats (GitHub, Slack, HuggingFace, Anthropic, OpenRouter, OpenAI, Bearer)
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"xox[baprs]-[0-9A-Za-z\-]{10,}"),
    re.compile(r"\bhf_[A-Za-z0-9]{20,}"),
    re.compile(r"\bsk-ant-[A-Za-z0-9_\-]{16,}"),
    re.compile(r"\bsk-or-v1-[A-Za-z0-9]{16,}"),
    re.compile(r"(?i)(Bearer\s+)([A-Za-z0-9._\-]{16,})"),
)


def is_sensitive_file(relative_path: str) -> bool:
    return _base_is_sensitive_file(relative_path)


def redact_secrets(text: str) -> str:
    """Scrub API keys, private keys, URL-embedded credentials, and secret assignments."""
    if not text:
        return text
    out = _base_redact_secrets(text)
    for pat in _EXTRA_PATTERNS:
        if pat.groups == 3:
            out = pat.sub(r"\1[REDACTED_SECRET]\3", out)
        elif pat.groups == 2:
            out = pat.sub(r"\1[REDACTED_SECRET]", out)
        else:
            out = pat.sub("[REDACTED_SECRET]", out)
    return out


def validate_repo_relative_path(raw: str | None, repo_root: Path) -> str | None:
    """Validate that *raw* stays strictly inside *repo_root* and contains no traversal or NUL."""
    if raw is None or raw == "":
        return None
    norm = str(raw).replace("\\", "/")
    if "\x00" in norm:
        raise PermissionError("Path must not contain NUL bytes.")
    parts = [p for p in norm.split("/") if p]
    if ".." in parts:
        raise PermissionError("Path traversal ('..') is forbidden.")
    p = Path(norm)
    root_res = repo_root.resolve()
    candidate = p.resolve() if p.is_absolute() else (root_res / norm).resolve()
    try:
        rel_safe = candidate.relative_to(root_res).as_posix()
    except ValueError as exc:
        raise PermissionError(f"Path outside repository boundary (including symlink target) rejected: {raw!r}") from exc
    return rel_safe
