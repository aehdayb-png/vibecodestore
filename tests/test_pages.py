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

    def test_repo_text_is_escaped(self):
        out = pages.page({"id": "a/b", "name": "<script>x</script>", "author": "a", "stars": 1,
                          "description": '"><img src=x onerror=alert(1)>', "repo": "javascript:alert(1)",
                          "downloads": [], "shot": None})
        self.assertNotIn("<script>x", out)
        self.assertNotIn("<img src=x", out)
        self.assertNotIn("javascript:", out)
        self.assertIn('<body class="about">', out)


if __name__ == "__main__":
    unittest.main()
