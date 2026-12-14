"""Tests for uploads (PDF/DOCX/sessions), OCR flag and BYOK AI key."""

import base64
import io
import json
import unittest
import urllib.error
import zipfile
import zlib
from pathlib import Path
from unittest import mock

from rag.answer import test_llm_connection, validate_llm_config
from rag.ingest import ingest_many
from rag.retrieval import HybridRetriever
from rag.uploads import (
    UploadError,
    extract_docx_text,
    extract_pdf_text,
    extract_upload_text,
    safe_filename,
)
from rag.web import RagWebApp

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "data" / "corpus"
DATASETS = ROOT / "data" / "datasets"
SECRET = "sk-test-secret-key-1234567890"


def make_pdf(lines: list[str], *, compress: bool = True) -> bytes:
    """Build a minimal one-page PDF with a text content stream."""
    ops = ["BT /F1 12 Tf 72 720 Td"]
    for i, line in enumerate(lines):
        escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        if i:
            ops.append("0 -16 Td")
        ops.append(f"({escaped}) Tj")
    ops.append("ET")
    stream = "\n".join(ops).encode("cp1252")
    if compress:
        stream_data = zlib.compress(stream)
        filter_part = " /Filter /FlateDecode"
    else:
        stream_data = stream
        filter_part = ""
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(stream_data)).encode() + filter_part.encode()
        + b" >>\nstream\n" + stream_data + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode()
    out += b"0000000000 65535 f \n"
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref}\n%%EOF\n"
    ).encode()
    return bytes(out)


def make_docx(paragraphs: list[str]) -> bytes:
    body = "".join(
        f"<w:p><w:r><w:t>{p}</w:t></w:r></w:p>" for p in paragraphs
    )
    document = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{body}</w:body></w:document>"
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("word/document.xml", document)
    return buffer.getvalue()


def full_app() -> RagWebApp:
    return RagWebApp(
        HybridRetriever(ingest_many([(CORPUS, "corpus"), (DATASETS, "dataset")]))
    )


class TestExtraction(unittest.TestCase):
    def test_pdf_flatedecode_tj(self):
        pdf = make_pdf([
            "Lokesh Chamakuri CV",
            "Data Science student in Berlin with Python and SQL skills.",
        ])
        text = extract_pdf_text(pdf)
        self.assertIn("Lokesh Chamakuri CV", text)
        self.assertIn("Python and SQL", text)

    def test_pdf_uncompressed_and_escapes(self):
        pdf = make_pdf(["Skills (advanced): Python"], compress=False)
        self.assertIn("Skills (advanced): Python", extract_pdf_text(pdf))

    def test_scanned_pdf_yields_no_text(self):
        # A PDF whose only stream is an image-like blob: no BT text.
        pdf = make_pdf([])
        self.assertEqual(extract_pdf_text(pdf).strip(), "")

    def test_not_a_pdf(self):
        with self.assertRaises(UploadError):
            extract_pdf_text(b"hello")

    def test_docx_extraction(self):
        docx = make_docx(["Jane Doe", "Experience: Data Analyst, Berlin."])
        text = extract_docx_text(docx)
        self.assertIn("Jane Doe", text)
        self.assertIn("Data Analyst", text)

    def test_text_formats_and_unsupported(self):
        self.assertIn("hello", extract_upload_text("a.txt", b"hello world"))
        csv_text = extract_upload_text("a.csv", b"name,skill\nLokesh,Python\n")
        self.assertIn("skill: Python", csv_text)
        self.assertEqual(extract_upload_text("scan.png", b"\x89PNG"), "")
        with self.assertRaises(UploadError):
            extract_upload_text("a.exe", b"MZ")

    def test_safe_filename(self):
        self.assertEqual(safe_filename("../../etc/passwd.txt"), "passwd.txt")
        self.assertEqual(safe_filename("My CV (2026).pdf"), "My CV (2026).pdf")
        with self.assertRaises(UploadError):
            safe_filename("")


class TestUploadSessionFlow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = full_app()

    def test_upload_pdf_then_ask_cites_it(self):
        pdf = make_pdf([
            "Priya Sharma CV",
            "Priya Sharma is a data analyst skilled in Python, SQL and Power BI.",
            "She studied Data Science in Berlin and speaks English and German.",
        ])
        status, body = self.app.upload({
            "session_id": "test-session-1",
            "filename": "priya-cv.pdf",
            "content_base64": base64.b64encode(pdf).decode(),
        })
        self.assertEqual(status, 200)
        self.assertTrue(body["ok"])
        self.assertEqual(body["document"]["source"], "priya-cv.pdf")

        status, sources = self.app.sources("test-session-1"), None
        self.assertEqual([d["source"] for d in status["uploads"]], ["priya-cv.pdf"])

        status, answer = self.app.ask({
            "question": "Which skills does Priya Sharma have in her CV?",
            "session_id": "test-session-1",
            "source": "__uploads__",
        })
        self.assertEqual(status, 200)
        self.assertFalse(answer["abstained"])
        self.assertIn("Python", answer["answer"])
        self.assertTrue(
            any(c["source"] == "priya-cv.pdf" for c in answer["citations"])
        )

    def test_session_isolation_and_clear(self):
        status, _ = self.app.upload({
            "session_id": "test-session-2",
            "filename": "notes.txt",
            "text": "The secret project codename is BlueFalcon.",
        })
        self.assertEqual(status, 200)
        # Another session must not see it.
        self.assertEqual(self.app.sources("other-session")["uploads"], [])
        status, body = self.app.clear_session("test-session-2")
        self.assertTrue(body["cleared"])
        self.assertEqual(self.app.sources("test-session-2")["uploads"], [])

    def test_scanned_pdf_needs_ocr_flag(self):
        status, body = self.app.upload({
            "session_id": "test-session-3",
            "filename": "scan.pdf",
            "content_base64": base64.b64encode(make_pdf([])).decode(),
        })
        self.assertEqual(status, 200)
        self.assertFalse(body["ok"])
        self.assertTrue(body["needs_ocr"])

    def test_image_upload_needs_ocr_flag(self):
        status, body = self.app.upload({
            "session_id": "test-session-3",
            "filename": "photo.png",
            "content_base64": base64.b64encode(b"\x89PNG\r\n").decode(),
        })
        self.assertTrue(body["needs_ocr"])

    def test_upload_validation(self):
        for payload in (
            {"session_id": "bad id!", "filename": "a.txt", "text": "x"},
            {"session_id": "test-session-4", "filename": "a.txt"},
            {"session_id": "test-session-4", "filename": "a.txt",
             "content_base64": "!!!not-base64!!!"},
            {"session_id": "test-session-4", "filename": "a.exe",
             "content_base64": base64.b64encode(b"MZ").decode()},
        ):
            with self.subTest(payload=payload):
                status, body = self.app.upload(payload)
                self.assertEqual(status, 400)
                self.assertIn("error", body)


