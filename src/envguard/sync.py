"""Sync .env.example safely from .env and source code references."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from envguard.models import EnvFile
from envguard.parser import parse_env_file
from envguard.scanner import scan_directory
from envguard.secrets import looks_like_secret, placeholder_for


@dataclass
class SyncResult:
    """Summary of a sync operation against .env.example."""

    added_keys: list[str]
    masked_keys: list[str]
    content: str
    written: bool


def sync_example(
    root: Path,
    *,
    env_file: Path,
    example_file: Path,
    include_code: bool = True,
    blank: bool = False,
    write: bool = True,
    ignore_keys: set[str] | None = None,
    ignore_dirs: set[str] | None = None,
) -> SyncResult:
    """Update `.env.example`, preserving comments and masking any secrets."""
    resolved_root = root.resolve()
    env_data = parse_env_file(env_file) if env_file.is_file() else EnvFile(path=None)
    example_data = parse_env_file(example_file) if example_file.is_file() else EnvFile(path=None)

    masked_keys: list[str] = []
    lines = list(example_data.raw_lines)

    # Mask any secrets currently committed in .env.example
    line_to_entry = {entry.line_number: entry for entry in example_data.entries.values()}
    for idx in range(len(lines)):
        line_no = idx + 1
        entry = line_to_entry.get(line_no)
        if entry is None:
            continue
        if looks_like_secret(entry.key, entry.value):
            safe_val = placeholder_for(entry.key, entry.value, blank=blank)
            prefix = "export " if entry.has_export else ""
            lines[idx] = f"{prefix}{entry.key}={safe_val}"
            masked_keys.append(entry.key)

    existing_keys = set(example_data.entries.keys())
    added_keys: list[str] = []
    new_lines: list[str] = []

    # Add keys missing from .env.example that exist in .env (preserving .env order)
    for key, entry in env_data.entries.items():
        if key in existing_keys:
            continue
        safe_val = placeholder_for(key, entry.value, blank=blank)
        prefix = "export " if entry.has_export else ""
        new_lines.append(f"{prefix}{key}={safe_val}")
        existing_keys.add(key)
        added_keys.append(key)

    # Optionally add keys referenced in code that aren't in .env or .env.example
    if include_code:
        code_refs, _ = scan_directory(
            resolved_root,
            ignore_dirs=ignore_dirs,
            ignore_keys=ignore_keys,
        )
        for key in sorted(code_refs.keys()):
            if key in existing_keys:
                continue
            safe_val = placeholder_for(key, "", blank=blank)
            new_lines.append(f"{key}={safe_val}")
            existing_keys.add(key)
            added_keys.append(key)

    if new_lines:
        if lines and lines[-1].strip() != "":
            lines.append("")
        if example_data.raw_lines:
            lines.append("# Added by envguard sync")
        lines.extend(new_lines)

    content = ("\n".join(lines) + "\n") if lines else ""
    written = False
    if write:
        example_file.parent.mkdir(parents=True, exist_ok=True)
        example_file.write_text(content, encoding="utf-8")
        written = True

    return SyncResult(
        added_keys=added_keys,
        masked_keys=masked_keys,
        content=content,
        written=written,
    )
