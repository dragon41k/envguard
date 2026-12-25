"""Tests for envguard.scanner."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from envguard.scanner import scan_directory


class TestScanner(unittest.TestCase):
    def test_multi_language_scan_and_ignores(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "app.py").write_text(
                'import os\nDB = os.getenv("DATABASE_URL")\n'
                'KEY = os.environ["SECRET_KEY"]\n'
                'H = os.environ.get("HOME")\n'
                'T = os.environ.get("APP_TIMEOUT", "30")\n',
                encoding="utf-8",
            )
            (root / "web.ts").write_text(
                "const a = process.env.NEXT_PUBLIC_API;\n"
                'const b = process.env["STRIPE_KEY"];\n'
                "const c = import.meta.env.VITE_MODE;\n"
                'const d = Deno.env.get("DENO_TOKEN");\n',
                encoding="utf-8",
            )
            (root / "main.go").write_text(
                'package main\nvar x = os.Getenv("GO_PORT")\nvar y, _ = os.LookupEnv("GO_ENV")\n',
                encoding="utf-8",
            )
            (root / "lib.rs").write_text(
                'let a = env::var("RUST_LOG");\n'
                'let b = env::var_os("RUST_PATH");\n'
                'let c = option_env!("RUST_FLAG");\n',
                encoding="utf-8",
            )
            (root / "run.sh").write_text(
                'echo "${SHELL_VAR:-default}"\necho "${PLAIN_SHELL}"\n',
                encoding="utf-8",
            )
            (root / "docker-compose.yml").write_text(
                'services:\n  app:\n    image: "myimg:${IMAGE_TAG:-latest}"\n',
                encoding="utf-8",
            )
            # Ignored directory
            ignored = root / "node_modules" / "pkg"
            ignored.mkdir(parents=True)
            (ignored / "index.js").write_text("process.env.IGNORED_NM;\n", encoding="utf-8")

            refs, count = scan_directory(root)
            self.assertEqual(count, 6)
            expected = {
                "DATABASE_URL",
                "SECRET_KEY",
                "APP_TIMEOUT",
                "NEXT_PUBLIC_API",
                "STRIPE_KEY",
                "VITE_MODE",
                "DENO_TOKEN",
                "GO_PORT",
                "GO_ENV",
                "RUST_LOG",
                "RUST_PATH",
                "RUST_FLAG",
                "SHELL_VAR",
                "PLAIN_SHELL",
                "IMAGE_TAG",
            }
            self.assertEqual(set(refs.keys()), expected)
            self.assertNotIn("HOME", refs)
            self.assertNotIn("IGNORED_NM", refs)


if __name__ == "__main__":
    unittest.main()
