import json
import os
import tempfile
import unittest
from pathlib import Path

from rag.student import catalog, intent, predictor, schemes, service
from rag.student import webhooks
from rag.student.profile import clean_profile

ROWS = [
    {"exam": "JoSAA", "year": 2025, "round": 6, "institute": "NIT A", "program": "CSE", "quota": "OS",
     "seat_type": "OPEN", "gender": "Gender-Neutral", "opening_rank": 1000, "closing_rank": 20000, "source": "https://x"},
    {"exam": "JoSAA", "year": 2025, "round": 6, "institute": "NIT B", "program": "ECE", "quota": "OS",
     "seat_type": "OPEN", "gender": "Gender-Neutral", "opening_rank": 5000, "closing_rank": 16000, "source": "https://x"},
    {"exam": "JoSAA", "year": 2025, "round": 6, "institute": "NIT C", "program": "ME", "quota": "OS",
     "seat_type": "OPEN", "gender": "Female-only (including Supernumerary)", "opening_rank": 5000, "closing_rank": 40000, "source": "https://x"},
    {"exam": "JoSAA", "year": 2025, "round": 6, "institute": "NIT D", "program": "CE", "quota": "OS",
     "seat_type": "SC", "gender": "Gender-Neutral", "opening_rank": 100, "closing_rank": 3000, "source": "https://x"},
]


class ProfileTests(unittest.TestCase):
    def test_clean_drops_unknown(self):
        p = clean_profile({"level": "ug", "category": "XX", "state": "TS", "evil": 1, "disability": "yes"})
        self.assertEqual(p, {"level": "ug", "state": "TS"})


class SchemeTests(unittest.TestCase):
    def test_seed_has_sources(self):
        for s in schemes.load_schemes():
            self.assertTrue(s["portal"].startswith("https://"), s["id"])
            self.assertTrue(s["source"].startswith("https://"), s["id"])
            if s["verified"]:
                self.assertTrue(s["last_verified"])
            else:
                self.assertIn("check portal", s["amount"])

    def test_sc_low_income_eligible(self):
        rows = schemes.match_schemes({"level": "ug", "category": "SC", "income_band": "1to2_5", "state": "TS", "gender": "male"})
        by = {r["id"]: r for r in rows}
        self.assertEqual(by["post_matric_sc"]["status"], "eligible")
        self.assertIn("ts_epass", by)
        self.assertNotIn("pm_yasasvi", by)
        self.assertNotIn("aicte_pragati", by)  # male

    def test_income_too_high(self):
        rows = schemes.match_schemes({"level": "ug", "category": "SC", "income_band": "5to8"}, include_ineligible=True)
        r = next(r for r in rows if r["id"] == "post_matric_sc")
        self.assertEqual(r["status"], "not_eligible")
        self.assertTrue(any("2.5" in x for x in r["reasons"]))

    def test_missing_fields_reported(self):
        r = next(r for r in schemes.match_schemes({}) if r["id"] == "pm_yasasvi")
        self.assertEqual(r["status"], "check")
        self.assertIn("category", r["missing"])

    def test_other_state_excluded(self):
        ids = {r["id"] for r in schemes.match_schemes({"state": "KA", "level": "ug", "category": "OBC"})}
        self.assertIn("ka_ssp", ids)
        self.assertNotIn("ts_epass", ids)


class PredictorTests(unittest.TestCase):
    def test_bands(self):
        self.assertEqual(predictor.band(10000, 20000), "safe")
        self.assertEqual(predictor.band(18000, 20000), "moderate")
        self.assertEqual(predictor.band(22000, 20000), "reach")
        self.assertIsNone(predictor.band(30000, 20000))

    def test_predict_filters_seat_and_gender(self):
        out = predictor.predict(15000, "GEN", "male", rows=ROWS)
        names = [r["institute"] for r in out["results"]]
        self.assertEqual(names, ["NIT B", "NIT A"])
        self.assertIn("not a guarantee", out["disclaimer"])
        out_f = predictor.predict(15000, "GEN", "female", rows=ROWS)
        self.assertIn("NIT C", [r["institute"] for r in out_f["results"]])
        sc = predictor.predict(2500, "SC", "male", rows=ROWS)
        self.assertEqual([r["institute"] for r in sc["results"]], ["NIT D"])

    def test_bad_rank(self):
        self.assertIn("error", predictor.predict("abc", rows=ROWS))
        self.assertIn("error", predictor.predict(0, rows=ROWS))

    def test_empty_data_note(self):
        out = predictor.predict(100, rows=[])
        self.assertEqual(out["results"], [])
        self.assertIn("import_cutoffs", out["note"])

    def test_importer(self):
        from scripts import import_cutoffs
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "c.csv"
            src.write_text("Institute,Academic Program Name,Quota,Seat Type,Gender,Opening Rank,Closing Rank\n"
                           "NIT X,CSE,OS,OPEN,Gender-Neutral,\"1,200\",\"9,800\"\n"
                           "NIT X,CSE,OS,OPEN,Gender-Neutral,12P,40P\n", encoding="utf-8")
            out = Path(d) / "o.json"
            import_cutoffs.main([str(src), "--exam", "JoSAA", "--year", "2025", "--round", "6",
                                 "--source", "https://josaa.nic.in/x", "--out", str(out)])
            rows = json.loads(out.read_text())["rows"]
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["closing_rank"], 9800)


