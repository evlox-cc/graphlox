"""Polyglot Repository Discovery respecting .gitignore, symlinks, size limits & monorepos."""

from __future__ import annotations

import fnmatch
import hashlib
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from graphlox.product.security import is_sensitive_file

DEFAULT_EXCLUDED_DIRS: frozenset[str] = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        ".graphlox",
        "node_modules",
        ".venv",
        "venv",
        "__pycache__",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
        "dist",
        "build",
        "target",
        "out",
        "coverage",
        ".next",
        ".nuxt",
        "vendor",
        ".tox",
        "eggs",
        ".eggs",
    }
)

EXTENSION_TO_LANGUAGE: dict[str, str] = {
    ".py": "python",
    ".pyi": "python",
    ".js": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".mts": "typescript",
    ".cts": "typescript",
    ".tsx": "tsx",
    ".java": "java",
    ".go": "go",
    ".rs": "rust",
    ".c": "c",
    ".h": "c",
    ".cc": "cpp",
    ".cpp": "cpp",
    ".cxx": "cpp",
    ".hpp": "cpp",
    ".hh": "cpp",
    ".cs": "csharp",
    ".php": "php",
    ".rb": "ruby",
    ".kt": "kotlin",
    ".kts": "kotlin",
    ".swift": "swift",
}

MANIFEST_FILENAMES: dict[str, str] = {
    "pyproject.toml": "python_pyproject",
    "requirements.txt": "python_requirements",
    "setup.py": "python_setup",
    "package.json": "js_package",
    "tsconfig.json": "ts_config",
    "go.mod": "go_mod",
    "Cargo.toml": "rust_cargo",
    "pom.xml": "java_maven",
    "build.gradle": "java_gradle",
    "build.gradle.kts": "java_gradle",
    "composer.json": "php_composer",
}

_SHEBANG_MAP: dict[str, str] = {
    "python": "python",
    "python3": "python",
    "node": "javascript",
    "ruby": "ruby",
    "php": "php",
}


def is_polyglot_test_path(relative_path: str) -> bool:
    """Detect test files across Python, JS/TS, Go, Rust, Java, C#, PHP, Ruby, Kotlin, Swift."""
    low = relative_path.replace("\\", "/").lower()
    parts = low.split("/")
    fname = parts[-1] if parts else low
    if any(p in ("tests", "test", "__tests__", "spec", "specs") for p in parts[:-1]):
        return True
    return (
        fname.startswith("test_")
        or fname.endswith(("_test.py", "_test.go", "_spec.rb", "test.java", "tests.cs", "test.kt", "tests.swift"))
        or ".test." in fname
        or ".spec." in fname
        or fname == "conftest.py"
    )


def _detect_shebang_language(head: bytes) -> str | None:
    if not head.startswith(b"#!"):
        return None
    first_line = head.splitlines()[0].decode("utf-8", errors="ignore").lower()
    for token, lang in _SHEBANG_MAP.items():
        if re.search(rf"\b{re.escape(token)}\b", first_line):
            return lang
    return None


def _load_gitignore_patterns(repo_root: Path) -> list[str]:
    gi = repo_root / ".gitignore"
    if not gi.is_file():
        return []
    patterns: list[str] = []
    for raw in gi.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("!"):
            continue
        patterns.append(line.rstrip("/"))
    return patterns


def _matches_gitignore(rel_path: str, patterns: list[str]) -> bool:
    parts = rel_path.split("/")
    for pat in patterns:
        if "/" in pat:
            clean = pat.lstrip("/")
            if fnmatch.fnmatch(rel_path, clean) or rel_path.startswith(clean + "/"):
                return True
        else:
            if any(fnmatch.fnmatch(p, pat) for p in parts):
                return True
    return False


@dataclass(frozen=True, slots=True)
class DiscoveredFile:
    """One verified, repository-contained source file."""

    relative_path: str
    language: str
    size_bytes: int
    sha256: str
    is_test: bool
    package_root: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "relative_path": self.relative_path,
            "language": self.language,
            "size_bytes": self.size_bytes,
            "sha256": self.sha256,
            "is_test": self.is_test,
            "package_root": self.package_root,
        }


@dataclass(frozen=True, slots=True)
class ProjectManifest:
    """Detected package/workspace manifest file (monorepo-aware)."""

    kind: str
    relative_path: str
    package_root: str
    package_name: str | None = None
    dependencies: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "relative_path": self.relative_path,
            "package_root": self.package_root,
            "package_name": self.package_name,
            "dependencies": list(self.dependencies),
        }


@dataclass(frozen=True, slots=True)
class RepoDiscoveryResult:
    """Complete deterministic repository discovery snapshot."""

    repo_root: str
    files: tuple[DiscoveredFile, ...]
    manifests: tuple[ProjectManifest, ...]
    languages: dict[str, int]
    skipped_count: int
    errors: tuple[tuple[str, str], ...]


