"""India-first UI: generated images are large, downloadable and persist."""

import re
import subprocess
import shutil
import unittest

from rag.ui_india import INDIA_CSS, INDIA_JS


class IndiaGeneratedImagesTest(unittest.TestCase):
    def test_generated_images_large_and_responsive(self):
        self.assertIn('generated ? "gallery generated-gallery" : "gallery"',
                      INDIA_JS)
        rule = INDIA_CSS.split(".gallery.generated-gallery figure{")[1]
        self.assertIn("width:min(512px,100%)", rule.split("}")[0])
        img = INDIA_CSS.split(".gallery.generated-gallery img{")[1]
        self.assertIn("max-height:min(512px,75vh)", img.split("}")[0])
        self.assertIn("object-fit:contain", img.split("}")[0])

    def test_download_button(self):
        # v15.1: the Download text button is replaced by a round download
        # arrow overlaid at the image's top-right corner.
        self.assertNotIn('el("a", "img-download", "Download")', INDIA_JS)
        self.assertIn('dl.setAttribute("aria-label", "Download image")', INDIA_JS)
        self.assertIn("dl.download = downloadName(", INDIA_JS)
        self.assertIn(".img-actions{position:absolute;top:8px;right:8px", INDIA_CSS)

    def test_reply_arrow_attaches_image_as_context(self):
        self.assertIn('reply.setAttribute("aria-label", "Reply to this image")', INDIA_JS)
        self.assertIn("function setReplyImage(", INDIA_JS)
        self.assertIn("if (replyImage) v = replyQuestion(v);", INDIA_JS)
        self.assertIn('"generate an image of " + subject + ". Edit: " + text', INDIA_JS)
        self.assertIn(".reply-image-chip{", INDIA_CSS)

    def test_images_persist_by_reference_not_base64(self):
        # Saved chats keep a small idb: reference; the image itself
        # goes to IndexedDB, so localStorage stays small and the image
        # is still there when the chat is reopened.
        self.assertIn('x.url = "idb:" + key', INDIA_JS)
        self.assertIn('indexedDB.open("dmi_images", 1)', INDIA_JS)
        self.assertIn("idbGetImage(ref)", INDIA_JS)
        # Fallback when IndexedDB is unavailable: compressed thumbnail.
        self.assertIn('c.toDataURL("image/jpeg", 0.72)', INDIA_JS)
        # Quota fallback when saving chats.
        self.assertIn("withoutStoredImages(state.chats)", INDIA_JS)
        self.assertIn("This generated image is no longer saved", INDIA_JS)

    def test_history_is_role_and_text_only(self):
        block = INDIA_JS.split("function historyTurns()")[1].split("\n}")[0]
        self.assertIn("role: t.role", block)
        self.assertIn("content:", block)
        self.assertNotIn("generated_images", block)
        self.assertNotIn("images", block.replace("historyTurns", ""))

    def test_javascript_syntax(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node not installed")
        with open("/tmp/india_ui_check.js", "w", encoding="utf-8") as fh:
            fh.write(INDIA_JS)
        res = subprocess.run([node, "--check", "/tmp/india_ui_check.js"],
                             capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, res.stderr)


if __name__ == "__main__":
    unittest.main()
