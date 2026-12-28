#!/usr/bin/env python3
"""Generated sitemap.xml lists live pages and is rewritten only when content changes."""
from __future__ import annotations
import os
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import site_content  # noqa: E402

NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
ORIGIN = "https://santabayanian.com"


def post_html(title, kicker):
    return (
        "<!DOCTYPE html><html><body>\n"
        '<article class="wrap section post">\n'
        '  <p class="kicker">%s</p>\n'
        "  <h1>%s</h1>\n"
        "</article>\n"
        "</body></html>\n" % (kicker, title)
    )


def category_html(name="Music"):
    return (
        "<!DOCTYPE html><html><body>\n"
        '<div class="wrap section">\n'
        '  <p class="kicker">Journal</p>\n'
        "  <h1>%s</h1>\n"
        "</div>\n"
        "</body></html>\n" % name
    )


def write_page(path, html="<!DOCTYPE html><html><body></body></html>\n"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")


def sitemap_locs(path):
    tree = ET.parse(path)
    root = tree.getroot()
    return [el.text for el in root.findall("sm:url/sm:loc", NS)]


class SitemapTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self._origin = os.environ.get("BLOG_ORIGIN")
        os.environ.pop("BLOG_ORIGIN", None)
        write_page(self.root / "index.html")
        write_page(self.root / "about" / "index.html")
        write_page(self.root / "albums" / "index.html")
        write_page(self.root / "blog" / "index.html")
        write_page(self.root / "videos" / "index.html")
        write_page(self.root / "contact" / "index.html")
        write_page(self.root / "albums" / "whats-that" / "index.html")
        write_page(self.root / "albums" / "imperious-umbrage" / "index.html")
        write_page(
            self.root / "blog" / "started-new-project" / "index.html",
            post_html(
                "I've started a new music project: 7/4",
                '14 Nov 2026 · <a href="/blog/music/">Music</a>',
            ),
        )
        write_page(
            self.root / "blog" / "new-website" / "index.html",
            post_html("New Website", '02 Oct 2026 · <a href="/blog/music/">Music</a>'),
        )
        write_page(self.root / "blog" / "music" / "index.html", category_html("Music"))

    def tearDown(self):
        if self._origin is None:
            os.environ.pop("BLOG_ORIGIN", None)
        else:
            os.environ["BLOG_ORIGIN"] = self._origin
        self.tmp.cleanup()

    def test_generated_sitemap_is_valid_xml_with_sitemaps_namespace(self):
        site_content.write_sitemap(self.root, lambda msg: None)
        path = self.root / "sitemap.xml"
        raw = path.read_bytes()
        self.assertTrue(raw.decode("utf-8"))
        tree = ET.parse(path)
        root = tree.getroot()
        self.assertEqual(root.tag, "{http://www.sitemaps.org/schemas/sitemap/0.9}urlset")
        self.assertIn('xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"', path.read_text(encoding="utf-8"))

    def test_sitemap_includes_core_album_and_blog_pages(self):
        site_content.write_sitemap(self.root, lambda msg: None)
        locs = sitemap_locs(self.root / "sitemap.xml")
        for path in (
            "/",
            "/about/",
            "/albums/",
            "/blog/",
            "/videos/",
            "/contact/",
            "/albums/imperious-umbrage/",
            "/albums/whats-that/",
            "/blog/started-new-project/",
            "/blog/new-website/",
        ):
            self.assertIn(ORIGIN + path, locs)
        xml = (self.root / "sitemap.xml").read_text(encoding="utf-8")
        self.assertIn("<lastmod>2026-11-14</lastmod>", xml)
        self.assertIn("<lastmod>2026-10-02</lastmod>", xml)

    def test_sitemap_excludes_category_folders(self):
        site_content.write_sitemap(self.root, lambda msg: None)
        locs = sitemap_locs(self.root / "sitemap.xml")
        self.assertNotIn(ORIGIN + "/blog/music/", locs)
        self.assertIn(ORIGIN + "/blog/started-new-project/", locs)

    def test_second_run_does_not_rewrite_unchanged_sitemap(self):
        site_content.write_sitemap(self.root, lambda msg: None)
        path = self.root / "sitemap.xml"
        first = path.read_bytes()
        mtime_ns = path.stat().st_mtime_ns
        site_content.write_sitemap(self.root, lambda msg: None)
        self.assertEqual(path.read_bytes(), first)
        self.assertEqual(path.stat().st_mtime_ns, mtime_ns)

    def test_album_html_is_left_unchanged(self):
        album = self.root / "albums" / "whats-that" / "index.html"
        original = album.read_text(encoding="utf-8")
        site_content.write_sitemap(self.root, lambda msg: None)
        self.assertEqual(album.read_text(encoding="utf-8"), original)

    def test_blog_origin_strips_trailing_slash(self):
        os.environ["BLOG_ORIGIN"] = "https://example.test/"
        site_content.write_sitemap(self.root, lambda msg: None)
        locs = sitemap_locs(self.root / "sitemap.xml")
        self.assertIn("https://example.test/", locs)
        self.assertNotIn("https://example.test//", "".join(locs))
        self.assertTrue(all(loc.startswith("https://example.test/") for loc in locs))

    def test_run_writes_sitemap(self):
        site_content.run(self.root, self.root / "missing-blog", lambda msg: None)
        self.assertTrue((self.root / "sitemap.xml").is_file())
        locs = sitemap_locs(self.root / "sitemap.xml")
        self.assertIn(ORIGIN + "/blog/started-new-project/", locs)


if __name__ == "__main__":
    unittest.main()
