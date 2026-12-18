"""Android APK download popup, sidebar button and DOCUMIND_APK_URL override."""

import os
import re
import unittest
from unittest import mock

from rag import apk_download, web

DEFAULT = "https://github.com/chamakurilokesh866/documind-ai/releases/latest/download/documind-android.apk"


def href(page: str) -> str:
    m = re.search(r'id="apk-download" href="([^"]+)"', page)
    assert m, "download link missing"
    return m.group(1)


class ApkPopupMarkupTest(unittest.TestCase):
    def setUp(self):
        self.env = mock.patch.dict(os.environ, {}, clear=False)
        self.env.start()
        os.environ.pop("DOCUMIND_APK_URL", None)

    def tearDown(self):
        self.env.stop()

    def test_default_page_has_popup(self):
        page = web._rendered_page()
        for needle in (
            'id="apk-popup"',
            "Get Documind for Android",
            "Faster voice calls, instant mic access, and document chat on your phone.",
            "Download APK",
            "Not now",
            'id="apk-close"',
            "After downloading, tap the APK and allow installing from this source.",
            "Download Android APK",
            'id="apk-popup-js"',
        ):
            self.assertIn(needle, page, needle)
        self.assertEqual(href(page), DEFAULT)
        # popup starts hidden; JS decides whether to auto-show
        self.assertRegex(page, r'class="apk-popup" id="apk-popup" hidden')

    def test_classic_page_has_popup(self):
        from rag.ui import INDEX_HTML
        page = apk_download.inject(INDEX_HTML)
        self.assertIn('id="apk-popup"', page)
        self.assertEqual(href(page), DEFAULT)

    def test_env_override(self):
        os.environ["DOCUMIND_APK_URL"] = "https://cdn.example.com/releases/documind.apk"
        self.assertEqual(href(web._rendered_page()), "https://cdn.example.com/releases/documind.apk")

    def test_invalid_env_falls_back_to_default(self):
        for bad in ("javascript:alert(1)", "data:text/html,x", "/relative.apk", 'https://x.test/"><script>'):
            os.environ["DOCUMIND_APK_URL"] = bad
            self.assertEqual(apk_download.apk_url(), DEFAULT, bad)

    def test_override_is_html_escaped(self):
        os.environ["DOCUMIND_APK_URL"] = "https://x.test/a.apk?x=1&y=2"
        self.assertEqual(href(apk_download.inject("<html><body></body></html>")),
                         "https://x.test/a.apk?x=1&amp;y=2")

    def test_dismissal_memory_and_native_webview_guard(self):
        js = apk_download.snippet()
        self.assertIn("documind_apk_popup_dismissed_at", js)
        self.assertIn("localStorage", js)
        self.assertIn("7 * 24 * 60 * 60 * 1000", js)
        self.assertIn("inNativeApp()", js)
        self.assertIn("wv", js)
        self.assertIn("flutter_inappwebview", js)

    def test_injection_is_idempotent(self):
        once = apk_download.inject("<html><body>x</body></html>")
        self.assertEqual(apk_download.inject(once), once)
        self.assertEqual(once.count('id="apk-popup"'), 1)


if __name__ == "__main__":
    unittest.main()
