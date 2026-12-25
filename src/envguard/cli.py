"""Command-line interface for envguard."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from envguard import __version__
from envguard.analyzer import audit_project
from envguard.reporter import format_report_json, format_report_text
from envguard.scanner import scan_directory
from envguard.sync import sync_example


def _use_color(no_color_flag: bool) -> bool:
    if no_color_flag or os.environ.get("NO_COLOR"):
        return False
    return sys.stdout.isatty()


def _parse_csv(raw: str | None) -> set[str]:
    if not raw:
        return set()
    return {item.strip() for item in raw.split(",") if item.strip()}


def build_parser() -> argparse.ArgumentParser:
    """Construct the top-level argument parser."""
    parser = argparse.ArgumentParser(
        prog="envguard",
        description="Audit and sync .env files against your codebase.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"envguard {__version__}",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    # check
    check_p = subparsers.add_parser(
        "check",
        help="Audit .env and .env.example against source code references",
    )
    check_p.add_argument("path", nargs="?", default=".", help="Project root directory (default: .)")
    check_p.add_argument("--env", dest="env_file", default=None, help="Path to .env file")
    check_p.add_argument(
        "--example",
        dest="example_file",
        default=None,
        help="Path to .env.example file",
    )
    check_p.add_argument(
        "--ignore-keys",
        default="",
        help="Comma-separated list of environment variable names to ignore",
    )
    check_p.add_argument(
        "--ignore-dirs",
        default="",
        help="Comma-separated list of directory names to ignore",
    )
    check_p.add_argument(
        "--no-unused",
        action="store_true",
        help="Skip warnings for unused keys in .env",
    )
    check_p.add_argument(
        "--strict",
        action="store_true",
        help="Exit with code 1 on warnings as well as errors",
    )
    check_p.add_argument("--json", action="store_true", help="Output report as JSON")
    check_p.add_argument("--no-color", action="store_true", help="Disable colored output")

    # sync
    sync_p = subparsers.add_parser(
        "sync",
        help="Safely update .env.example from .env and code references",
    )
    sync_p.add_argument("path", nargs="?", default=".", help="Project root directory (default: .)")
    sync_p.add_argument("--env", dest="env_file", default=None, help="Path to .env file")
    sync_p.add_argument(
        "--example",
        dest="example_file",
        default=None,
        help="Path to .env.example file",
    )
    sync_p.add_argument(
        "--no-code",
        action="store_true",
        help="Only sync from .env, do not scan source code for extra keys",
    )
    sync_p.add_argument(
        "--blank",
        action="store_true",
        help="Leave values blank instead of generating placeholders",
    )
    sync_p.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the updated .env.example without writing it to disk",
    )
    sync_p.add_argument(
        "--ignore-keys",
        default="",
        help="Comma-separated list of environment variable names to ignore",
    )
    sync_p.add_argument(
        "--ignore-dirs",
        default="",
        help="Comma-separated list of directory names to ignore",
    )

    # scan
    scan_p = subparsers.add_parser(
        "scan",
        help="List all environment variable references discovered in source code",
    )
    scan_p.add_argument("path", nargs="?", default=".", help="Project root directory (default: .)")
    scan_p.add_argument(
        "--ignore-keys",
        default="",
        help="Comma-separated list of environment variable names to ignore",
    )
    scan_p.add_argument(
        "--ignore-dirs",
        default="",
        help="Comma-separated list of directory names to ignore",
    )
    scan_p.add_argument("--json", action="store_true", help="Output references as JSON")

    return parser


def _cmd_check(args: argparse.Namespace) -> int:
    root = Path(args.path).resolve()
    env_file = Path(args.env_file).resolve() if args.env_file else None
    example_file = Path(args.example_file).resolve() if args.example_file else None

    report = audit_project(
        root,
        env_file=env_file,
        example_file=example_file,
        ignore_keys=_parse_csv(args.ignore_keys),
        ignore_dirs=_parse_csv(args.ignore_dirs),
        check_unused=not args.no_unused,
    )

    if args.json:
        print(format_report_json(report))
    else:
        print(format_report_text(report, color=_use_color(args.no_color)))

    if report.has_errors or (args.strict and report.warnings):
        return 1
    return 0


def _cmd_sync(args: argparse.Namespace) -> int:
    root = Path(args.path).resolve()
    env_file = Path(args.env_file).resolve() if args.env_file else root / ".env"
    example_file = Path(args.example_file).resolve() if args.example_file else root / ".env.example"

    result = sync_example(
        root,
        env_file=env_file,
        example_file=example_file,
        include_code=not args.no_code,
        blank=args.blank,
        write=not args.dry_run,
        ignore_keys=_parse_csv(args.ignore_keys),
        ignore_dirs=_parse_csv(args.ignore_dirs),
    )

    if args.dry_run:
        print(result.content, end="")
        return 0

    if not result.added_keys and not result.masked_keys:
        print(f"{example_file.name} is already up to date.")
        return 0

    if result.masked_keys:
        print(f"Masked {len(result.masked_keys)} secret(s): {', '.join(result.masked_keys)}")
    if result.added_keys:
        print(f"Added {len(result.added_keys)} key(s): {', '.join(result.added_keys)}")
    print(f"Updated {example_file.name}.")
    return 0


def _cmd_scan(args: argparse.Namespace) -> int:
    root = Path(args.path).resolve()
    refs, scanned_files = scan_directory(
        root,
        ignore_dirs=_parse_csv(args.ignore_dirs),
        ignore_keys=_parse_csv(args.ignore_keys),
    )

    if args.json:
        payload = {
            "root": root.as_posix(),
            "scanned_files": scanned_files,
            "keys": {
                key: [
                    {
                        "file": r.file.resolve().relative_to(root).as_posix(),
                        "line": r.line_number,
                        "language": r.language,
                    }
                    for r in items
                ]
                for key, items in sorted(refs.items())
            },
        }
        print(json.dumps(payload, indent=2))
        return 0

    print(f"Scanned {scanned_files} file(s), found {len(refs)} environment variable(s):")
    for key in sorted(refs.keys()):
        locations = ", ".join(
            f"{r.file.resolve().relative_to(root).as_posix()}:{r.line_number}"
            for r in refs[key][:3]
        )
        extra = len(refs[key]) - 3
        suffix = f" (+{extra} more)" if extra > 0 else ""
        print(f"  {key}  ({locations}{suffix})")
    return 0


def main(argv: list[str] | None = None) -> int:
    """Entry point for the envguard CLI."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "check":
        return _cmd_check(args)
    if args.command == "sync":
        return _cmd_sync(args)
    if args.command == "scan":
        return _cmd_scan(args)
    return 2
