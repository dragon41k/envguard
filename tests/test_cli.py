"""End-to-end tests for envguard.cli."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from envguard.cli import main


class TestCLI(unittest.TestCase):
    def test_check_json_and_exit_codes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app.py").write_text('import os\nos.getenv("DB_URL")\n', encoding="utf-8")
            (root / ".env").write_text("UNUSED=1\n", encoding="utf-8")
            (root / ".env.example").write_text("DB_URL=<YOUR_DB_URL>\n", encoding="utf-8")

            buf = io.StringIO()
            with redirect_stdout(buf):
                code = main(["check", str(root), "--json"])
            self.assertEqual(code, 1)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["summary"]["errors"], 1)
            self.assertEqual(payload["summary"]["warnings"], 2)
            self.assertEqual(
                {f["code"] for f in payload["findings"]},
                {"MISSING_IN_ENV", "MISSING_IN_EXAMPLE", "UNUSED_IN_ENV"},
            )

            # Fix missing key, only warning remains
            (root / ".env").write_text(
                "DB_URL=postgres://localhost/db\nUNUSED=1\n",
                encoding="utf-8",
            )
            buf2 = io.StringIO()
            with redirect_stdout(buf2):
                code_warn = main(["check", str(root), "--no-color"])
            self.assertEqual(code_warn, 0)

            buf3 = io.StringIO()
            with redirect_stdout(buf3):
                code_strict = main(["check", str(root), "--strict", "--no-color"])
            self.assertEqual(code_strict, 1)

    def test_sync_and_scan_commands(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "main.py").write_text(
                'import os\nos.getenv("SERVICE_PORT")\n',
                encoding="utf-8",
            )
            (root / ".env").write_text("SERVICE_PORT=9000\n", encoding="utf-8")

            buf_scan = io.StringIO()
            with redirect_stdout(buf_scan):
                code_scan = main(["scan", str(root), "--json"])
            self.assertEqual(code_scan, 0)
            scan_data = json.loads(buf_scan.getvalue())
            self.assertIn("SERVICE_PORT", scan_data["keys"])

            buf_dry = io.StringIO()
            with redirect_stdout(buf_dry):
                code_dry = main(["sync", str(root), "--dry-run"])
            self.assertEqual(code_dry, 0)
            self.assertIn("SERVICE_PORT=9000", buf_dry.getvalue())
            self.assertFalse((root / ".env.example").exists())

            buf_sync = io.StringIO()
            with redirect_stdout(buf_sync):
                code_sync = main(["sync", str(root)])
            self.assertEqual(code_sync, 0)
            self.assertTrue((root / ".env.example").exists())
            self.assertIn("SERVICE_PORT=9000", (root / ".env.example").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
