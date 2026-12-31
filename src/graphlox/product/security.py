"""Security helpers for GraphLox Product Engine: secret redaction & sensitive-file filtering."""

from __future__ import annotations

import re

_SECRET_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"sk-or-v1-[A-Za-z0-9_\-]{12,}"),
    re.compile(r"sk-ant-[A-Za-z0-9_\-]{8,}"),
    re.compile(r"sk-proj-[A-Za-z0-9_\-]{12,}"),
    re.compile(r"sk-[A-Za-z0-9_\-]{16,}"),
    re.compile(r"AIza[0-9A-Za-z_\-]{16,}"),
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----.*?-----END (?:RSA |EC |OPENSSH )?PRIVATE KEY-----", flags=re.S),
    re.compile(r"(?i)(authorization:\s*bearer\s+)[^\s\"']+"),
    re.compile(r"(?i)(x-api-key:\s*)[^\s\"']+"),
)

SENSITIVE_FILENAMES: frozenset[str] = frozenset(
    {
        ".env",
        ".npmrc",
        ".pypirc",
        ".netrc",
        "id_rsa",
        "id_ed25519",
        "credentials.json",
        "service-account.json",
    }
)

SENSITIVE_EXTENSIONS: frozenset[str] = frozenset({".pem", ".key", ".p12", ".pfx", ".jks"})


def is_sensitive_file(relative_path: str) -> bool:
    """Return True if *relative_path* is a sensitive credential/key file."""
    low = relative_path.replace("\\", "/").lower()
    fname = low.rsplit("/", 1)[-1]
    if fname in SENSITIVE_FILENAMES or fname.startswith(".env."):
        return True
    return any(fname.endswith(ext) for ext in SENSITIVE_EXTENSIONS)


def redact_secrets(text: str) -> str:
    """Scrub known API keys, tokens, and private key blocks from retrieved context."""
    out = text
    for pat in _SECRET_PATTERNS:
        if pat.groups >= 1:
            out = pat.sub(r"\1[REDACTED_SECRET]", out)
        else:
            out = pat.sub("[REDACTED_SECRET]", out)
    return out
