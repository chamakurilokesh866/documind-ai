"""v16: document studio - renderers, templates, drafting, intent, HTTP."""

import csv
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
import zipfile
from html.parser import HTMLParser
from http.server import ThreadingHTTPServer
from xml.etree import ElementTree as ET

from rag.studio import service as studio_service
from rag.studio.doc import (Doc, doc_from_obj, markdown_to_blocks,
                            parse_json_object, spans, to_markdown)
from rag.studio.drafts import draft_message, fallback_draft, purpose_of, recipient_of
from rag.studio.generate import generate_document
from rag.studio.intent import detect_intent
from rag.studio.pdf import reorder_indic, render_pdf
from rag.studio.render import render
from rag.studio.service import Studio
from rag.studio.store import FileStore
from rag.studio.templates import FORMAT_ORDER, TEMPLATE_ORDER, fallback_doc
from rag.studio.ttf import load_font
from rag.studio import webhooks
from tests.test_v4 import full_app

PDFTOTEXT = shutil.which("pdftotext")

AI_JSON = json.dumps({
    "title": "UPI in India", "subtitle": "Digital payments explained",
    "sections": [
        {"heading": "Overview", "blocks": [
            {"type": "paragraph", "text": "UPI lets people pay **instantly** from a phone."},
            {"type": "bullets", "items": ["Free for users", "Works 24x7"]}]},
        {"heading": "Growth", "blocks": [
            {"type": "table", "columns": ["Year", "Transactions (bn)", "Value (₹ lakh crore)"],
             "rows": [["2022", "74", "126"], ["2023", "117", "182"], ["2024", "172", "247"]]}]},
        {"heading": "How to use", "blocks": [{"type": "numbered", "items": ["Install an app", "Link bank", "Pay"]}]},
        {"heading": "Safety", "blocks": [{"type": "quote", "text": "Never share your UPI PIN."}]},
        {"heading": "Costs", "blocks": [{"type": "kv", "pairs": [["P2P", "Free"], ["P2M", "Free for most"]]}]},
        {"heading": "Conclusion", "blocks": [{"type": "paragraph", "text": "UPI changed payments in India."}]},
    ]})

INDIC_DOC = Doc(title="यूपीआई रिपोर्ट", template="notes", language="hi",
                subtitle="తెలుగు మరియు हिन्दी", blocks=[
                    {"type": "heading", "level": 1, "text": "परिचय"},
                    {"type": "paragraph", "text": "यूपीआई भारत की **तत्काल** भुगतान प्रणाली है। ₹500"},
                    {"type": "heading", "level": 1, "text": "తెలుగు"},
                    {"type": "paragraph", "text": "యూపీఐ తక్షణ చెల్లింపు వ్యవస్థ."},
                    {"type": "bullets", "items": ["தமிழ்: பணம்", "ಕನ್ನಡ: ಪಾವತಿ", "മലയാളം", "বাংলা", "ગુજરાતી", "ਪੰਜਾਬੀ", "ଓଡ଼ିଆ"]},
                    {"type": "table", "columns": ["भाषा", "शब्द"], "rows": [["తెలుగు", "చెల్లింపు"]]},
                ])


def ai_doc(template="report"):
    return doc_from_obj(json.loads(AI_JSON), template=template, language="en", fallback_title="x")


def pdf_text(data: bytes) -> str:
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as fh:
        fh.write(data)
        path = fh.name
    try:
        return subprocess.run([PDFTOTEXT, "-enc", "UTF-8", path, "-"], capture_output=True,
                              timeout=30, check=True).stdout.decode("utf-8")
    finally:
        os.unlink(path)


def check_pdf_structure(test, data: bytes):
    test.assertTrue(data.startswith(b"%PDF-1.7"))
    test.assertTrue(data.rstrip().endswith(b"%%EOF"))
    xref = int(re.search(rb"startxref\s+(\d+)", data).group(1))
    test.assertEqual(data[xref:xref + 4], b"xref")
    table = data[xref:].split(b"trailer")[0].split(b"\n")
    count = int(table[1].split()[1])
    for oid in range(1, count):
        off = int(table[2 + oid][:10])
        test.assertTrue(data[off:].startswith(f"{oid} 0 obj".encode()), oid)


