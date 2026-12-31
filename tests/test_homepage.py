import os
import unittest
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site")


class HomepageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.elements = []
        self.inputs = {}
        self.options = {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        element_id = attrs.get("id")
        if tag == "select":
            self._select_id = element_id
        if element_id:
            self.elements.append((tag, element_id, attrs))
        if tag == "input" and element_id:
            self.inputs[element_id] = attrs
        if tag == "option":
            self.options.setdefault(getattr(self, "_select_id", None), []).append(attrs.get("value"))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)


class HomepageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(SITE, "index.html"), encoding="utf-8") as f:
            cls.html = f.read()
        cls.parser = HomepageParser()
        cls.parser.feed(cls.html)
        with open(os.path.join(SITE, "app.js"), encoding="utf-8") as f:
            cls.js = f.read()
        with open(os.path.join(SITE, "style.css"), encoding="utf-8") as f:
            cls.css = f.read()
        with open(os.path.join(SITE, "about.html"), encoding="utf-8") as f:
            cls.about_html = f.read()

    def test_ready_to_install_is_unchecked_by_default(self):
        attrs = self.parser.inputs["ready"]
        self.assertEqual(attrs.get("type"), "checkbox")
        self.assertNotIn("checked", attrs)

    def test_there_is_exactly_one_surprise_me_button(self):
        matches = [item for item in self.parser.elements if item[1] == "surprise"]
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0][0], "button")

    def test_existing_filter_and_browse_controls_remain_available(self):
        ids = {element_id for _, element_id, _ in self.parser.elements}
        for expected in ("q", "categories", "platform", "sort", "ready", "new",
                         "saved", "filters", "featured", "status", "grid", "more",
                         "detail", "trending", "trend-list", "view-trending"):
            self.assertIn(expected, ids)

    def test_all_existing_sort_modes_remain_available(self):
        values = self.parser.options["sort"]
        for expected in ("week", "added", "today", "month", "social", "stars", "updated"):
            self.assertIn(expected, values)

    def test_daily_trending_uses_catalog_view_module(self):
        self.assertLess(self.html.index('<script src="catalog-view.js"></script>'),
                        self.html.index('<script src="download-selection.js"></script>'))
        self.assertLess(self.html.index('<script src="download-selection.js"></script>'),
                        self.html.index('<script src="app.js"></script>'))
        self.assertIn("VibeCatalogView.trendingApps(apps)", self.js)
        self.assertIn("trendingMode.apply(pool)", self.js)
        self.assertIn("trendingMode.toggle()", self.js)
        self.assertIn("VibeDownloadSelection.bestFile", self.js)

    def test_about_and_generated_app_pages_keep_a_readable_column(self):
        self.assertRegex(self.css, r"\.about\s*\{[^}]*max-width:\s*760px")
        self.assertIn('<body class="about">', self.about_html)


if __name__ == "__main__":
    unittest.main()
