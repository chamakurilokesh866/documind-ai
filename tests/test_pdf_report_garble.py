import unittest
from rag.features import (build_report_sections, clean_report_text,
                          export_markdown, export_pdf, garbled_ratio,
                          is_garbled)
from rag.uploads import extract_upload_text
from tests.test_upload_ai import make_pdf

GARBLED = "???\"?? ???? ??? ???? 1278?4?1279 ??)?????0??)/???????:)?\n" * 6

class GarbleTests(unittest.TestCase):
    def test_detects_garbled(self):
        self.assertTrue(is_garbled(GARBLED))
        self.assertGreater(garbled_ratio(GARBLED), 0.08)
        self.assertFalse(is_garbled("The creator agreement sets payment terms clearly."))

    def test_clean_drops_garble_placeholders_template(self):
        text = GARBLED + "\nBenefits [observation] [impact]\nStart with a small, measurable first step.\nThe creator must deliver two videos every month for the brand campaign."
        out = clean_report_text(text)
        self.assertNotIn("???", out); self.assertNotIn("[observation]", out)
        self.assertNotIn("measurable first step", out)
        self.assertIn("two videos", out)

    def test_report_insufficient_honest_title_preserved(self):
        r = build_report_sections("Creator aggrement", GARBLED)
        self.assertEqual(r["title"], "Creator aggrement")
        self.assertFalse(r["sufficient"]); self.assertEqual(r["key_points"], [])
        self.assertIn("Not enough readable content", r["summary"])

    def test_report_real_content(self):
        content = ("The creator agreement requires the creator to publish two videos every month. "
                   "Payment of 50000 rupees is made within fifteen days of invoice approval. "
                   "Either party may terminate the agreement with thirty days written notice. "
                   "The brand receives usage rights for campaign content for twelve months.")
        r = build_report_sections("Creator aggrement", content)
        self.assertTrue(r["sufficient"]); self.assertTrue(r["key_points"])
        self.assertNotIn("[observation]", str(r))

    def test_exports_never_emit_garble_or_placeholders(self):
        md = export_markdown("Creator aggrement", GARBLED + "[observation]")
        self.assertNotIn("???", md); self.assertNotIn("[observation]", md)
        pdf = export_pdf("Creator aggrement", GARBLED)
        self.assertTrue(pdf.startswith(b"%PDF")); self.assertNotIn(b"???", pdf)

    def test_garbled_pdf_upload_triggers_ocr_path(self):
        pdf = make_pdf(["??? ???? ?????? ???? ????? ??? ???? ??????"])
        self.assertEqual(extract_upload_text("x.pdf", pdf), "")

if __name__ == "__main__":
    unittest.main()

class CreatorAgreementTests(unittest.TestCase):
    def test_agreement_clauses_and_fill_ins(self):
        from rag.features import build_creator_agreement, export_creator_agreement_pdf
        text = build_creator_agreement({"creator_name": "Lokesh Chamakuri"})
        for needle in ("Lokesh Chamakuri", "[Fill in: Brand", "deliverables",
                       "Payment", "usage rights", "Exclusivity", "Revisions",
                       "#ad", "ASCI", "Confidentiality", "Termination",
                       "Liability", "laws of India", "Signatures",
                       "not legal advice"):
            self.assertIn(needle, text)
        self.assertNotIn("[observation]", text)
        pdf = export_creator_agreement_pdf()
        self.assertTrue(pdf.startswith(b"%PDF")); self.assertNotIn(b"???", pdf)

class DocumentTemplateTests(unittest.TestCase):
    def test_all_document_types(self):
        from rag.features import build_document, export_document_pdf
        for kind in ("agreement","report","proposal","invoice","letter",
                     "resume","business_plan","meeting_notes"):
            text = build_document(kind, "Creator aggrement",
                                  "Real content about deliverables and payment terms for the project work.")
            self.assertIn("Creator aggrement", text)
            self.assertNotIn("???", text); self.assertNotIn("[observation]", text)
            self.assertNotIn("[impact]", text)
            pdf = export_document_pdf(kind, "Creator aggrement", "Real readable content for this document section here.")
            self.assertTrue(pdf.startswith(b"%PDF"))
    def test_garbled_document_honest(self):
        from rag.features import build_document
        self.assertIn("Not enough readable content",
                      build_document("report", "Creator aggrement", GARBLED))
