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

    def test_web_and_download(self):
        release = {"assets": [{"name": "x.msi", "size": 1, "browser_download_url": "https://x/x.msi", "download_count": 0}]}
        app = crawl.to_app({**REPO, "homepage": "https://demo.example"}, release, {"week": 9})
        self.assertEqual(app["web"], "https://demo.example")
        self.assertEqual(app["downloads"][0]["platform"], "Windows")
        self.assertEqual(app["week"], 9)

    def test_release_metadata(self):
        release = {"tag_name": "v2.4.1", "name": "Version 2.4.1",
                   "published_at": "2026-12-20T10:00:00Z", "html_url": "https://github.com/a/b/releases/tag/v2.4.1"}
        app = crawl.to_app(REPO, release)
        self.assertEqual(app["release"]["tag"], "v2.4.1")
        self.assertEqual(app["release"]["name"], "Version 2.4.1")
        self.assertEqual(app["release"]["url"], release["html_url"])

    def test_fingerprint(self):
        asset = {"name": "a.exe", "size": 1, "browser_download_url": "https://x/a.exe", "download_count": 0}
        good, bad = "a" * 64, "not-a-hash"
        self.assertEqual(crawl.downloads_from({"assets": [{**asset, "digest": "sha256:" + good}]})[0]["sha256"], good)
        self.assertNotIn("sha256", crawl.downloads_from({"assets": [{**asset, "digest": "sha256:" + bad}]})[0])

    def test_parse_trending(self):
        html = """<article class="Box-row"><a href="/login?x=1">Star</a><h2 class="h3">
          <a data-x="y" href="/own.er/re-po">own.er / re-po</a></h2><span> 1,234 stars this week</span></article>"""
        self.assertEqual(crawl.parse_trending(html), {"own.er/re-po": 1234})
        self.assertEqual(crawl.parse_trending("<html>blocked</html>"), {})

    def test_categories(self):
        cases = {"A music player": "Music & Audio", "Simple VPN client": "Network & Security",
                 "Tiny operating-system kernel": "System & OS", "Vibe coded with Claude Code": "Other"}
        for text, expected in cases.items():
            self.assertEqual(crawl.category_of({"name": "x", "description": text}), expected, text)

    def test_category_fixes(self):
        cases = {"Deep learning training library": "Developer Tools", "Design system for React": "Developer Tools",
                 "Speech recognition": "Music & Audio", "Rust rewrite of coreutils": "System & OS",
                 "Kubernetes package manager": "Developer Tools"}
        for text, expected in cases.items():
            self.assertEqual(crawl.category_of({"name": "x", "description": text}), expected, text)

    def test_browsers_and_fallback(self):
        cases = {"Free Chromium browser": "Browsers", "Open source pentest harness": "Network & Security",
                 "Async state management for React": "Developer Tools", "https://huggingface.co/x": "AI & Chat",
                 "A music player that runs in your browser": "Music & Audio", "Something nice": "Other"}
        for text, expected in cases.items():
            self.assertEqual(crawl.category_of({"name": "x", "description": text}), expected, text)

    def test_screenshot(self):
        md = '![build](https://img.shields.io/x.svg) <img src="assets/logo.png"> ![a](docs/one.png) <img alt="Demo" src="docs/two.gif">'
        base = "https://raw.githubusercontent.com/a/b/main/README.md"
        self.assertEqual(crawl.screenshot_from(md, base), "https://raw.githubusercontent.com/a/b/main/docs/two.gif")
        self.assertIsNone(crawl.screenshot_from("![x](javascript:alert(1).png)", base))

    def test_repo_links(self):
        self.assertEqual(crawl.repo_from_url("https://github.com/a/b.git"), "a/b")
        for url in ("https://github.com/a/b/issues/1", "https://gist.github.com/a/b", "https://github.com/sponsors/x", None):
            self.assertIsNone(crawl.repo_from_url(url), url)

    def test_new_apps_stack_on_old_ones(self):
        import json, tempfile, unittest.mock as mock
        old = {"id": "o/old", "category": "Other", "added": "2026-01-01", "week": 5, "updated": "x", "shot": None}
        new = {**REPO, "full_name": "n/new"}
        with tempfile.TemporaryDirectory() as tmp:
            os.mkdir(os.path.join(tmp, "site"))
            with open(os.path.join(tmp, "curated.json"), "w") as f:
                f.write("{}")

            def run(fetch):
                with mock.patch.multiple(crawl, ROOT=tmp, previous_apps=lambda: {"o/old": dict(old)},
                                         trending=lambda: {"n/new": {"week": 9}}, social=lambda now: {},
                                         popular=lambda *a: {}, fetch_app=fetch):
                    crawl.main()
                with open(os.path.join(tmp, "site", "catalog.json")) as f:
                    return {a["id"]: a for a in json.load(f)["apps"]}

            apps = run(lambda name, repo, prev: None if name == "gone" else crawl.to_app({**new, "full_name": name}, None))
            self.assertEqual(set(apps), {"o/old", "n/new"})
            self.assertEqual(apps["o/old"]["added"], "2026-01-01")

            def limited(*a):
                raise crawl.urllib.error.HTTPError("u", 403, "", None, None)
            apps = run(limited)  # out of quota: old apps stay, stale weekly number is cleared
            self.assertEqual(list(apps), ["o/old"])
            self.assertIsNone(apps["o/old"]["week"])

    def test_trim_keeps_trending(self):
        apps = [{"id": "old", "added": "1"}, {"id": "hot", "added": "0", "week": 1}, {"id": "new", "added": "2"}]
        limit, crawl.MAX_CATALOG = crawl.MAX_CATALOG, 2
        try:
            self.assertEqual([a["id"] for a in crawl.trim(apps)], ["hot", "new"])
        finally:
            crawl.MAX_CATALOG = limit

    def test_retries_dropped_connection(self):
        import io, unittest.mock as mock
        replies = [crawl.http.client.RemoteDisconnected("x"), io.BytesIO(b'{"ok": 1}')]
        with mock.patch.object(crawl.urllib.request, "urlopen", side_effect=replies), mock.patch.object(crawl.time, "sleep"):
            self.assertEqual(crawl.get("/x"), {"ok": 1})

    def test_missing_previous_catalog_stops_the_build(self):
        import unittest.mock as mock
        error = crawl.urllib.error.HTTPError("u", 404, "", None, None)
        with mock.patch.dict(os.environ, {"PREVIOUS_CATALOG_URL": "https://x.example/c.json"}), \
                mock.patch.object(crawl, "fetch_json", side_effect=error):
            with self.assertRaises(crawl.urllib.error.HTTPError):
                crawl.previous_apps()

    def test_bad_homepages(self):
        for url in ("javascript:alert(1)", "http://insecure.example", "https://github.com/a/b", "https://www.youtube.com/x"):
            self.assertIsNone(crawl.web_url({"homepage": url}), url)


if __name__ == "__main__":
    unittest.main()
