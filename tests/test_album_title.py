#!/usr/bin/env python3
"""Album titles extracted from HTML are unescaped, then escaped when rendered."""
from __future__ import annotations
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("build_theme", ROOT / "scripts" / "build-theme.py")
build_theme = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(build_theme)


class AlbumTitleTests(unittest.TestCase):
    def test_album_title_unescapes_html_entities(self):
        html = "<h1>What&#x27;s That &amp; More</h1>"
        self.assertEqual(build_theme.album_title(html, "whats-that"), "What's That & More")

    def test_recent_block_single_escapes_album_title(self):
        block = build_theme.recent_block(
            [{"slug": "whats-that", "title": "What's That & More", "cover": "/images/albums/whats-that.jpg"}]
        )
        self.assertIn('alt="What&#x27;s That &amp; More"', block)
        self.assertIn("<h3>What&#x27;s That &amp; More</h3>", block)
        self.assertNotIn("&amp;#x27;", block)
        self.assertNotIn("&amp;amp;", block)


if __name__ == "__main__":
    unittest.main()
