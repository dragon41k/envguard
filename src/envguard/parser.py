"""Parser for .env and .env.example files."""

from __future__ import annotations

import re
from pathlib import Path

from envguard.models import EnvEntry, EnvFile

_LINE_RE = re.compile(
    r"^\s*(?P<export>export\s+)?(?P<key>[A-Za-z_][A-Za-z0-9_.-]*)\s*=\s*(?P<rest>.*)$"
)

_DOUBLE_QUOTE_ESCAPES = {
    "n": "\n",
    "r": "\r",
    "t": "\t",
    '"': '"',
    "\\": "\\",
}


def _unescape_double_quoted(value: str) -> str:
    """Decode common escape sequences inside double-quoted .env values."""
    out: list[str] = []
    i = 0
    length = len(value)
    while i < length:
        ch = value[i]
        if ch == "\\" and i + 1 < length and value[i + 1] in _DOUBLE_QUOTE_ESCAPES:
            out.append(_DOUBLE_QUOTE_ESCAPES[value[i + 1]])
            i += 2
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _parse_value(rest: str) -> tuple[str, str]:
    """Parse the value portion of an assignment, returning (value, quote_char)."""
    if not rest:
        return "", ""

    first = rest[0]
    if first in {'"', "'"}:
        quote = first
        i = 1
        length = len(rest)
        while i < length:
            ch = rest[i]
            if quote == '"' and ch == "\\" and i + 1 < length:
                i += 2
                continue
            if ch == quote:
                inner = rest[1:i]
                if quote == '"':
                    return _unescape_double_quoted(inner), quote
                return inner, quote
            i += 1
        # Unclosed quote: fall back to stripping the opening quote and trailing whitespace.
        inner = rest[1:].rstrip()
        if quote == '"':
            return _unescape_double_quoted(inner), quote
        return inner, quote

    # Unquoted value: strip inline `# comment` only when preceded by whitespace.
    value = re.split(r"\s+#", rest, maxsplit=1)[0].rstrip()
    return value, ""


def parse_env_text(text: str, path: Path | None = None) -> EnvFile:
    """Parse .env file contents into an EnvFile structure."""
    raw_lines = text.splitlines()
    entries: dict[str, EnvEntry] = {}
    duplicates: list[tuple[str, int]] = []

    for line_number, raw_line in enumerate(raw_lines, start=1):
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        match = _LINE_RE.match(raw_line)
        if not match:
            continue

        has_export = bool(match.group("export"))
        key = match.group("key")
        value, quote = _parse_value(match.group("rest"))

        if key in entries:
            duplicates.append((key, line_number))

        entries[key] = EnvEntry(
            key=key,
            value=value,
            line_number=line_number,
            raw_line=raw_line,
            has_export=has_export,
            quote=quote,
        )

    return EnvFile(path=path, entries=entries, duplicates=duplicates, raw_lines=raw_lines)


def parse_env_file(path: Path) -> EnvFile:
    """Read and parse a .env file from disk."""
    text = path.read_text(encoding="utf-8", errors="replace")
    return parse_env_text(text, path=path)
