"""Data models shared across envguard modules."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any


class Severity(str, Enum):
    """Severity level for an audit finding."""

    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


@dataclass(frozen=True)
class EnvEntry:
    """A single key/value assignment parsed from a .env file."""

    key: str
    value: str
    line_number: int
    raw_line: str
    has_export: bool = False
    quote: str = ""


@dataclass
class EnvFile:
    """Parsed representation of a .env or .env.example file."""

    path: Path | None
    entries: dict[str, EnvEntry] = field(default_factory=dict)
    duplicates: list[tuple[str, int]] = field(default_factory=list)
    raw_lines: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class CodeReference:
    """A reference to an environment variable discovered in source code."""

    key: str
    file: Path
    line_number: int
    language: str


@dataclass(frozen=True)
class Finding:
    """A single issue discovered during an audit."""

    code: str
    severity: Severity
    key: str
    message: str
    file: str | None = None
    line: int | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize the finding to a JSON-friendly dictionary."""
        return {
            "code": self.code,
            "severity": self.severity.value,
            "key": self.key,
            "message": self.message,
            "file": self.file,
            "line": self.line,
        }


@dataclass
class AuditReport:
    """Aggregated result of auditing a project directory."""

    root: Path
    env_path: Path | None
    example_path: Path | None
    scanned_files: int
    code_keys: dict[str, list[CodeReference]]
    env_keys: list[str]
    example_keys: list[str]
    findings: list[Finding]

    @property
    def errors(self) -> list[Finding]:
        return [f for f in self.findings if f.severity == Severity.ERROR]

    @property
    def warnings(self) -> list[Finding]:
        return [f for f in self.findings if f.severity == Severity.WARNING]

    @property
    def has_errors(self) -> bool:
        return bool(self.errors)

    def to_dict(self) -> dict[str, Any]:
        """Serialize the report to a JSON-friendly dictionary."""
        return {
            "root": self.root.as_posix(),
            "env_file": self.env_path.as_posix() if self.env_path else None,
            "example_file": self.example_path.as_posix() if self.example_path else None,
            "scanned_files": self.scanned_files,
            "code_keys": sorted(self.code_keys.keys()),
            "env_keys": self.env_keys,
            "example_keys": self.example_keys,
            "summary": {
                "errors": len(self.errors),
                "warnings": len(self.warnings),
                "total": len(self.findings),
            },
            "findings": [f.to_dict() for f in self.findings],
        }
