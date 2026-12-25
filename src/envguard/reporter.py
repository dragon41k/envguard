"""Terminal and JSON formatters for envguard reports."""

from __future__ import annotations

import json

from envguard.models import AuditReport, Severity

_RESET = "\033[0m"
_BOLD = "\033[1m"
_DIM = "\033[2m"
_RED = "\033[31m"
_GREEN = "\033[32m"
_YELLOW = "\033[33m"
_CYAN = "\033[36m"


def _paint(text: str, code: str, color: bool) -> str:
    if not color:
        return text
    return f"{code}{text}{_RESET}"


def format_report_text(report: AuditReport, *, color: bool = True) -> str:
    """Format an AuditReport as readable terminal output."""
    lines: list[str] = []

    header = _paint("envguard audit", _BOLD + _CYAN, color)
    lines.append(f"{header} — scanned {report.scanned_files} files")
    lines.append("")

    if not report.findings:
        ok = _paint("✔ All clear!", _BOLD + _GREEN, color)
        lines.append(
            f"{ok} {len(report.code_keys)} code keys checked, "
            f"{len(report.env_keys)} in .env, {len(report.example_keys)} in .env.example."
        )
        return "\n".join(lines)

    for finding in report.findings:
        if finding.severity == Severity.ERROR:
            badge = _paint("ERROR", _BOLD + _RED, color)
        elif finding.severity == Severity.WARNING:
            badge = _paint("WARN ", _BOLD + _YELLOW, color)
        else:
            badge = _paint("INFO ", _CYAN, color)

        location = ""
        if finding.file:
            location = finding.file if finding.line is None else f"{finding.file}:{finding.line}"
            location = f" {_paint(f'({location})', _DIM, color)}"

        code_label = _paint(finding.code, _DIM, color)
        lines.append(f"  {badge} {code_label}  {finding.key}: {finding.message}{location}")

    lines.append("")
    err_count = len(report.errors)
    warn_count = len(report.warnings)
    err_text = _paint(
        f"{err_count} error{'s' if err_count != 1 else ''}",
        _RED if err_count else _GREEN,
        color,
    )
    warn_text = _paint(
        f"{warn_count} warning{'s' if warn_count != 1 else ''}",
        _YELLOW if warn_count else _GREEN,
        color,
    )
    lines.append(f"Summary: {err_text}, {warn_text}")
    return "\n".join(lines)


def format_report_json(report: AuditReport) -> str:
    """Format an AuditReport as pretty-printed JSON."""
    return json.dumps(report.to_dict(), indent=2)