def _parse_manifest_summary(kind: str, rel_path: str, path: Path) -> ProjectManifest:
    pkg_root = rel_path.rsplit("/", 1)[0] if "/" in rel_path else "."
    name: str | None = None
    deps: list[str] = []
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
        if kind == "js_package":
            data = json.loads(text)
            if isinstance(data, dict):
                name = str(data["name"]) if data.get("name") else None
                for sec in ("dependencies", "devDependencies", "peerDependencies"):
                    if isinstance(data.get(sec), dict):
                        deps.extend(str(k) for k in data[sec].keys())
        elif kind == "python_pyproject":
            m = re.search(r'(?m)^\s*name\s*=\s*"([^"]+)"', text)
            if m:
                name = m.group(1)
        elif kind == "go_mod":
            m = re.search(r"(?m)^module\s+(\S+)", text)
            if m:
                name = m.group(1)
        elif kind == "rust_cargo":
            m = re.search(r'(?m)^\s*name\s*=\s*"([^"]+)"', text)
            if m:
                name = m.group(1)
        elif kind == "php_composer":
            data = json.loads(text)
            if isinstance(data, dict):
                name = str(data["name"]) if data.get("name") else None
                if isinstance(data.get("require"), dict):
                    deps.extend(str(k) for k in data["require"].keys())
    except Exception:
        pass
    return ProjectManifest(
        kind=kind,
        relative_path=rel_path,
        package_root=pkg_root,
        package_name=name,
        dependencies=tuple(sorted(set(deps))),
    )


class RepoDiscovery:
    """Safe, deterministic, polyglot repository scanner."""

    def __init__(
        self,
        *,
        max_file_size_bytes: int = 1_048_576,
        respect_gitignore: bool = True,
        extra_excluded_dirs: tuple[str, ...] = (),
        extra_excluded_globs: tuple[str, ...] = (),
    ) -> None:
        self._max_size = max_file_size_bytes
        self._respect_gitignore = respect_gitignore
        self._excluded_dirs = DEFAULT_EXCLUDED_DIRS | frozenset(extra_excluded_dirs)
        self._extra_globs = list(extra_excluded_globs)

    def discover(self, repo_root: Path | str) -> RepoDiscoveryResult:
        root = Path(repo_root).resolve()
        gi_patterns = _load_gitignore_patterns(root) if self._respect_gitignore else []
        all_globs = [*gi_patterns, *self._extra_globs]

        raw_files: list[tuple[str, Path, str, int, str]] = []
        manifests: list[ProjectManifest] = []
        errors: list[tuple[str, str]] = []
        skipped = 0

        for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
            cur_dir = Path(dirpath)
            rel_dir = cur_dir.relative_to(root).as_posix()
            # Filter excluded and gitignored directories in-place
            kept_dirs: list[str] = []
            for d in sorted(dirnames):
                if d in self._excluded_dirs:
                    skipped += 1
                    continue
                d_rel = d if rel_dir == "." else f"{rel_dir}/{d}"
                if all_globs and _matches_gitignore(d_rel, all_globs):
                    skipped += 1
                    continue
                cand_d = cur_dir / d
                if cand_d.is_symlink():
                    try:
                        resolved_d = cand_d.resolve(strict=True)
                        resolved_d.relative_to(root)
                    except (OSError, ValueError):
                        skipped += 1
                        continue
                kept_dirs.append(d)
            dirnames[:] = kept_dirs

            for fname in sorted(filenames):
                fpath = cur_dir / fname
                rel = fname if rel_dir == "." else f"{rel_dir}/{fname}"
                if all_globs and _matches_gitignore(rel, all_globs):
                    skipped += 1
                    continue
                if is_sensitive_file(rel):
                    skipped += 1
                    continue
                # Safe symlink check: never escape repository root
                if fpath.is_symlink():
                    try:
                        resolved_f = fpath.resolve(strict=True)
                        resolved_f.relative_to(root)
                    except (OSError, ValueError):
                        skipped += 1
                        continue
                try:
                    st = fpath.stat()
                except OSError as exc:
                    errors.append((rel, f"stat error: {exc}"))
                    continue

                # Detect project manifests
                if fname in MANIFEST_FILENAMES:
                    manifests.append(_parse_manifest_summary(MANIFEST_FILENAMES[fname], rel, fpath))
                elif fname.endswith((".csproj", ".sln")):
                    manifests.append(_parse_manifest_summary("dotnet_project", rel, fpath))

                if st.st_size > self._max_size:
                    skipped += 1
                    continue

                ext = fpath.suffix.lower()
                lang = EXTENSION_TO_LANGUAGE.get(ext)
                try:
                    data = fpath.read_bytes()
                except OSError as exc:
                    errors.append((rel, f"read error: {exc}"))
                    continue

                if b"\x00" in data[:4096]:
                    skipped += 1
                    continue

                if lang is None:
                    lang = _detect_shebang_language(data[:256])
                if lang is None:
                    continue

                digest = hashlib.sha256(data).hexdigest()
                raw_files.append((rel, fpath, lang, len(data), digest))

        # Assign each discovered file to its deepest enclosing manifest package_root
        pkg_roots = sorted({m.package_root for m in manifests}, key=lambda p: (-len(p), p))

        def _enclosing_pkg(rel_path: str) -> str:
            for pr in pkg_roots:
                if pr == ".":
                    return "."
                if rel_path.startswith(pr + "/"):
                    return pr
            return "."

        discovered: list[DiscoveredFile] = []
        lang_counts: dict[str, int] = {}
        for rel, _, lang, sz, digest in raw_files:
            lang_counts[lang] = lang_counts.get(lang, 0) + 1
            discovered.append(
                DiscoveredFile(
                    relative_path=rel,
                    language=lang,
                    size_bytes=sz,
                    sha256=digest,
                    is_test=is_polyglot_test_path(rel),
                    package_root=_enclosing_pkg(rel),
                )
            )

        return RepoDiscoveryResult(
            repo_root=str(root),
            files=tuple(discovered),
            manifests=tuple(manifests),
            languages=dict(sorted(lang_counts.items())),
            skipped_count=skipped,
            errors=tuple(errors),
        )
