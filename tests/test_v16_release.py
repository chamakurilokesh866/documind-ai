"""v16 release: static delivery (ETag/304, versioned immutable assets, gzip),
readable web-link sources and icon-only answer actions."""

import gzip
import re
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from rag.core_features import weblink
from rag.ingest import ingest_many
from rag.retrieval import HybridRetriever
from rag.ui import INDEX_HTML
from rag.ui_india import INDIA_CSS, INDIA_JS
from rag.web import RagWebApp, make_handler

ROOT = Path(__file__).resolve().parent.parent


class StaticDeliveryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        retriever = HybridRetriever(ingest_many([(ROOT / "data" / "corpus", "corpus")]))
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(RagWebApp(retriever)))
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def get(self, path, headers=None):
        req = urllib.request.Request(self.base + path, headers=headers or {})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, dict(r.headers), r.read()
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers), e.read()

    def test_page_versions_assets_and_revalidates(self):
        status, headers, body = self.get("/")
        self.assertEqual(status, 200)
        page = body.decode("utf-8")
        for asset in ("india.js", "india.css", "features.js", "studio.js"):
            self.assertRegex(page, r"/static/" + re.escape(asset) + r"\?v=[0-9a-f]{10}")
        self.assertEqual(headers["Cache-Control"], "no-cache")
        status, _, body = self.get("/", {"If-None-Match": headers["ETag"]})
        self.assertEqual((status, body), (304, b""))

    def test_versioned_asset_is_immutable_and_gzipped(self):
        status, headers, body = self.get("/static/india.js?v=abc", {"Accept-Encoding": "gzip"})
        self.assertEqual(status, 200)
        self.assertIn("immutable", headers["Cache-Control"])
        self.assertEqual(headers["Content-Encoding"], "gzip")
        self.assertEqual(gzip.decompress(body).decode("utf-8"), INDIA_JS)
        status, headers, _ = self.get("/static/india.css")
        self.assertEqual(headers["Cache-Control"], "no-cache")
        status, _, body = self.get("/static/studio.js", {"Accept-Encoding": "gzip"})
        self.assertEqual(status, 200)
        self.assertTrue(len(INDIA_CSS) > 0)


class ReleaseUiTest(unittest.TestCase):
    def test_web_link_source_name_is_readable(self):
        self.assertEqual(weblink.source_name("https://www.pmkisan.gov.in/x", "PM-KISAN: Home"),
                         "PM-KISAN Home (pmkisan.gov.in).md")
        self.assertTrue(weblink.source_name("https://a.in/x", "").startswith("web-a-in-"))

    def test_icon_only_actions(self):
        self.assertIn("function iconBtn(", INDEX_HTML)
        self.assertNotIn('"⧉ Copy"', INDEX_HTML)
        self.assertNotIn('"🔊 Listen"', INDEX_HTML)
        self.assertNotIn('el("button", "copy-code", "Copy")', INDIA_JS)
        studio = (ROOT / "rag" / "studio" / "static" / "studio.js").read_text(encoding="utf-8")
        self.assertIn('iconOnly(btn("Regenerate"', studio)

    def test_markdown_tables_supported(self):
        self.assertIn('el("div", "table-wrap")', INDIA_JS)
        self.assertIn(".md .table-wrap", INDIA_CSS)


if __name__ == "__main__":
    unittest.main()