class FakeResponse:
    def __init__(self, payload: dict):
        self._data = json.dumps(payload).encode()

    def read(self):
        return self._data

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class TestByokAi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = full_app()

    def test_validate_llm_config(self):
        config, error = validate_llm_config({
            "base_url": "https://integrate.api.nvidia.com/v1/",
            "model": "meta/llama-3.1-8b-instruct",
            "api_key": SECRET,
        })
        self.assertIsNone(error)
        self.assertEqual(config.base_url, "https://integrate.api.nvidia.com/v1")
        # http only for localhost
        _, error = validate_llm_config({
            "base_url": "http://api.example.com/v1", "model": "m", "api_key": SECRET,
        })
        self.assertIn("https", error)
        config, error = validate_llm_config({
            "base_url": "http://localhost:11434/v1", "model": "llama3", "api_key": "x",
        })
        self.assertIsNone(error)
        # empty = extractive, missing key with model = error
        self.assertEqual(validate_llm_config(None), (None, None))
        self.assertEqual(validate_llm_config({}), (None, None))
        _, error = validate_llm_config({"base_url": "https://x.example/v1", "model": "m"})
        self.assertIn("API key", error)
        # credentials in URL rejected
        _, error = validate_llm_config({
            "base_url": "https://user:pass@api.example.com/v1",
            "model": "m", "api_key": SECRET,
        })
        self.assertIsNotNone(error)

    def test_ask_with_ai_key_uses_provider_and_never_echoes_key(self):
        captured = {}

        def fake_urlopen(request, timeout=None):
            captured["url"] = request.full_url
            captured["auth"] = request.headers.get("Authorization")
            return FakeResponse({
                "choices": [{"message": {"content": "20 hours per week [1]."}}]
            })

        with mock.patch("rag.answer.urllib.request.urlopen", fake_urlopen):
            status, body = self.app.ask({
                "question": "How many hours per week can a Werkstudent work?",
                "llm": {
                    "base_url": "https://api.openai.com/v1",
                    "model": "gpt-4o-mini",
                    "api_key": SECRET,
                },
            })
        self.assertEqual(status, 200)
        self.assertEqual(body["mode"], "llm")
        self.assertIn("20 hours", body["answer"])
        self.assertEqual(captured["auth"], f"Bearer {SECRET}")
        self.assertNotIn(SECRET, json.dumps(body))

    def test_ai_failure_falls_back_to_extractive_without_key_leak(self):
        def failing_urlopen(request, timeout=None):
            raise urllib.error.URLError("boom")

        with mock.patch("rag.answer.urllib.request.urlopen", failing_urlopen):
            status, body = self.app.ask({
                "question": "How many hours per week can a Werkstudent work?",
                "llm": {
                    "base_url": "https://api.openai.com/v1",
                    "model": "gpt-4o-mini",
                    "api_key": SECRET,
                },
            })
        self.assertEqual(status, 200)
        self.assertEqual(body["mode"], "extractive")
        self.assertFalse(body["abstained"])
        self.assertIn("extractive", body["llm_error"])
        self.assertNotIn(SECRET, json.dumps(body))

    def test_test_key_endpoint_mocked(self):
        with mock.patch(
            "rag.answer.urllib.request.urlopen",
            lambda request, timeout=None: FakeResponse({"data": []}),
        ):
            status, body = self.app.test_key({"llm": {
                "base_url": "https://api.openai.com/v1",
                "model": "gpt-4o-mini",
                "api_key": SECRET,
            }})
        self.assertEqual(status, 200)
        self.assertTrue(body["ok"])
        self.assertNotIn(SECRET, json.dumps(body))

    def test_test_connection_rejected_key(self):
        config, _ = validate_llm_config({
            "base_url": "https://api.openai.com/v1",
            "model": "gpt-4o-mini",
            "api_key": SECRET,
        })

        def unauthorized(request, timeout=None):
            raise urllib.error.HTTPError(request.full_url, 401, "no", {}, None)

        with mock.patch("rag.answer.urllib.request.urlopen", unauthorized):
            ok, message = test_llm_connection(config)
        self.assertFalse(ok)
        self.assertIn("rejected", message)
        self.assertNotIn(SECRET, message)


if __name__ == "__main__":
    unittest.main()
