#!/usr/bin/env python3
"""On-site SEO: robots, canonical/OG/Twitter tags, Home JSON-LD, rebuild safety."""
from __future__ import annotations
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import site_content  # noqa: E402

SPEC = importlib.util.spec_from_file_location("build_theme", ROOT / "scripts" / "build-theme.py")
build_theme = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(build_theme)

ORIGIN = "https://santabayanian.com"
OG_IMAGE = ORIGIN + "/images/site/mascot.png"
PAGES = {
    "/": ROOT / "pages" / "index.html",
    "/about/": ROOT / "pages" / "about" / "index.html",
    "/videos/": ROOT / "pages" / "videos" / "index.html",
    "/contact/": ROOT / "pages" / "contact" / "index.html",
}
DEPLOYED = {
    "/": "index.html",
    "/about/": "about/index.html",
    "/videos/": "videos/index.html",
    "/contact/": "contact/index.html",
}
OG_PROPS = ("og:type", "og:site_name", "og:title", "og:description", "og:url", "og:image")
TWITTER_NAMES = ("twitter:card", "twitter:title", "twitter:description", "twitter:image")
JSONLD_RE = re.compile(
    r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
    re.I | re.S,
)


class HeadParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_title = False
        self.title_parts = []
        self.metas = []
        self.links = []

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        if tag == "title":
            self.in_title = True
        elif tag == "meta":
            self.metas.append(data)
        elif tag == "link":
            self.links.append(data)

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.title_parts.append(data)

    @property
    def title(self):
        return "".join(self.title_parts).strip()

    def meta_name(self, name):
        for meta in self.metas:
            if meta.get("name") == name:
                return meta.get("content")
        return None

    def meta_property(self, prop):
        for meta in self.metas:
            if meta.get("property") == prop:
                return meta.get("content")
        return None

    def canonical(self):
        for link in self.links:
            if link.get("rel") == "canonical":
                return link.get("href")
        return None


def parse_head(html):
    parser = HeadParser()
    parser.feed(html)
    return parser


def jsonld_blocks(html):
    return [json.loads(block) for block in JSONLD_RE.findall(html)]


def graph_types(data):
    if isinstance(data, dict) and "@graph" in data:
        nodes = data["@graph"]
    elif isinstance(data, list):
        nodes = data
    else:
        nodes = [data]
    types = []
    for node in nodes:
        value = node.get("@type")
        if isinstance(value, list):
            types.extend(value)
        elif value:
            types.append(value)
    return types, nodes


def copy_theme_pages(dest):
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copy2(PAGES["/"], dest / "index.html")
    for path, rel in DEPLOYED.items():
        if path == "/":
            continue
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(PAGES[path], target)


class RobotsTests(unittest.TestCase):
    def setUp(self):
        self.text = (ROOT / "robots.txt").read_text(encoding="utf-8")
        self.lines = [line.strip() for line in self.text.splitlines() if line.strip()]

    def test_robots_allows_images_and_keeps_audio_blocked(self):
        self.assertIn("User-agent: *", self.lines)
        self.assertIn("Allow: /", self.lines)
        self.assertIn("Disallow: /audio/", self.lines)
        self.assertNotIn("Disallow: /images/", self.lines)
        self.assertFalse(any(line.lower().startswith("disallow: /images") for line in self.lines))

    def test_robots_includes_sitemap(self):
        self.assertIn("Sitemap: https://santabayanian.com/sitemap.xml", self.lines)


class CorePageSeoTests(unittest.TestCase):
    def test_canonical_open_graph_and_twitter_on_core_pages(self):
        for path, file_path in PAGES.items():
            html = file_path.read_text(encoding="utf-8")
            head = parse_head(html)
            canonical = ORIGIN + path
            self.assertEqual(head.canonical(), canonical, path)
            self.assertTrue(head.title, path)
            description = head.meta_name("description")
            self.assertIsNotNone(description, path)
            self.assertGreaterEqual(len(description), 120, path)
            self.assertLessEqual(len(description), 155, path)
            for prop in OG_PROPS:
                self.assertTrue(head.meta_property(prop), "%s missing %s" % (path, prop))
            self.assertEqual(head.meta_property("og:url"), canonical, path)
            self.assertEqual(head.meta_property("og:image"), OG_IMAGE, path)
            self.assertEqual(head.meta_property("og:site_name"), "Santa Bayanian", path)
            for name in TWITTER_NAMES:
                self.assertTrue(head.meta_name(name), "%s missing %s" % (path, name))
            self.assertEqual(head.meta_name("twitter:card"), "summary_large_image", path)
            self.assertEqual(head.meta_name("twitter:image"), OG_IMAGE, path)
            self.assertEqual(head.meta_property("og:title"), head.title, path)
            self.assertEqual(head.meta_name("twitter:title"), head.title, path)
            self.assertEqual(head.meta_property("og:description"), description, path)
            self.assertEqual(head.meta_name("twitter:description"), description, path)

    def test_home_title_matches_requested_wording(self):
        html = PAGES["/"].read_text(encoding="utf-8")
        self.assertEqual(
            parse_head(html).title,
            "Santa Bayanian — Original Bayan Music & Sheet Music by Keith Smith",
        )


