"""v15 India-first UI: routes, CSP-safe markup, XSS-safe rendering."""

import os
import re
import unittest
from unittest import mock

from rag import web
from rag.ui import INDEX_HTML
from rag.ui_india import INDIA_CSS, INDIA_HTML, INDIA_JS


class IndiaUiMarkupTest(unittest.TestCase):
    def test_brand_and_assets_are_same_origin(self):
        self.assertIn("DocuMind AI", INDIA_HTML)
        self.assertIn('href="/static/india.css"', INDIA_HTML)
        self.assertIn('src="/static/india.js"', INDIA_HTML)
        self.assertIn("/classic", INDIA_HTML)

    def test_no_inline_script_or_handlers(self):
        scripts = re.findall(r"<script\b[^>]*>(.*?)</script>", INDIA_HTML, re.S)
        self.assertEqual(scripts, [""])  # only the external, empty tag
        self.assertNotRegex(INDIA_HTML, r"\son[a-z]+\s*=")

    def test_script_never_uses_html_sinks(self):
        for sink in ("innerHTML", "outerHTML", "insertAdjacentHTML",
                     "document.write", "eval(", "new Function"):
            self.assertNotIn(sink, INDIA_JS, sink)
        self.assertIn("textContent", INDIA_JS)
        self.assertIn("safeHref", INDIA_JS)  # http(s)-only links

    def test_api_contract_fields(self):
        for needle in ('"/api/ask/stream"', '"/api/ask"', '"/api/upload"',
                       '"/api/export"', '"/api/feedback"', '"/api/xray"',
                       '"/api/cv-match"', '"/api/exam"', '"X-DocuMind-Request"',
                       "reply_language", "session_id", "history"):
            self.assertIn(needle, INDIA_JS, needle)

    def test_india_first_language_order_and_fonts(self):
        codes = re.findall(r'\{ code: "([a-z]{2})"', INDIA_JS)
        self.assertEqual(codes[0], "en")
        self.assertEqual(codes[-1], "de")  # German last
        for code in ("hi", "te", "ta", "kn", "ml", "bn", "gu", "pa", "or"):
            self.assertIn(code, codes)
        for font in ("Noto Sans Devanagari", "Noto Sans Telugu", "Noto Sans Tamil",
                     "Noto Sans Kannada", "Noto Sans Malayalam", "Noto Sans Bengali",
                     "Noto Sans Gujarati", "Noto Sans Gurmukhi", "Noto Sans Oriya"):
            self.assertIn(font, INDIA_CSS, font)
        self.assertIn('[data-theme="dark"]', INDIA_CSS)
        self.assertIn("max-width:480px", INDIA_CSS)

    def test_default_page_switch(self):
        with mock.patch.dict(os.environ, {"DOCUMIND_UI": ""}):
            self.assertIs(web._default_page(), INDIA_HTML)
        with mock.patch.dict(os.environ, {"DOCUMIND_UI": "classic"}):
            self.assertIs(web._default_page(), INDEX_HTML)


if __name__ == "__main__":
    unittest.main()
