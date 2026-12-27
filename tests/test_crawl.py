import datetime as dt
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import crawl  # noqa: E402

REPO = {"full_name": "a/b", "name": "b", "owner": {"login": "a", "avatar_url": "https://x/i.png"},
        "description": None, "stargazers_count": 70, "language": None, "license": None,
        "created_at": "2026-01-01T00:00:00Z", "pushed_at": "2026-01-02T00:00:00Z",
        "html_url": "https://github.com/a/b", "homepage": ""}
NOW = dt.datetime(2026, 1, 11, tzinfo=dt.timezone.utc)


class CrawlTest(unittest.TestCase):
    def test_platforms(self):
        self.assertEqual(crawl.platform_of("Setup.EXE"), "Windows")
        self.assertEqual(crawl.platform_of("app.apk"), "Android")
        self.assertEqual(crawl.platform_of("app-darwin.zip"), "macOS")
        self.assertIsNone(crawl.platform_of("source.zip"))

    def test_source_only_repo_gets_zip(self):
        app = crawl.to_app(REPO, None)
        self.assertEqual(app["downloads"], [])
        self.assertEqual(app["source"], "https://github.com/a/b/archive/HEAD.zip")
        self.assertFalse(app["trending"])

    def test_web_and_download(self):
        release = {"assets": [{"name": "x.msi", "size": 1, "browser_download_url": "https://x/x.msi", "download_count": 0}]}
        app = crawl.to_app({**REPO, "homepage": "https://demo.example"}, release, {"week": 9})
        self.assertEqual(app["web"], "https://demo.example")
        self.assertEqual(app["downloads"][0]["platform"], "Windows")
        self.assertEqual((app["week"], app["trending"]), (9, True))

    def test_parse_trending(self):
        html = """<article class="Box-row"><a href="/login?x=1">Star</a><h2 class="h3">
          <a data-x="y" href="/own.er/re-po">own.er / re-po</a></h2><span> 1,234 stars this week</span></article>"""
        self.assertEqual(crawl.parse_trending(html), {"own.er/re-po": 1234})
        self.assertEqual(crawl.parse_trending("<html>blocked</html>"), {})

    def test_is_ai(self):
        self.assertTrue(crawl.is_ai({"name": "x", "topics": ["ai-agent"]}))
        self.assertFalse(crawl.is_ai({"name": "maintain", "description": "Mail server"}))

    def test_categories(self):
        cases = {"A music player": "Music & Audio", "Simple VPN client": "Network & Security",
                 "Tiny operating-system kernel": "System & OS", "Vibe coded with Claude Code": "Other"}
        for text, expected in cases.items():
            self.assertEqual(crawl.category_of({"name": "x", "description": text}), expected, text)

    def test_bad_homepages(self):
        for url in ("javascript:alert(1)", "http://insecure.example", "https://github.com/a/b", "https://www.youtube.com/x"):
            self.assertIsNone(crawl.web_url({"homepage": url}), url)


if __name__ == "__main__":
    unittest.main()