class HomeJsonLdTests(unittest.TestCase):
    def test_home_jsonld_defines_website_and_music_group(self):
        html = PAGES["/"].read_text(encoding="utf-8")
        blocks = jsonld_blocks(html)
        self.assertTrue(blocks)
        types = []
        nodes = []
        for block in blocks:
            block_types, block_nodes = graph_types(block)
            types.extend(block_types)
            nodes.extend(block_nodes)
        self.assertIn("WebSite", types)
        self.assertTrue({"MusicGroup", "Person"} & set(types))
        website = next(node for node in nodes if node.get("@type") == "WebSite")
        self.assertEqual(website.get("url"), "https://santabayanian.com/")
        artist = next(
            node for node in nodes if node.get("@type") in {"MusicGroup", "Person"}
        )
        dumped = json.dumps(artist)
        self.assertIn("Keith Smith", dumped)
        self.assertIn("Santa Barbara, California", dumped)
        self.assertIn("bayan", dumped.lower())

    def test_jsonld_same_as_urls_exist_in_repo(self):
        html = PAGES["/"].read_text(encoding="utf-8")
        repo_text = []
        for path in ROOT.rglob("*"):
            if not path.is_file() or ".git" in path.parts:
                continue
            if path.suffix.lower() not in {".html", ".js", ".json", ".md", ".txt", ".py", ".env", ".xml"}:
                continue
            repo_text.append(path.read_text(encoding="utf-8", errors="ignore"))
        haystack = "\n".join(repo_text)
        for block in jsonld_blocks(html):
            _, nodes = graph_types(block)
            for node in nodes:
                same_as = node.get("sameAs") or []
                if isinstance(same_as, str):
                    same_as = [same_as]
                for url in same_as:
                    self.assertIn(url, haystack)


class MascotImageTests(unittest.TestCase):
    def test_theme_pages_do_not_reference_missing_mascot_jpg(self):
        for path in list(PAGES.values()) + [ROOT / "robots.txt"]:
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("mascot.jpg", text, str(path))
            self.assertNotIn("/images/site/mascot.jpg", text, str(path))

    def test_og_image_uses_verified_mascot_png(self):
        for file_path in PAGES.values():
            html = file_path.read_text(encoding="utf-8")
            self.assertIn(OG_IMAGE, html)
            self.assertNotIn("/images/site/mascot.jpg", html)


class RebuildSafetyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        copy_theme_pages(self.root)
        website = self.root / "website"
        website.mkdir()
        (website / "about.md").write_text(
            "---\ntitle: About\n---\n\nKeith Smith plays the bayan in Santa Barbara.\n",
            encoding="utf-8",
        )
        self._website = os.environ.get("WEBSITE_DIR")
        self._videos = os.environ.get("VIDEOS_DIR")
        self._about = os.environ.get("ABOUT_MD")
        self._website_nc = site_content.WEBSITE_NC
        self._videos_nc = site_content.VIDEOS_NC
        self._build_root = build_theme.ROOT
        os.environ["WEBSITE_DIR"] = str(website)
        os.environ["VIDEOS_DIR"] = str(self.root / "videos-src")
        os.environ.pop("ABOUT_MD", None)
        site_content.WEBSITE_NC = Path(os.environ["WEBSITE_DIR"])
        site_content.VIDEOS_NC = Path(os.environ["VIDEOS_DIR"])

    def tearDown(self):
        if self._website is None:
            os.environ.pop("WEBSITE_DIR", None)
        else:
            os.environ["WEBSITE_DIR"] = self._website
        if self._videos is None:
            os.environ.pop("VIDEOS_DIR", None)
        else:
            os.environ["VIDEOS_DIR"] = self._videos
        if self._about is None:
            os.environ.pop("ABOUT_MD", None)
        else:
            os.environ["ABOUT_MD"] = self._about
        site_content.WEBSITE_NC = self._website_nc
        site_content.VIDEOS_NC = self._videos_nc
        build_theme.ROOT = self._build_root
        self.tmp.cleanup()

    def _assert_seo(self, html, path):
        head = parse_head(html)
        canonical = ORIGIN + path
        self.assertEqual(head.canonical(), canonical, path)
        self.assertEqual(head.meta_property("og:url"), canonical, path)
        self.assertEqual(head.meta_property("og:image"), OG_IMAGE, path)
        self.assertEqual(head.meta_name("twitter:card"), "summary_large_image", path)
        self.assertEqual(head.meta_name("twitter:image"), OG_IMAGE, path)
        self.assertTrue(head.meta_name("description"), path)
        self.assertNotIn("mascot.jpg", html)

    def test_site_content_rebuild_preserves_seo_tags(self):
        before = {
            path: (self.root / rel).read_text(encoding="utf-8")
            for path, rel in DEPLOYED.items()
        }
        site_content.run(self.root, self.root / "missing-blog", lambda msg: None)
        for path, rel in DEPLOYED.items():
            html = (self.root / rel).read_text(encoding="utf-8")
            self._assert_seo(html, path)
            self.assertEqual(parse_head(html).title, parse_head(before[path]).title, path)
            self.assertEqual(
                parse_head(html).meta_name("description"),
                parse_head(before[path]).meta_name("description"),
                path,
            )
        home = (self.root / "index.html").read_text(encoding="utf-8")
        self.assertTrue(jsonld_blocks(home))

    def test_build_theme_patch_preserves_seo_tags(self):
        theme = {"poster": "/images/site/mascot.png"}
        for path, rel in DEPLOYED.items():
            page = self.root / rel
            before = page.read_text(encoding="utf-8")
            build_theme.ROOT = self.root
            build_theme.patch_html(page, theme)
            html = page.read_text(encoding="utf-8")
            self._assert_seo(html, path)
            self.assertEqual(parse_head(html).title, parse_head(before).title, path)
        home = (self.root / "index.html").read_text(encoding="utf-8")
        self.assertTrue(jsonld_blocks(home))
        build_theme.sync_home_recent()
        home = (self.root / "index.html").read_text(encoding="utf-8")
        self._assert_seo(home, "/")
        self.assertTrue(jsonld_blocks(home))


if __name__ == "__main__":
    unittest.main()
