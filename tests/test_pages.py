import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import pages  # noqa: E402


class PagesTest(unittest.TestCase):
    def test_unsafe_ids_are_skipped(self):
        for bad in ("../x", "a/..", "a/b/c", "a/<b>"):
            self.assertIsNone(pages.path_of(bad), bad)
        self.assertEqual(pages.path_of("A/B.c"), "app/a/b.c/")

    def test_release_and_sha256_are_rendered_safely(self):
        digest = "a" * 64
        out = pages.page({
            "id": "a/b", "name": "Example", "author": "a", "stars": 12,
            "description": "Example application", "repo": "https://github.com/a/b",
            "downloads": [{"platform": "Windows", "name": "Example-x64.exe",
                           "url": "https://github.com/a/b/releases/download/v1/Example.exe",
                           "sha256": digest}],
            "release": {"tag": "v1.2.3", "name": "Release 1.2.3",
                        "published": "2026-12-20T10:00:00Z",
                        "url": "https://github.com/a/b/releases/tag/v1.2.3"},
            "shot": None,
        })
        self.assertIn("Latest release: <a", out)
        self.assertIn(">Release 1.2.3</a>", out)
        self.assertIn('href="https://github.com/a/b/releases/tag/v1.2.3"', out)
        self.assertIn("SHA-256: <code>" + digest + "</code>", out)

    def test_invalid_sha256_is_not_rendered(self):
        out = pages.page({
            "id": "a/b", "name": "Example", "author": "a", "stars": 1,
            "description": "", "repo": "https://github.com/a/b",
            "downloads": [{"platform": "Windows", "name": "Example.exe",
                           "url": "https://github.com/a/b/Example.exe", "sha256": "<script>"}],
            "shot": None,
        })
        self.assertNotIn("SHA-256:", out)
        self.assertNotIn("<script>", out)

    def test_repo_text_is_escaped(self):
        out = pages.page({"id": "a/b", "name": "<script>x</script>", "author": "a", "stars": 1,
                          "description": '"><img src=x onerror=alert(1)>', "repo": "javascript:alert(1)",
                          "downloads": [], "shot": None})
        self.assertNotIn("<script>x", out)
        self.assertNotIn("<img src=x", out)
        self.assertNotIn("javascript:", out)


if __name__ == "__main__":
    unittest.main()
