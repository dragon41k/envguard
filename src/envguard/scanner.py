"""Multi-language source code scanner for environment variable references."""

from __future__ import annotations

import os
import re
from pathlib import Path

from envguard.models import CodeReference

MAX_FILE_BYTES = 1_048_576  # 1 MiB

DEFAULT_IGNORE_DIRS: frozenset[str] = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        "node_modules",
        ".venv",
        "venv",
        "env",
        "__pycache__",
        "dist",
        "build",
        "target",
        "out",
        ".next",
        ".nuxt",
        ".svelte-kit",
        ".pytest_cache",
        ".ruff_cache",
        ".mypy_cache",
        "coverage",
        "htmlcov",
        ".tox",
        ".nox",
        ".idea",
        ".vscode",
        ".terraform",
        "vendor",
    }
)

DEFAULT_IGNORE_KEYS: frozenset[str] = frozenset(
    {
        "PATH",
        "HOME",
        "USER",
        "USERNAME",
        "SHELL",
        "PWD",
        "OLDPWD",
        "TMPDIR",
        "TEMP",
        "TMP",
        "TERM",
        "LANG",
        "LC_ALL",
        "LC_CTYPE",
        "CI",
        "GITHUB_ACTIONS",
        "NODE_ENV",
        "PYTHONPATH",
        "VIRTUAL_ENV",
        "NO_COLOR",
        "FORCE_COLOR",
        "TZ",
        "HOSTNAME",
        "COLORTERM",
        "HOMEPATH",
        "USERPROFILE",
    }
)

_ENV_KEY = r"([A-Z][A-Z0-9_]*)"

_LANGUAGE_PATTERNS: dict[str, tuple[re.Pattern[str], ...]] = {
    "python": (
        re.compile(rf"""\bos\.getenv\(\s*['"]{ _ENV_KEY }['"]"""),
        re.compile(rf"""\bos\.environ\.get\(\s*['"]{ _ENV_KEY }['"]"""),
        re.compile(rf"""\bos\.environ\[\s*['"]{ _ENV_KEY }['"]\s*\]"""),
    ),
    "javascript": (
        re.compile(rf"""\bprocess\.env\.{ _ENV_KEY }\b"""),
        re.compile(rf"""\bprocess\.env\[\s*['"`]{ _ENV_KEY }['"`]\s*\]"""),
        re.compile(rf"""\bimport\.meta\.env\.{ _ENV_KEY }\b"""),
        re.compile(rf"""\bDeno\.env\.get\(\s*['"`]{ _ENV_KEY }['"`]"""),
    ),
    "go": (
        re.compile(rf"""\bos\.Getenv\(\s*"{ _ENV_KEY }"\s*\)"""),
        re.compile(rf"""\bos\.LookupEnv\(\s*"{ _ENV_KEY }"\s*\)"""),
    ),
    "rust": (
        re.compile(rf"""\benv::var\(\s*"{ _ENV_KEY }"\s*\)"""),
        re.compile(rf"""\benv::var_os\(\s*"{ _ENV_KEY }"\s*\)"""),
        re.compile(rf"""\boption_env!\(\s*"{ _ENV_KEY }"\s*\)"""),
    ),
    "shell": (
        re.compile(rf"""\$\{{{ _ENV_KEY }(?:[:\-+?=#%]|}})"""),
    ),
    "docker": (
        re.compile(rf"""\$\{{{ _ENV_KEY }(?:[:\-+?=#%]|}})"""),
    ),
}

_EXT_TO_LANGUAGE: dict[str, str] = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "javascript",
    ".tsx": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".go": "go",
    ".rs": "rust",
    ".sh": "shell",
    ".bash": "shell",
    ".zsh": "shell",
}


def detect_language(path: Path) -> str | None:
    """Return the scanner language name for a file path, or None if unsupported."""
    name_lower = path.name.lower()
    if name_lower == "dockerfile" or name_lower.startswith("dockerfile."):
        return "docker"
    if "compose" in name_lower and name_lower.endswith((".yml", ".yaml")):
        return "docker"
    return _EXT_TO_LANGUAGE.get(path.suffix.lower())


def scan_text(text: str, language: str, file_path: Path) -> list[CodeReference]:
    """Extract environment variable references from source text for a language."""
    patterns = _LANGUAGE_PATTERNS.get(language)
    if not patterns:
        return []

    refs: list[CodeReference] = []
    seen_on_line: set[tuple[int, str]] = set()
    for line_number, line in enumerate(text.splitlines(), start=1):
        for pattern in patterns:
            for match in pattern.finditer(line):
                key = match.group(1)
                marker = (line_number, key)
                if marker in seen_on_line:
                    continue
                seen_on_line.add(marker)
                refs.append(
                    CodeReference(
                        key=key,
                        file=file_path,
                        line_number=line_number,
                        language=language,
                    )
                )
    return refs


def scan_directory(
    root: Path,
    *,
    ignore_dirs: set[str] | None = None,
    ignore_keys: set[str] | None = None,
) -> tuple[dict[str, list[CodeReference]], int]:
    """Recursively scan a directory for environment variable references.

    Returns a mapping of ``{KEY: [CodeReference, ...]}`` and the number of files scanned.
    """
    effective_ignore_dirs = set(DEFAULT_IGNORE_DIRS)
    if ignore_dirs:
        effective_ignore_dirs.update(ignore_dirs)

    effective_ignore_keys = set(DEFAULT_IGNORE_KEYS)
    if ignore_keys:
        effective_ignore_keys.update(ignore_keys)

    references: dict[str, list[CodeReference]] = {}
    scanned_files = 0

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in effective_ignore_dirs)
        for filename in sorted(filenames):
            file_path = Path(dirpath) / filename
            language = detect_language(file_path)
            if not language:
                continue

            try:
                if file_path.stat().st_size > MAX_FILE_BYTES:
                    continue
                text = file_path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue

            scanned_files += 1
            for ref in scan_text(text, language, file_path):
                if ref.key in effective_ignore_keys:
                    continue
                references.setdefault(ref.key, []).append(ref)

    return references, scanned_files
