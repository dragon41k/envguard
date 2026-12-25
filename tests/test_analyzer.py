"""Tests for envguard.analyzer."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from envguard.analyzer import audit_project


class TestAnalyzer(unittest.TestCase):
    def test_clean_project_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app.py").write_text(
                'import os\nDB = os.getenv("DATABASE_URL")\nPORT = os.getenv("PORT")\n',
                encoding="utf-8",
            )
            (root / ".env").write_text(
                "DATABASE_URL=postgres://user:password@localhost/db\nPORT=8000\n",
                encoding="utf-8",
            )
            (root / ".env.example").write_text(
                "DATABASE_URL=<YOUR_DATABASE_URL>\nPORT=8000\n",
                encoding="utf-8",
            )

            report = audit_project(root)
            self.assertEqual(report.findings, [])
            self.assertFalse(report.has_errors)

    def test_detects_missing_unused_empty_duplicate_and_leaked_secret(self) -> None:
        fake_gh = "ghp_" + "Z9y8X7w6V5u4T3s2R1q0P9o8N7m6L5k4J3i2"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app.py").write_text(
                'import os\nos.getenv("MISSING_KEY")\nos.getenv("EMPTY_KEY")\n',
                encoding="utf-8",
            )
            (root / ".env").write_text(
                "EMPTY_KEY=\nUNUSED_KEY=hello\nUNUSED_KEY=world\n",
                encoding="utf-8",
            )
            (root / ".env.example").write_text(
                f"GITHUB_TOKEN={fake_gh}\n",
                encoding="utf-8",
            )

            report = audit_project(root)
            codes = {f.code for f in report.findings}
            self.assertTrue(report.has_errors)
            self.assertIn("LEAKED_SECRET", codes)
            self.assertIn("MISSING_IN_ENV", codes)
            self.assertIn("MISSING_IN_EXAMPLE", codes)
            self.assertIn("EMPTY_VALUE", codes)
            self.assertIn("UNUSED_IN_ENV", codes)
            self.assertIn("DUPLICATE_KEY", codes)


if __name__ == "__main__":
    unittest.main()
