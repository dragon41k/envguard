"""Heuristics for detecting real secrets and generating safe .env.example placeholders."""

from __future__ import annotations

import math
import re
from collections import Counter

_SENSITIVE_KEY_TOKENS = (
    "SECRET",
    "TOKEN",
    "PASSWORD",
    "PASSWD",
    "API_KEY",
    "APIKEY",
    "PRIVATE_KEY",
    "ACCESS_KEY",
    "AUTH_KEY",
    "CLIENT_SECRET",
    "WEBHOOK_SECRET",
    "SIGNING_KEY",
    "ENCRYPTION_KEY",
)

_SAFE_VALUES = frozenset(
    {
        "true",
        "false",
        "yes",
        "no",
        "on",
        "off",
        "null",
        "none",
        "localhost",
        "127.0.0.1",
        "0.0.0.0",
        "development",
        "dev",
        "production",
        "prod",
        "staging",
        "test",
    }
)

_PLACEHOLDER_RE = re.compile(
    r"^(?:"
    r"<[^>]+>|"
    r"\$\{[^}]+\}|"
    r"your[_-].*|"
    r"change[_-]?me.*|"
    r"replace[_-]?me.*|"
    r"example.*|"
    r"dummy.*|"
    r"test[_-]?.*|"
    r"fake[_-]?.*|"
    r"sample.*|"
    r"placeholder.*|"
    r"todo.*|"
    r"xxx+|"
    r"\*{3,}"
    r")$",
    re.IGNORECASE,
)

_KNOWN_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("AWS access key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b")),
    ("GitHub fine-grained token", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("Stripe live key", re.compile(r"\b(?:sk|pk|rk)_live_[A-Za-z0-9]{16,}\b")),
    ("OpenAI/Anthropic-style API key", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b")),
    ("Slack token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("PEM private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    (
        "JWT token",
        re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
    ),
)

_DB_URL_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*://[^:/\s]+:([^@/\s]+)@[^/\s]+")


def shannon_entropy(value: str) -> float:
    """Compute Shannon entropy in bits per character."""
    if not value:
        return 0.0
    counts = Counter(value)
    length = len(value)
    return -sum((c / length) * math.log2(c / length) for c in counts.values())


def is_sensitive_key(key: str) -> bool:
    """Return True if the variable name typically holds a secret."""
    upper = key.upper()
    return any(token in upper for token in _SENSITIVE_KEY_TOKENS)


def is_placeholder(value: str) -> bool:
    """Return True if a value is clearly a non-secret placeholder."""
    stripped = value.strip()
    if not stripped:
        return True
    if stripped.lower() in _SAFE_VALUES:
        return True
    if stripped.isdigit():
        return True
    return bool(_PLACEHOLDER_RE.match(stripped))


def looks_like_secret(key: str, value: str) -> str | None:
    """Return a human-readable reason if a value looks like a real secret, else None."""
    stripped = value.strip()
    if not stripped or is_placeholder(stripped):
        return None

    for reason, pattern in _KNOWN_SECRET_PATTERNS:
        if pattern.search(stripped):
            return reason

    db_match = _DB_URL_RE.match(stripped)
    if db_match:
        password = db_match.group(1)
        if not is_placeholder(password) and password.lower() not in {
            "postgres",
            "password",
            "pass",
        }:
            return "URL with embedded password"

    if is_sensitive_key(key) and len(stripped) >= 16 and shannon_entropy(stripped) >= 3.5:
        return "high-entropy value for sensitive key"

    return None


def placeholder_for(key: str, value: str, *, blank: bool = False) -> str:
    """Generate a safe value for `.env.example` from a real `.env` entry."""
    if blank:
        return ""
    if is_sensitive_key(key) or looks_like_secret(key, value):
        return f"<YOUR_{key}>"
    if _DB_URL_RE.match(value.strip()):
        return f"<YOUR_{key}>"
    return value
