"""Tests for envguard.secrets."""

from __future__ import annotations

import unittest

from envguard.secrets import looks_like_secret, placeholder_for


class TestSecrets(unittest.TestCase):
    def test_placeholders_are_not_flagged(self) -> None:
        safe_cases = [
            ("API_KEY", ""),
            ("API_KEY", "<YOUR_API_KEY>"),
            ("API_KEY", "your_api_key_here"),
            ("SECRET_KEY", "CHANGE_ME"),
            ("TOKEN", "example_token_value"),
            ("DEBUG", "false"),
            ("PORT", "8080"),
            ("HOST", "localhost"),
            ("PASSWORD", "xxxxxxxxxx"),
            ("DATABASE_URL", "postgres://user:password@localhost:5432/app"),
        ]
        for key, value in safe_cases:
            with self.subTest(key=key, value=value):
                self.assertIsNone(looks_like_secret(key, value))

    def test_known_secret_formats_are_flagged(self) -> None:
        # Constructed via concatenation so static scanners do not flag test fixtures.
        cases = [
            ("AWS_ACCESS_KEY_ID", "AKIA" + "IOSFODNN7EXAMPLE"),
            ("GITHUB_TOKEN", "ghp_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8"),
            ("OPENAI_API_KEY", "sk-" + "abcDEF1234567890xyzABC123456"),
            ("STRIPE_KEY", "sk_" + "live_" + "1234567890abcdef1234"),
            ("SLACK_TOKEN", "xoxb-" + "1234567890-abcdef"),
            ("GOOGLE_API_KEY", "AIza" + "SyA1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q"),
            ("PRIVATE_KEY", "-----BEGIN " + "RSA PRIVATE KEY-----"),
            (
                "JWT",
                "eyJhbGciOiJIUzI1NiJ9"
                ".eyJzdWIiOiIxMjM0NTY3ODkwIn0"
                ".SflKxwRJSMeKKF2QT4fwp",
            ),
            ("DATABASE_URL", "postgresql://admin:" + "S3cur3Pr0dPass!9" + "@db.prod.internal/app"),
            ("CUSTOM_SECRET", "z9!K2m@P8q#R5t$V1w%X4y&B7n"),
        ]
        for key, value in cases:
            with self.subTest(key=key):
                self.assertIsNotNone(looks_like_secret(key, value))

    def test_placeholder_for(self) -> None:
        self.assertEqual(placeholder_for("PORT", "8000"), "8000")
        self.assertEqual(placeholder_for("DEBUG", "false"), "false")
        self.assertEqual(placeholder_for("API_KEY", "real-secret-value"), "<YOUR_API_KEY>")
        self.assertEqual(
            placeholder_for("DATABASE_URL", "postgres://u:" + "p@ssw0rd99" + "@host/db"),
            "<YOUR_DATABASE_URL>",
        )
        self.assertEqual(placeholder_for("PORT", "8000", blank=True), "")


if __name__ == "__main__":
    unittest.main()
