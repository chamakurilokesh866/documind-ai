import json, subprocess, sys, unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "training/data/seven_prompt_training.jsonl"
CATS = {"instruction","conversation","reasoning","coding","document_qa",
        "multilingual_indian","correction_abstention"}

class SevenPromptDataTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run([sys.executable, str(ROOT/"training/make_seven_prompt_data.py")],
                       check=True, capture_output=True)
        cls.rows = [json.loads(l) for l in DATA.read_text(encoding="utf-8").splitlines() if l.strip()]

    def test_counts(self):
        self.assertGreaterEqual(len(self.rows), 70)
        counts = Counter(r["category"] for r in self.rows)
        self.assertEqual(set(counts), CATS)
        for c in CATS: self.assertGreaterEqual(counts[c], 10, c)

    def test_quality(self):
        seen = set()
        for r in self.rows:
            msgs = r["messages"]
            self.assertEqual([m["role"] for m in msgs], ["user", "assistant"])
            q, a = msgs[0]["content"], msgs[1]["content"]
            self.assertNotIn(q, seen); seen.add(q)
            self.assertGreaterEqual(len(a.split()), 25, q)
            self.assertNotIn("???", a); self.assertNotIn("[observation]", a)
            self.assertEqual(r["source"], "authored-seven-prompt")

    def test_multilingual_scripts(self):
        langs = {r["language"] for r in self.rows if r["category"] == "multilingual_indian"}
        self.assertTrue({"te","hi","ta","kn","ml","bn","mr","gu","pa","or"} <= langs)

    def test_correction_style(self):
        corr = [r["messages"][1]["content"] for r in self.rows
                if r["category"] == "correction_abstention"]
        self.assertTrue(any("లోకేష్" in a for a in corr))
        self.assertTrue(any("sorry" in a.lower() for a in corr))
        self.assertTrue(any("don't know" in a.lower() for a in corr))

if __name__ == "__main__":
    unittest.main()
