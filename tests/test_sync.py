"""Tests for envguard.sync."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from envguard.sync import sync_example


class TestSync(unittest.TestCase):
    def test_preserves_comments_masks_secrets_and_appends_missing(self) -> None:
        fake_secret = "sk-" + "abcDEF1234567890xyzABC123456"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app.py").write_text(
                'import os\nos.getenv("CODE_ONLY_KEY")\n',
                encoding="utf-8",
            )
            env_file = root / ".env"
            env_file.write_text(
                f"PORT=3000\nAPI_KEY={fake_secret}\n",
                encoding="utf-8",
            )
            example_file = root / ".env.example"
            example_file.write_text(
                f"# Existing comment\nOLD_TOKEN={fake_secret}\n",
                encoding="utf-8",
            )

            result = sync_example(root, env_file=env_file, example_file=example_file, write=True)
            self.assertTrue(result.written)
            self.assertEqual(result.masked_keys, ["OLD_TOKEN"])
            self.assertEqual(result.added_keys, ["PORT", "API_KEY", "CODE_ONLY_KEY"])

            updated = example_file.read_text(encoding="utf-8")
            self.assertIn("# Existing comment", updated)
            self.assertNotIn(fake_secret, updated)
            self.assertIn("OLD_TOKEN=<YOUR_OLD_TOKEN>", updated)
            self.assertIn("PORT=3000", updated)
            self.assertIn("API_KEY=<YOUR_API_KEY>", updated)
            self.assertIn("CODE_ONLY_KEY=", updated)

    def test_dry_run_and_blank(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env_file = root / ".env"
            env_file.write_text("PORT=8080\n", encoding="utf-8")
            example_file = root / ".env.example"

            result = sync_example(
                root,
                env_file=env_file,
                example_file=example_file,
                blank=True,
                write=False,
            )
            self.assertFalse(result.written)
            self.assertFalse(example_file.exists())
            self.assertEqual(result.content, "PORT=\n")


if __name__ == "__main__":
    unittest.main()
