#!/usr/bin/env python3
"""Latest-blog selection: publication date, not file mtime; skip category pages."""
from __future__ import annotations
import os, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import site_content  # noqa: E402


def post_html(title, kicker, time_tag=""):
    time_html = ("  %s\n" % time_tag) if time_tag else ""
    return (
        "<!DOCTYPE html><html><body>\n"
        '<article class="wrap section post">\n'
        "%s"
        '  <p class="kicker">%s</p>\n'
        "  <h1>%s</h1>\n"
        "</article>\n"
        "</body></html>\n" % (time_html, kicker, title)
    )


def category_html(name="Music"):
    return (
        "<!DOCTYPE html><html><body>\n"
        '<div class="wrap section">\n'
        '  <p class="kicker">Journal</p>\n'
        "  <h1>%s</h1>\n"
        '  <p class="kicker">14 Nov 2026 · <a href="/blog/music/">Music</a></p>\n'
        "</div>\n"
        "</body></html>\n" % name
    )


def write_page(path, html, mtime):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")
    os.utime(path, (mtime, mtime))


class LatestBlogPostTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_newer_publication_date_beats_newer_mtime(self):
        write_page(
            self.root / "blog" / "new-website" / "index.html",
            post_html("New Website", '02 Oct 2026 · <a href="/blog/music/">Music</a>'),
            mtime=3_000_000_000,
        )
        write_page(
            self.root / "blog" / "started-new-project" / "index.html",
            post_html(
                "I've started a new music project: 7/4",
                '14 Nov 2026 · <a href="/blog/music/">Music</a>',
            ),
            mtime=2_000_000_000,
        )
        write_page(
            self.root / "blog" / "year-ahead" / "index.html",
            post_html("Year ahead", '01 Jan 2027 · <a href="/blog/music/">Music</a>'),
            mtime=1_000_000_000,
        )
        slugs = [p["slug"] for p in site_content.iter_posts(self.root)]
        self.assertEqual(slugs, ["year-ahead", "started-new-project", "new-website"])

    def test_category_pages_are_excluded_even_with_newer_mtime(self):
        write_page(
            self.root / "blog" / "new-website" / "index.html",
            post_html("New Website", '02 Oct 2026 · <a href="/blog/music/">Music</a>'),
            mtime=1_000_000_000,
        )
        write_page(
            self.root / "blog" / "music" / "index.html",
            category_html("Music"),
            mtime=4_000_000_000,
        )
        slugs = [p["slug"] for p in site_content.iter_posts(self.root)]
        self.assertEqual(slugs, ["new-website"])
        self.assertNotIn("music", slugs)

    def test_time_datetime_still_works(self):
        write_page(
            self.root / "blog" / "older-kicker" / "index.html",
            post_html("Older kicker", '02 Oct 2026 · <a href="/blog/music/">Music</a>'),
            mtime=3_000_000_000,
        )
        write_page(
            self.root / "blog" / "timed-post" / "index.html",
            post_html(
                "Timed post",
                "Journal",
                time_tag='<time datetime="2026-11-14">14 Nov 2026</time>',
            ),
            mtime=1_000_000_000,
        )
        posts = site_content.iter_posts(self.root)
        self.assertEqual(posts[0]["slug"], "timed-post")

    def test_sync_home_writes_newest_post_into_journal_block(self):
        write_page(
            self.root / "blog" / "new-website" / "index.html",
            post_html("New Website", '02 Oct 2026 · <a href="/blog/music/">Music</a>'),
            mtime=3_000_000_000,
        )
        write_page(
            self.root / "blog" / "started-new-project" / "index.html",
            post_html(
                "I've started a new music project: 7/4",
                '14 Nov 2026 · <a href="/blog/music/">Music</a>',
            ),
            mtime=2_000_000_000,
        )
        write_page(
            self.root / "blog" / "music" / "index.html",
            category_html("Music"),
            mtime=4_000_000_000,
        )
        home = self.root / "index.html"
        home.write_text(
            "<html><body>\n"
            "<!-- home-video:start -->\n<!-- home-video:end -->\n"
            "<!-- journal:start -->\n"
            '  <article class="journal-teaser"><a href="/blog/new-website/"><h3>New Website</h3></a></article>\n'
            "<!-- journal:end -->\n"
            "</body></html>\n",
            encoding="utf-8",
        )
        site_content.sync_home(self.root, lambda msg: None)
        html = home.read_text(encoding="utf-8")
        start = html.index("<!-- journal:start -->")
        end = html.index("<!-- journal:end -->")
        block = html[start:end]
        self.assertIn("/blog/started-new-project/", block)
        self.assertIn("I&#x27;ve started a new music project: 7/4", block)
        self.assertNotIn("/blog/new-website/", block)
        self.assertNotIn("/blog/music/", block)

    def test_sync_home_single_escapes_html_entities_in_post_title(self):
        post = self.root / "blog" / "started-new-project" / "index.html"
        write_page(
            post,
            post_html(
                "I&#x27;ve started a new music project: 7/4",
                '14 Nov 2026 · <a href="/blog/music/">Music</a>',
            ).replace(
                "</article>",
                '  <img src="/images/site/contact.jpg" alt="">\n</article>',
            ),
            mtime=2_000_000_000,
        )
        home = self.root / "index.html"
        home.write_text(
            "<html><body>\n"
            "<!-- home-video:start -->\n<!-- home-video:end -->\n"
            "<!-- journal:start -->\n<!-- journal:end -->\n"
            "</body></html>\n",
            encoding="utf-8",
        )
        site_content.sync_home(self.root, lambda msg: None)
        html = home.read_text(encoding="utf-8")
        start = html.index("<!-- journal:start -->")
        end = html.index("<!-- journal:end -->")
        block = html[start:end]
        self.assertIn('alt="I&#x27;ve started a new music project: 7/4"', block)
        self.assertIn("<h3>I&#x27;ve started a new music project: 7/4</h3>", block)
        self.assertNotIn("I&amp;#x27;ve", block)
        self.assertEqual(site_content._title(post.read_text(encoding="utf-8"), "fallback"), "I've started a new music project: 7/4")

    def test_sync_home_single_escapes_amp_and_quot_in_post_title(self):
        write_page(
            self.root / "blog" / "amp-quot" / "index.html",
            post_html(
                "Rock &amp; Roll &quot;Live&quot;",
                '14 Nov 2026 · <a href="/blog/music/">Music</a>',
            ).replace(
                "</article>",
                '  <img src="/images/site/contact.jpg" alt="">\n</article>',
            ),
            mtime=2_000_000_000,
        )
        home = self.root / "index.html"
        home.write_text(
            "<html><body>\n"
            "<!-- home-video:start -->\n<!-- home-video:end -->\n"
            "<!-- journal:start -->\n<!-- journal:end -->\n"
            "</body></html>\n",
            encoding="utf-8",
        )
        site_content.sync_home(self.root, lambda msg: None)
        html = home.read_text(encoding="utf-8")
        start = html.index("<!-- journal:start -->")
        end = html.index("<!-- journal:end -->")
        block = html[start:end]
        self.assertIn('alt="Rock &amp; Roll &quot;Live&quot;"', block)
        self.assertIn("<h3>Rock &amp; Roll &quot;Live&quot;</h3>", block)
        self.assertNotIn("&amp;amp;", block)
        self.assertNotIn("&amp;quot;", block)


if __name__ == "__main__":
    unittest.main()
