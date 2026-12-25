"""Core audit logic comparing source code references with .env files."""

from __future__ import annotations

from pathlib import Path

from envguard.models import AuditReport, EnvFile, Finding, Severity
from envguard.parser import parse_env_file
from envguard.scanner import scan_directory
from envguard.secrets import looks_like_secret


def _rel(path: Path | None, root: Path) -> str | None:
    if path is None:
        return None
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def audit_project(
    root: Path,
    *,
    env_file: Path | None = None,
    example_file: Path | None = None,
    ignore_keys: set[str] | None = None,
    ignore_dirs: set[str] | None = None,
    check_unused: bool = True,
) -> AuditReport:
    """Audit a project directory and return a structured AuditReport."""
    resolved_root = root.resolve()
    env_path = env_file if env_file is not None else resolved_root / ".env"
    example_path = example_file if example_file is not None else resolved_root / ".env.example"

    has_env = env_path.is_file()
    has_example = example_path.is_file()

    env_data: EnvFile = parse_env_file(env_path) if has_env else EnvFile(path=None)
    example_data: EnvFile = parse_env_file(example_path) if has_example else EnvFile(path=None)

    code_refs, scanned_files = scan_directory(
        resolved_root,
        ignore_dirs=ignore_dirs,
        ignore_keys=ignore_keys,
    )

    findings: list[Finding] = []
    env_label = _rel(env_path, resolved_root) if has_env else None
    example_label = _rel(example_path, resolved_root) if has_example else None

    # Duplicate keys in .env and .env.example
    for key, line_no in env_data.duplicates:
        findings.append(
            Finding(
                code="DUPLICATE_KEY",
                severity=Severity.WARNING,
                key=key,
                message=f"Duplicate key '{key}' overrides an earlier definition",
                file=env_label,
                line=line_no,
            )
        )
    for key, line_no in example_data.duplicates:
        findings.append(
            Finding(
                code="DUPLICATE_KEY",
                severity=Severity.WARNING,
                key=key,
                message=f"Duplicate key '{key}' overrides an earlier definition",
                file=example_label,
                line=line_no,
            )
        )

    # Leaked secrets in .env.example
    for key, entry in sorted(example_data.entries.items()):
        reason = looks_like_secret(key, entry.value)
        if reason:
            findings.append(
                Finding(
                    code="LEAKED_SECRET",
                    severity=Severity.ERROR,
                    key=key,
                    message=f"Possible secret in {example_label} ({reason})",
                    file=example_label,
                    line=entry.line_number,
                )
            )

    # Missing keys referenced in code
    for key in sorted(code_refs.keys()):
        first_ref = code_refs[key][0]
        ref_file = _rel(first_ref.file, resolved_root)
        if has_env and key not in env_data.entries:
            findings.append(
                Finding(
                    code="MISSING_IN_ENV",
                    severity=Severity.ERROR,
                    key=key,
                    message=f"Referenced in code but missing from {env_label}",
                    file=ref_file,
                    line=first_ref.line_number,
                )
            )
        if has_example and key not in example_data.entries:
            findings.append(
                Finding(
                    code="MISSING_IN_EXAMPLE",
                    severity=Severity.ERROR,
                    key=key,
                    message=f"Referenced in code but missing from {example_label}",
                    file=ref_file,
                    line=first_ref.line_number,
                )
            )
        elif not has_env and not has_example:
            findings.append(
                Finding(
                    code="MISSING_IN_EXAMPLE",
                    severity=Severity.WARNING,
                    key=key,
                    message="Referenced in code, and neither .env nor .env.example exists",
                    file=ref_file,
                    line=first_ref.line_number,
                )
            )

    # Keys present in .env but missing in .env.example
    if has_env and has_example:
        for key in sorted(env_data.entries.keys()):
            if key not in example_data.entries and key not in code_refs:
                entry = env_data.entries[key]
                findings.append(
                    Finding(
                        code="MISSING_IN_EXAMPLE",
                        severity=Severity.WARNING,
                        key=key,
                        message=f"Defined in {env_label} but missing from {example_label}",
                        file=env_label,
                        line=entry.line_number,
                    )
                )

    # Empty values in .env
    for key, entry in sorted(env_data.entries.items()):
        if entry.value.strip() == "":
            findings.append(
                Finding(
                    code="EMPTY_VALUE",
                    severity=Severity.WARNING,
                    key=key,
                    message=f"'{key}' has an empty value in {env_label}",
                    file=env_label,
                    line=entry.line_number,
                )
            )

    # Unused keys in .env
    if check_unused and has_env:
        ignored = ignore_keys or set()
        for key, entry in sorted(env_data.entries.items()):
            if key not in code_refs and key not in ignored:
                findings.append(
                    Finding(
                        code="UNUSED_IN_ENV",
                        severity=Severity.WARNING,
                        key=key,
                        message=f"'{key}' is defined in {env_label} but not referenced in code",
                        file=env_label,
                        line=entry.line_number,
                    )
                )

    # Sort errors first, then warnings, then by file/key
    severity_order = {Severity.ERROR: 0, Severity.WARNING: 1, Severity.INFO: 2}
    findings.sort(key=lambda f: (severity_order[f.severity], f.code, f.key))

    return AuditReport(
        root=resolved_root,
        env_path=env_path if has_env else None,
        example_path=example_path if has_example else None,
        scanned_files=scanned_files,
        code_keys=code_refs,
        env_keys=sorted(env_data.entries.keys()),
        example_keys=sorted(example_data.entries.keys()),
        findings=findings,
    )
