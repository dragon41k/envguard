# envguard

[![CI](https://img.shields.io/badge/CI-GitHub%20Actions-blue)](#github-actions)
[![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen)](#)
[![License: MIT](https://img.shields.io/badge/license-MIT-yellow.svg)](LICENSE)

**Zero-dependency CLI tool to audit and sync `.env` files against your codebase.**

Catch missing environment variables, dead keys, duplicates, and accidentally leaked secrets in `.env.example` — locally, in `pre-commit`, or in CI.

```text
$ envguard check
envguard audit — scanned 14 files

  ERROR LEAKED_SECRET      GITHUB_TOKEN: Possible secret in .env.example (GitHub token) (.env.example:3)
  ERROR MISSING_IN_ENV     DATABASE_URL: Referenced in code but missing from .env (src/app.py:12)
  WARN  UNUSED_IN_ENV      LEGACY_FLAG: 'LEGACY_FLAG' is defined in .env but not referenced in code (.env:8)
  WARN  EMPTY_VALUE        REDIS_URL: 'REDIS_URL' has an empty value in .env (.env:5)

Summary: 2 errors, 2 warnings
```

---

## Why `envguard`?

- **Zero runtime dependencies** — pure Python standard library (`>= 3.10`). Installs instantly on Windows, macOS, and Linux.
- **Multi-language scanning** — works out of the box on Python, JavaScript/TypeScript, Go, Rust, Shell, and Docker/Compose files.
- **Secret-leak protection** — detects real API keys (AWS, GitHub, Stripe, OpenAI/Anthropic, Slack, Google, JWT, PEM keys, DB URLs with passwords, and high-entropy sensitive keys) in `.env.example`.
- **Safe syncing** — `envguard sync` preserves your existing comments, masks leaked secrets, and appends missing keys with safe placeholders.
- **CI-ready** — deterministic exit codes (`0` / `1`), `--strict` mode, and `--json` output.

---

## Installation

```bash
pip install .
```

Or run directly with `uv` / `python`:

```bash
python -m envguard --help
```

---

## Quick Start

### 1. Audit your project

```bash
envguard check
```

Common flags:

| Flag | Description |
| --- | --- |
| `path` | Project root directory (default: `.`) |
| `--env FILE` | Custom path to `.env` |
| `--example FILE` | Custom path to `.env.example` |
| `--ignore-keys A,B` | Comma-separated variable names to ignore |
| `--ignore-dirs A,B` | Additional directory names to skip |
| `--no-unused` | Skip `UNUSED_IN_ENV` warnings |
| `--strict` | Exit with code `1` on warnings as well as errors |
| `--json` | Emit structured JSON report |
| `--no-color` | Disable ANSI colors (also respects `NO_COLOR`) |

### 2. Sync `.env.example` safely

```bash
# Preview changes without modifying disk
envguard sync --dry-run

# Update .env.example (preserves comments, masks secrets)
envguard sync

# Leave all new values blank instead of generating placeholders
envguard sync --blank

# Only sync from .env (skip scanning source code)
envguard sync --no-code
```

### 3. List all environment variable references in code

```bash
envguard scan
envguard scan --json
```

---

## Supported Languages

| Language | File Patterns | Detected Syntax |
| --- | --- | --- |
| Python | `.py` | `os.getenv(...)`, `os.environ.get(...)`, `os.environ[...]` |
| JavaScript / TypeScript | `.js`, `.jsx`, `.ts`, `.tsx`, `.mjs`, `.cjs` | `process.env.KEY`, `process.env["KEY"]`, `import.meta.env.KEY`, `Deno.env.get(...)` |
| Go | `.go` | `os.Getenv(...)`, `os.LookupEnv(...)` |
| Rust | `.rs` | `env::var(...)`, `env::var_os(...)`, `option_env!(...)` |
| Shell | `.sh`, `.bash`, `.zsh` | `${KEY}`, `${KEY:-default}` |
| Docker / Compose | `Dockerfile*`, `*compose*.yml`, `*compose*.yaml` | `${KEY}`, `${KEY:-default}` |

---

## Audit Checks

| Code | Severity | Meaning |
| --- | --- | --- |
| `LEAKED_SECRET` | `ERROR` | A value in `.env.example` looks like a real secret or credential |
| `MISSING_IN_ENV` | `ERROR` | Variable is used in source code but missing from `.env` |
| `MISSING_IN_EXAMPLE` | `ERROR` / `WARN` | Variable is used in code (or defined in `.env`) but missing from `.env.example` |
| `DUPLICATE_KEY` | `WARN` | The same key is defined more than once in `.env` or `.env.example` |
| `EMPTY_VALUE` | `WARN` | Variable is defined in `.env` with an empty value |
| `UNUSED_IN_ENV` | `WARN` | Variable is defined in `.env` but not referenced in scanned code |

---

## Integrations

### `pre-commit`

Add to your `.pre-commit-config.yaml`:

```yaml
repos:
  - repo: https://github.com/dragon41k/envguard
    rev: v0.1.0
    hooks:
      - id: envguard-check
```

### GitHub Actions

```yaml
name: envguard
on: [push, pull_request]

jobs:
  audit-env:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install git+https://github.com/dragon41k/envguard.git
      - run: envguard check --no-color
```

---

## Development

```bash
# Run tests (stdlib unittest, zero extra deps)
PYTHONPATH=src python -m unittest discover -s tests -v

# Or with dev extras (pytest + ruff)
pip install -e ".[dev]"
ruff check src tests
pytest -v
```

---

## License

[MIT](LICENSE)
