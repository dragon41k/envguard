"""Tests for envguard.parser."""

from __future__ import annotations

import unittest

from envguard.parser import parse_env_text


class TestParser(unittest.TestCase):
    def test_comments_blank_lines_and_basic_pairs(self) -> None:
        text = """
        # Database settings
        DB_HOST=localhost
        DB_PORT = 5432

        # Feature flags
        DEBUG=true
        """
        env = parse_env_text(text)
        self.assertEqual(set(env.entries.keys()), {"DB_HOST", "DB_PORT", "DEBUG"})
        self.assertEqual(env.entries["DB_HOST"].value, "localhost")
        self.assertEqual(env.entries["DB_PORT"].value, "5432")
        self.assertEqual(env.entries["DEBUG"].value, "true")
        self.assertEqual(env.duplicates, [])

    def test_export_prefix_and_quotes(self) -> None:
        text = (
            'export API_URL="https://api.example.com"\n'
            "SINGLE='hello # not a comment'\n"
            'ESCAPED="line1\\nline2\\"quoted\\""\n'
        )
        env = parse_env_text(text)
        self.assertTrue(env.entries["API_URL"].has_export)
        self.assertEqual(env.entries["API_URL"].value, "https://api.example.com")
        self.assertEqual(env.entries["API_URL"].quote, '"')
        self.assertEqual(env.entries["SINGLE"].value, "hello # not a comment")
        self.assertEqual(env.entries["SINGLE"].quote, "'")
        self.assertEqual(env.entries["ESCAPED"].value, 'line1\nline2"quoted"')

    def test_inline_comment_stripping(self) -> None:
        text = "PORT=8080 # HTTP port\nURL=https://example.com#section\n"
        env = parse_env_text(text)
        self.assertEqual(env.entries["PORT"].value, "8080")
        self.assertEqual(env.entries["URL"].value, "https://example.com#section")

    def test_duplicates_and_invalid_lines(self) -> None:
        text = "INVALID LINE\nFOO=1\nBAR=\nFOO=2\n"
        env = parse_env_text(text)
        self.assertEqual(env.entries["FOO"].value, "2")
        self.assertEqual(env.entries["BAR"].value, "")
        self.assertEqual(env.duplicates, [("FOO", 4)])


if __name__ == "__main__":
    unittest.main()