def check_ooxml(test, data: bytes, required: list[str]):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        test.assertIsNone(z.testzip())
        names = z.namelist()
        for part in required:
            test.assertIn(part, names)
        ct = ET.fromstring(z.read("[Content_Types].xml"))
        overrides = {o.get("PartName") for o in ct}
        for name in names:
            if name.endswith(".xml") or name.endswith(".rels"):
                ET.fromstring(z.read(name))  # well-formed
            if name.endswith(".xml") and not name.startswith("[") and "_rels" not in name:
                test.assertIn("/" + name, overrides, name)
        for rels in [n for n in names if n.endswith(".rels")]:
            base = rels.replace("_rels/", "").replace(".rels", "")
            folder = os.path.dirname(base)
            for rel in ET.fromstring(z.read(rels)):
                target = rel.get("Target")
                if rel.get("TargetMode") == "External":
                    continue
                path = os.path.normpath(os.path.join(folder, target)).lstrip("/")
                test.assertIn(path, names, f"{rels} -> {target}")
        return {n: z.read(n) for n in names}


class _HTMLCheck(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []
        self.scripts = 0

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        if tag == "script":
            self.scripts += 1


class RendererTests(unittest.TestCase):
    def test_every_template_every_format_is_valid(self):
        for template in TEMPLATE_ORDER:
            for doc in (fallback_doc(template, "make a report on UPI payments in India"),
                        ai_doc(template)):
                for fmt in FORMAT_ORDER:
                    data = render(doc, fmt)
                    self.assertGreater(len(data), 30, (template, fmt))
                    if fmt == "pdf":
                        check_pdf_structure(self, data)
                    elif fmt == "docx":
                        check_ooxml(self, data, ["word/document.xml", "word/styles.xml",
                                                 "word/numbering.xml", "word/footer1.xml"])
                    elif fmt == "pptx":
                        check_ooxml(self, data, ["ppt/presentation.xml", "ppt/slides/slide1.xml",
                                                 "ppt/theme/theme1.xml"])
                    elif fmt == "xlsx":
                        check_ooxml(self, data, ["xl/workbook.xml", "xl/worksheets/sheet1.xml",
                                                 "xl/styles.xml"])
                    elif fmt == "csv":
                        rows = list(csv.reader(io.StringIO(data.decode("utf-8-sig"))))
                        self.assertTrue(rows)
                    elif fmt == "html":
                        p = _HTMLCheck()
                        p.feed(data.decode("utf-8"))
                        self.assertIn("main", p.tags)
                        self.assertEqual(p.scripts, 0)
                    elif fmt == "md":
                        self.assertTrue(data.decode().startswith("# "))

    @unittest.skipUnless(PDFTOTEXT, "pdftotext (poppler) not installed")
    def test_pdf_text_extracts_with_toc_and_page_numbers(self):
        text = pdf_text(render_pdf(ai_doc("report")))
        self.assertIn("UPI in India", text)
        self.assertIn("Contents", text)
        self.assertIn("Transactions (bn)", text)
        self.assertIn("Never share your UPI PIN.", text)
        self.assertRegex(text, r"Page 2 of \d")
        self.assertIn("₹", text)

    @unittest.skipUnless(PDFTOTEXT, "pdftotext (poppler) not installed")
    def test_pdf_indian_scripts_embed_and_extract(self):
        data = render_pdf(INDIC_DOC)
        self.assertIn(b"/FontFile2", data)
        self.assertIn(b"NotoSansTelugu", data)
        self.assertIn(b"NotoSansDevanagari", data)
        text = pdf_text(data)
        for word in ("యూపీఐ", "తెలుగు", "भुगतान", "ಪಾವತಿ", "₹500", "पृष्ठ 1 / 1"):
            self.assertIn(word, text)

    def test_bundled_fonts_cover_indian_scripts(self):
        samples = {"NotoSans-Regular": "Aa₹•", "NotoSansDevanagari-Regular": "क",
                   "NotoSansTelugu-Regular": "క", "NotoSansTamil-Regular": "க",
                   "NotoSansKannada-Regular": "ಕ", "NotoSansMalayalam-Regular": "ക",
                   "NotoSansBengali-Regular": "ক", "NotoSansGujarati-Regular": "ક",
                   "NotoSansGurmukhi-Regular": "ਕ", "NotoSansOriya-Regular": "କ"}
        for name, chars in samples.items():
            font = load_font(name)
            self.assertIsNotNone(font, name)
            for ch in chars:
                self.assertTrue(font.has(ch), (name, ch))

    def test_font_subset_is_small_and_parseable(self):
        font = load_font("NotoSans-Regular")
        sub = font.subset({font.gid(c) for c in "Hello"})
        self.assertLess(len(sub), len(font.data) / 5)
        self.assertEqual(sub[:4], b"\x00\x01\x00\x00")

    def test_basic_indic_reordering(self):
        self.assertEqual(reorder_indic("कि"), "िक")
        self.assertEqual(reorder_indic("स्कि"), "िस्क")
        self.assertEqual(reorder_indic("கொ"), "ெகா")

    def test_docx_has_headings_toc_tables_and_page_field(self):
        parts = check_ooxml(self, render(ai_doc("report"), "docx"), ["word/document.xml"])
        xml = parts["word/document.xml"].decode()
        self.assertIn('w:val="Heading1"', xml)
        self.assertIn("TOC \\o", xml)
        self.assertIn("<w:tbl>", xml)
        self.assertIn("<w:tblHeader/>", xml)
        self.assertIn("NUMPAGES", parts["word/footer1.xml"].decode())

    def test_pptx_has_title_agenda_table_and_closing(self):
        parts = check_ooxml(self, render(ai_doc("proposal"), "pptx"), ["ppt/presentation.xml"])
        slides = sorted(n for n in parts if re.match(r"ppt/slides/slide\d+\.xml$", n))
        self.assertGreaterEqual(len(slides), 6)
        joined = b"".join(parts[s] for s in slides).decode()
        self.assertIn("Agenda", joined)
        self.assertIn("<a:tbl>", joined)
        self.assertIn("Thank you", joined)

    def test_xlsx_numbers_are_numeric(self):
        parts = check_ooxml(self, render(ai_doc(), "xlsx"), ["xl/workbook.xml"])
        sheet = parts["xl/worksheets/sheet1.xml"].decode()
        self.assertIn("<v>117</v>", sheet)
        self.assertIn('state="frozen"', sheet)
        self.assertIn("autoFilter", sheet)

    def test_csv_utf8_bom_and_indic(self):
        data = render(INDIC_DOC, "csv")
        self.assertTrue(data.startswith("\ufeff".encode()))
        self.assertIn("చెల్లింపు", data.decode("utf-8-sig"))


class ModelTests(unittest.TestCase):
    def test_markdown_reply_becomes_blocks(self):
        blocks = markdown_to_blocks("# Title\n\nIntro **bold**.\n\n## Part\n- a\n- b\n\n1. one\n2. two\n\n"
                                    "| A | B |\n|---|---|\n| 1 | 2 |\n\n> note")
        kinds = [b["type"] for b in blocks]
        self.assertEqual(kinds, ["heading", "paragraph", "heading", "bullets", "numbered", "table", "quote"])

    def test_parse_json_tolerates_fences_and_prose(self):
        self.assertEqual(parse_json_object('Sure!\n```json\n{"a": 1,}\n```')["a"], 1)
        self.assertEqual(parse_json_object('x {"b": {"c": "}"}} y')["b"]["c"], "}")
        self.assertIsNone(parse_json_object("no json here"))

    def test_spans_bold(self):
        self.assertEqual(spans("a **b** c"), [("a ", False), ("b", True), (" c", False)])

    def test_markdown_export_roundtrip(self):
        md = to_markdown(ai_doc())
        self.assertIn("| Year |", md)
        self.assertIn("1. Install an app", md)


class GenerateTests(unittest.TestCase):
    def test_ai_json(self):
        doc = generate_document("report on UPI", llm=lambda m: AI_JSON)
        self.assertEqual(doc.source, "ai")
        self.assertEqual(doc.title, "UPI in India")

    def test_ai_markdown_reply(self):
        doc = generate_document("notes on UPI", template="notes",
                                llm=lambda m: "# UPI notes\n\n## What\nUPI is fast.\n\n- one\n- two")
        self.assertEqual(doc.title, "UPI notes")
        self.assertEqual(doc.source, "ai")

    def test_llm_failure_falls_back_to_template(self):
        def boom(_m):
            raise RuntimeError("quota_exceeded")
        for template in TEMPLATE_ORDER:
            doc = generate_document("make a document about solar energy", template=template, llm=boom)
            self.assertEqual(doc.source, "template")
            self.assertTrue(doc.blocks)
            self.assertTrue(doc.notes)

    def test_prompt_includes_language_and_sources(self):
        seen = {}

        def capture(messages):
            seen["m"] = messages
            return AI_JSON
        generate_document("report", language="te", source_text="Uploaded fact XYZ.", llm=capture)
        content = seen["m"][1]["content"]
        self.assertIn("Telugu", content)
        self.assertIn("Uploaded fact XYZ.", content)


class DraftTests(unittest.TestCase):
    def test_recipient_and_purpose(self):
        p = "draft an email to my manager asking for leave on Friday"
        self.assertEqual(recipient_of(p), "Manager")
        self.assertEqual(purpose_of(p), "asking for leave on Friday")

    def test_fallback_email_has_subject_and_never_sends(self):
        d = draft_message("draft an email to my manager asking for leave on Friday",
                          llm=lambda m: (_ for _ in ()).throw(RuntimeError("timeout")))
        self.assertEqual(d["source"], "template")
        self.assertIn("leave on Friday", d["subject"])
        self.assertFalse(d["sent"])
        self.assertTrue(d["links"]["mailto"].startswith("mailto:?subject="))

    def test_ai_draft_json_and_mailto_to(self):
        d = draft_message("email ravi@example.com about the meeting", kind="email",
                          llm=lambda m: '{"subject": "Meeting", "body": "Hi Ravi,\\nSee you."}')
        self.assertEqual(d["subject"], "Meeting")
        self.assertTrue(d["links"]["mailto"].startswith("mailto:ravi%40example.com?"))

    def test_whatsapp_and_linkedin_have_no_subject(self):
        for kind in ("whatsapp", "sms", "linkedin"):
            d = draft_message("write a message to my friend about the trip", kind=kind,
                              llm=lambda m: '{"subject": "X", "body": "Hello!"}')
            self.assertEqual(d["subject"], "")
        self.assertIn("wa.me", draft_message("hi", kind="whatsapp", llm=lambda m: "Hello there friend")["links"]["whatsapp"])

    def test_indian_language_fallbacks(self):
        for lang, word in (("hi", "धन्यवाद"), ("te", "ధన్యవాదాలు"), ("ta", "நன்றி"),
                           ("kn", "ಧನ್ಯವಾದಗಳು"), ("ml", "നന്ദി"), ("bn", "ধন্যবাদ"),
                           ("mr", "धन्यवाद"), ("gu", "આભાર"), ("pa", "ਧੰਨਵਾਦ")):
            d = fallback_draft("मेरे मैनेजर को ईमेल", kind="email", tone="formal", language=lang)
            self.assertIn(word, d["body"], lang)

    def test_tones_and_variant_prompt(self):
        seen = []
        draft_message("email to HR about salary slip", tone="short", variant=2,
                      llm=lambda m: seen.append(m) or '{"subject":"s","body":"b"}')
        text = seen[0][1]["content"]
        self.assertIn("very short", text)
        self.assertIn("alternative version #3", text)


class IntentTests(unittest.TestCase):
    CASES = {
        "make a PDF report on UPI payments in India": ("document", "report", "pdf"),
        "Create a resume for a data science student": ("document", "resume", "pdf"),
        "make a ppt on climate change": ("document", "report", "pptx"),
        "generate invoice for 3 laptops in excel": ("document", "invoice", "xlsx"),
        "prepare minutes of meeting for our sprint review": ("document", "meeting_minutes", "pdf"),
        "make notes on photosynthesis as a word file": ("document", "notes", "docx"),
        "UPI గురించి PDF రిపోర్ట్ తయారు చేయండి": ("document", "report", "pdf"),
        "write a cover letter for a Werkstudent data role": ("document", "cover_letter", "pdf"),
    }
    DRAFTS = {
        "draft an email to my manager asking for leave on Friday": "email",
        "write a whatsapp message wishing my friend happy birthday": "whatsapp",
        "write a linkedin post about my internship at Infosys": "linkedin",
        "write a leave letter to the principal": "letter",
        "मेरे मैनेजर को छुट्टी के लिए ईमेल लिखो": "email",
    }
    NONE = ["what is a pdf?", "explain machine learning", "how to write an email",
            "write a python function to reverse a string", "summarise my uploaded document",
            "give me a bug report template", "hello"]

    def test_documents(self):
        for text, (kind, template, fmt) in self.CASES.items():
            got = detect_intent(text)
            self.assertIsNotNone(got, text)
            self.assertEqual((got["kind"], got["template"], got["format"]), (kind, template, fmt), text)

    def test_drafts(self):
        for text, kind in self.DRAFTS.items():
            got = detect_intent(text)
            self.assertEqual((got["kind"], got["draft_kind"]), ("draft", kind), text)

    def test_normal_chat_is_untouched(self):
        for text in self.NONE:
            self.assertIsNone(detect_intent(text), text)

    def test_language_detection(self):
        self.assertEqual(detect_intent("UPI గురించి PDF రిపోర్ట్ తయారు చేయండి")["language"], "te")
        self.assertEqual(detect_intent("make a pdf report on UPI in Hindi")["language"], "hi")


class StoreTests(unittest.TestCase):
    def test_ttl_cleanup_and_caps(self):
        root = tempfile.mkdtemp()
        store = FileStore(root, ttl_seconds=60, max_files=3)
        items = [store.put(b"x" * 10, filename=f"{i}.txt", mime="text/plain") for i in range(5)]
        self.assertEqual(len(os.listdir(root)), 3)
        self.assertIsNone(store.get(items[0].file_id))
        self.assertIsNotNone(store.get(items[-1].file_id))
        store.cleanup(now=time.time() + 120)
        self.assertIsNone(store.get(items[-1].file_id))
        self.assertEqual(os.listdir(root), [])
        self.assertIsNone(store.get("../../etc/passwd"))
        shutil.rmtree(root, ignore_errors=True)


class ServiceAndHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.prev = studio_service._DEFAULT
        studio_service._DEFAULT = Studio(store=FileStore(cls.tmp), llm=lambda m: AI_JSON)
        from rag.web import make_handler
        cls.app = full_app()
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(cls.app))
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        studio_service._DEFAULT = cls.prev
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def req(self, path, body=None, headers=None):
        data = json.dumps(body).encode() if body is not None else None
        r = urllib.request.Request(self.base + path, data=data, method="POST" if body is not None else "GET",
                                   headers={"Content-Type": "application/json", **(headers or {})})
        try:
            with urllib.request.urlopen(r, timeout=30) as resp:
                return resp.status, resp.headers, resp.read()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.headers, exc.read()

    def test_ui_loads_studio_assets(self):
        status, _h, body = self.req("/")
        self.assertEqual(status, 200)
        self.assertIn(b"/static/studio.js", body)
        self.assertIn(b"/static/studio.css", body)
        status, h, js = self.req("/static/studio.js")
        self.assertEqual(status, 200)
        self.assertIn("javascript", h["Content-Type"])
        self.assertNotIn(b"innerHTML", js)
        status, _h, classic = self.req("/classic")
        self.assertNotIn(b"/static/studio.js", classic)

    def test_document_flow_and_downloads(self):
        status, _h, raw = self.req("/api/studio/document", {"prompt": "make a pdf report on UPI"},
                                   {"X-DocuMind-Request": "1"})
        self.assertEqual(status, 200, raw)
        doc = json.loads(raw)["document"]
        self.assertEqual(doc["primary"], "pdf")
        self.assertEqual([f["format"] for f in doc["files"]], list(FORMAT_ORDER))
        for f in doc["files"]:
            status, h, data = self.req(f["url"])
            self.assertEqual(status, 200, f)
            self.assertEqual(h["Content-Type"], f["mime"])
            self.assertIn("attachment;", h["Content-Disposition"])
            self.assertIn(f["filename"].split(".")[-1], h["Content-Disposition"])
            self.assertEqual(len(data), f["size"])
            self.assertEqual(h["Cache-Control"], "no-store")
        html = [f for f in doc["files"] if f["format"] == "html"][0]
        status, h, _ = self.req(html["url"] + "?inline=1")
        self.assertTrue(h["Content-Disposition"].startswith("inline;"))
        status, _h, raw = self.req("/api/download/doesnotexist1234567890")
        self.assertEqual(status, 404)

    def test_document_uses_session_uploads(self):
        sid = "studio-test-session-1"
        status, body = self.app.upload({"session_id": sid, "filename": "notes.txt",
                                        "text": "Ramagundam solar plant produces 100 MW of power."})
        self.assertEqual(status, 200, body)
        seen = {}

        def capture(messages):
            seen["m"] = messages
            return AI_JSON
        st = Studio(store=FileStore(tempfile.mkdtemp()), llm=capture)
        status, body = st.document({"prompt": "make a report from my notes", "session_id": sid},
                                   app=self.app)
        self.assertEqual(status, 200)
        self.assertIn("Ramagundam", seen["m"][1]["content"])
        self.assertIn("notes.txt", body["document"]["sources_used"])

    def test_draft_and_intent_endpoints(self):
        status, _h, raw = self.req("/api/studio/draft", {"prompt": "draft an email to my manager about leave"},
                                   {"X-DocuMind-Request": "1"})
        self.assertEqual(status, 200, raw)
        draft = json.loads(raw)["draft"]
        self.assertFalse(draft["sent"])
        status, _h, raw = self.req("/api/studio/intent", {"text": "make a ppt on India's space missions"})
        self.assertEqual(json.loads(raw)["intent"]["format"], "pptx")
        status, _h, raw = self.req("/api/studio/intent", {"text": "what is UPI?"})
        self.assertIsNone(json.loads(raw)["intent"])
        status, _h, raw = self.req("/api/studio/meta")
        meta = json.loads(raw)
        self.assertEqual(len(meta["templates"]), 10)
        self.assertFalse(meta["auto_send"])

    def test_validation(self):
        st = Studio(store=FileStore(tempfile.mkdtemp()), llm=lambda m: AI_JSON)
        self.assertEqual(st.document({})[0], 400)
        self.assertEqual(st.document({"prompt": "x", "template": "nope"})[0], 400)
        self.assertEqual(st.document({"prompt": "x", "format": "exe"})[0], 400)
        self.assertEqual(st.draft({"prompt": "x", "kind": "fax"})[0], 400)
        self.assertEqual(st.draft({"prompt": "x" * 5000})[0], 400)
        status, body = st.document({"prompt": "", "doc": {"title": "Letter", "blocks": [{"type": "paragraph", "text": "Hi"}]},
                                    "template": "letter_formal"})
        self.assertEqual(status, 200)

    def test_content_disposition_is_safe(self):
        cd = webhooks._disposition("यूपीआई रिपोर्ट.pdf", False)
        self.assertTrue(cd.startswith('attachment; filename="'))
        self.assertIn("filename*=UTF-8''", cd)
        self.assertNotIn("\n", cd)



class InjectTests(unittest.TestCase):
    def test_injected_script_tag_is_closed(self):
        from rag.studio import webhooks
        page = webhooks.inject('<html><head></head><body><script src="/static/india.js" defer><\/script></body></html>')
        self.assertIn('<script src="/static/studio.js" defer><\/script>', page)
        self.assertNotIn('<' + chr(92) + '/script>', page)

if __name__ == "__main__":
    unittest.main()
