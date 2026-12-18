"""Upload a text PDF and a pictured page, then ask about what they say."""

from __future__ import annotations

import base64
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from rag.ocr_bitmap import read_image_text, render_text_png, text_from_visual
from rag.web import RagWebApp
from test_upload_ai import full_app, make_pdf


def _pdf_wrapping(png: bytes) -> bytes:
    """A PDF with no text operators and a PNG of the page inside it."""
    return b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n" + png + b"\n%%EOF\n"


class DocumentReadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app: RagWebApp = full_app()

    def test_text_pdf_is_indexed_and_answered(self):
        pdf = make_pdf([
            "Clinic note",
            "Patient Asha was prescribed amoxicillin 500 mg for five days.",
        ])
        status, body = self.app.upload({
            "session_id": "doc-read-text",
            "filename": "asha-note.pdf",
            "content_base64": base64.b64encode(pdf).decode(),
        })
        self.assertEqual(status, 200, body)
        self.assertTrue(body["ok"])
        self.assertFalse(body["needs_ocr"])
        status, answer = self.app.ask({
            "question": "What medicine was Asha prescribed?",
            "session_id": "doc-read-text",
            "source": "asha-note.pdf",
        })
        self.assertEqual(status, 200, answer)
        self.assertIn("amoxicillin", answer["answer"].lower())
        self.assertTrue(any(c.get("source") == "asha-note.pdf" for c in answer["citations"]))

    def test_picture_of_text_is_read_not_left_empty(self):
        png = render_text_png("INVOICE TOTAL 4821")
        self.assertIn("4821", read_image_text(png))
        status, body = self.app.upload({
            "session_id": "doc-read-image",
            "filename": "invoice.png",
            "content_base64": base64.b64encode(png).decode(),
        })
        self.assertEqual(status, 200, body)
        self.assertTrue(body["ok"], body)
        self.assertFalse(body["needs_ocr"])
        status, answer = self.app.ask({
            "question": "What is the invoice total?",
            "session_id": "doc-read-image",
            "source": body["document"]["source"],
        })
        self.assertEqual(status, 200, answer)
        self.assertIn("4821", answer["answer"])

    def test_scanned_pdf_uses_the_embedded_page_picture(self):
        png = render_text_png("SCANNED POLICY 77")
        pdf = _pdf_wrapping(png)
        self.assertIn("77", text_from_visual(pdf))
        status, body = self.app.upload({
            "session_id": "doc-read-scan",
            "filename": "policy-scan.pdf",
            "content_base64": base64.b64encode(pdf).decode(),
        })
        self.assertEqual(status, 200, body)
        self.assertTrue(body["ok"], body)
        status, answer = self.app.ask({
            "question": "Which policy number is on the scan?",
            "session_id": "doc-read-scan",
            "source": body["document"]["source"],
        })
        self.assertEqual(status, 200, answer)
        self.assertIn("77", answer["answer"])

    def test_blank_photo_says_it_could_not_be_read(self):
        status, body = self.app.upload({
            "session_id": "doc-read-blank",
            "filename": "blank.png",
            "content_base64": base64.b64encode(b"\x89PNG\r\n\x1a\nnot-a-real-png").decode(),
        })
        self.assertEqual(status, 200)
        self.assertFalse(body["ok"])
        self.assertTrue(body["needs_ocr"])
        self.assertIn("No text could be read", body["message"])


if __name__ == "__main__":
    unittest.main()
