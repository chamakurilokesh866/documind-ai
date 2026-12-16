"""v14.5: generated images get overlay icons (download arrow top-right,
reply arrow) instead of a Download text button; replying attaches the
image as context without sending image data."""
import unittest

from rag.ui import INDEX_HTML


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


if __name__ == "__main__":
    unittest.main()