class PlannerTests(unittest.TestCase):
    def test_plan_phases(self):
        out = catalog.study_plan("2027-01-30", 5, today="2026-12-31", subjects=["Physics", "Chemistry", "Maths"])
        self.assertEqual(out["days"], 30)
        self.assertEqual(len(out["plan"]), 30)
        self.assertEqual(out["plan"][0]["phase"], "Learn")
        self.assertEqual(out["plan"][-1]["phase"], "Mock tests")
        self.assertEqual(out["plan"][-1]["date"], "2027-01-29")

    def test_plan_errors(self):
        self.assertIn("error", catalog.study_plan("bad"))
        self.assertIn("error", catalog.study_plan("2020-01-01", today="2026-01-01"))


class IntentTests(unittest.TestCase):
    def k(self, t):
        d = intent.detect(t)
        return d and d["kind"]

    def test_english(self):
        self.assertEqual(self.k("scholarships for me"), "schemes")
        self.assertEqual(self.k("which college with rank 15000"), "college")
        self.assertEqual(intent.detect("which college with rank 15,000")["rank"], 15000)
        self.assertEqual(self.k("UPSC study plan"), "plan")
        self.assertEqual(self.k("Germany study visa checklist"), "abroad")
        self.assertEqual(self.k("internships for btech students"), "internship")
        self.assertEqual(self.k("career roadmap for data science"), "career")

    def test_indic_and_romanized(self):
        self.assertEqual(self.k("मेरे लिए छात्रवृत्ति"), "schemes")
        self.assertEqual(intent.detect("मेरे लिए छात्रवृत्ति")["lang"], "hi")
        self.assertEqual(self.k("నాకు స్కాలర్‌షిప్ ఏమైనా ఉందా"), "schemes")
        self.assertEqual(intent.detect("నాకు స్కాలర్‌షిప్ ఏమైనా ఉందా")["lang"], "te")
        self.assertEqual(self.k("15000 ర్యాంక్ కి ఏ కాలేజీ వస్తుంది"), "college")
        self.assertEqual(self.k("rank 8000 ki konsa college milega"), "college")
        self.assertEqual(self.k("NEET ki padhai plan banao"), "plan")
        self.assertEqual(self.k("జర్మనీ వీసా"), "abroad")

    def test_normal_chat(self):
        self.assertIsNone(intent.detect("what is photosynthesis"))
        self.assertIsNone(intent.detect(""))


class ServiceTests(unittest.TestCase):
    def test_ask_cards(self):
        st, body = service.ask({"text": "scholarships for me", "profile": {"category": "OBC", "level": "ug", "income_band": "lt1"}})
        self.assertEqual(st, 200)
        self.assertIn("pm_yasasvi", [r["id"] for r in body["card"]["results"]])
        st, body = service.ask({"text": "hello"})
        self.assertIsNone(body["intent"])
        st, body = service.ask({"text": "Germany study visa checklist"})
        self.assertTrue(body["card"]["items"])

    def test_limits(self):
        os.environ["DOCUMIND_STUDENT_FREE_PREDICTIONS"] = "1"
        try:
            service.USAGE = service.Usage()
            self.assertEqual(service.predict({"rank": 10, "client_id": "t1"})[0], 200)
            st, body = service.predict({"rank": 10, "client_id": "t1"})
            self.assertEqual(st, 429)
            self.assertTrue(body["upgrade"])
            os.environ["DOCUMIND_STUDENT_PRO"] = "1"
            self.assertEqual(service.predict({"rank": 10, "client_id": "t1"})[0], 200)
        finally:
            os.environ.pop("DOCUMIND_STUDENT_FREE_PREDICTIONS", None)
            os.environ.pop("DOCUMIND_STUDENT_PRO", None)

    def test_meta_sponsored_off(self):
        m = service.meta()
        self.assertEqual(m["sponsored"], [])
        self.assertGreaterEqual(m["scheme_count"], 10)

    def test_inject(self):
        page = '<html><head></head><body><script src="/static/india.js"></script></body></html>'
        out = webhooks.inject(page)
        self.assertIn("/static/student.js", out)
        self.assertEqual(webhooks.inject(out), out)
        self.assertEqual(webhooks.inject("<html><head></head><body></body></html>"),
                         "<html><head></head><body></body></html>")


if __name__ == "__main__":
    unittest.main()
