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

    def test_source_only_repo_is_skipped(self):
        self.assertIsNone(crawl.to_app(REPO, None, NOW))

    def test_web_and_download(self):
        release = {"assets": [{"name": "x.msi", "size": 1, "browser_download_url": "https://x/x.msi", "download_count": 0}]}
        app = crawl.to_app({**REPO, "homepage": "https://demo.example"}, release, NOW)
        self.assertEqual(app["web"], "https://demo.example")
        self.assertEqual(app["downloads"][0]["platform"], "Windows")

    def test_categories(self):
        cases = {"A music player": "Music & Audio", "Simple VPN client": "Network & Security",
                 "Tiny operating-system kernel": "System & OS", "Vibe coded with Claude Code": "Other"}
        for text, expected in cases.items():
            self.assertEqual(crawl.category_of({"name": "x", "description": text}), expected, text)

    def test_trend_uses_last_week_only(self):
        app = {"stars": 100}
        crawl.add_trend(app, {"history": [["2025-12-01", 1], ["2026-01-06", 50]]}, NOW)
        self.assertEqual(app["trend"], 10.0)
        self.assertEqual(app["history"], [["2026-01-06", 50], ["2026-01-11", 100]])
        new = {"stars": 5}
        crawl.add_trend(new, None, NOW)
        self.assertIsNone(new["trend"])

    def test_bad_homepages(self):
        for url in ("javascript:alert(1)", "http://insecure.example", "https://github.com/a/b", "https://www.youtube.com/x"):
            self.assertIsNone(crawl.web_url({"homepage": url}), url)


if __name__ == "__main__":
    unittest.main()
