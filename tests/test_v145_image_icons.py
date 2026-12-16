"""v14.5: generated images get overlay icons (download arrow top-right,
reply arrow) instead of a Download text button; replying attaches the
image as context without sending image data."""
import unittest

from rag.ui import INDEX_HTML
from test_v144_image_generation import PNG


class ClassicImageIconsTest(unittest.TestCase):
    def test_download_button_replaced_by_overlay_arrow(self):
        self.assertNotIn('el("a", "dl", "⬇ Download image")', INDEX_HTML)
        self.assertIn('dl.setAttribute("aria-label", "Download image")', INDEX_HTML)
        self.assertIn(".img-actions{position:absolute;top:8px;right:8px", INDEX_HTML)

    def test_reply_arrow(self):
        self.assertIn('rp.setAttribute("aria-label", "Reply to this image")', INDEX_HTML)
        self.assertIn("if (replyImage) question = replyQuestion(question);", INDEX_HTML)
        self.assertIn('"generate an image of " + subject + ". Edit: " + text', INDEX_HTML)

    def test_no_html_sinks(self):
        self.assertNotIn(".innerHTML", INDEX_HTML)


class RealismAndNebulaTest(unittest.TestCase):
    def test_realism_suffix(self):
        from rag.imagegen import enhance_realism, REALISM_SUFFIX
        self.assertTrue(enhance_realism("a lion").endswith(REALISM_SUFFIX))
        self.assertEqual(enhance_realism("a cartoon lion"), "a cartoon lion")
        self.assertEqual(enhance_realism("a realistic lion"), "a realistic lion")

    def test_nebula_job_flow(self):
        import json
        from unittest import mock
        from rag import imagegen
        calls = []

        class R:
            def __init__(s, raw): s._raw = raw
            def read(s, n=-1): return s._raw
            def __enter__(s): return s
            def __exit__(s, *a): return False

        def fake(request, timeout=None):
            url = request.full_url
            calls.append(url)
            if url.endswith("/api/v1/generate"):
                body = json.loads(request.data)
                assert body["preset"] == "photo"
                return R(json.dumps({"status": "running", "job_id": "abc123"}).encode())
            if "/api/v1/jobs/abc123" in url:
                return R(json.dumps({"status": "done", "preset": "photo",
                    "image_url": "https://nebula.thetempleofdoom.com/r/abc123.png"}).encode())
            if url.endswith("/r/abc123.png"):
                return R(PNG)
            raise AssertionError(url)

        with mock.patch("rag.imagegen.urllib.request.urlopen", fake), \
                mock.patch.dict("os.environ", {"IMAGE_FALLBACKS": "nebula"}):
            for k in ("IMAGE_API_KEY", "NVIDIA_API_KEY", "IMAGE_PROVIDER"):
                pass
            res = imagegen._generate_nebula("a lion, " + imagegen.REALISM_SUFFIX, 60)
        self.assertEqual(res["provider"], "nebula")
        self.assertTrue(res["url"].startswith("data:image/png;base64,"))
        self.assertEqual(len(calls), 3)

    def test_nebula_rejects_foreign_image_url(self):
        import json
        from unittest import mock
        from rag import imagegen

        class R:
            def __init__(s, raw): s._raw = raw
            def read(s, n=-1): return s._raw
            def __enter__(s): return s
            def __exit__(s, *a): return False

        def fake(request, timeout=None):
            return R(json.dumps({"status": "done", "image_url": "https://evil.example/x.png"}).encode())

        with mock.patch("rag.imagegen.urllib.request.urlopen", fake):
            with self.assertRaises(imagegen.ImageGenError):
                imagegen._generate_nebula("a lion", 60)


if __name__ == "__main__":
    unittest.main()
