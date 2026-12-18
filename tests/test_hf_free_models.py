import json, unittest
from pathlib import Path
class TestHFFreeModels(unittest.TestCase):
    def test_doc_and_candidates(self):
        doc=Path("docs/HF_FREE_MODELS.md").read_text()
        for term in ["Qwen3.5-2B","Donut","IndicTrans2","bge-m3","LayoutLMv2","FLUX.1-schnell"]:
            self.assertIn(term,doc)
        reg=json.loads(Path("training/model_registry.json").read_text())
        cands=[m for m in reg["models"] if m.get("status")=="candidate_not_wired"]
        self.assertGreaterEqual(len(cands),8)
        for m in cands:
            self.assertTrue(m["base_licence"]); self.assertTrue(m["base_model"])
if __name__=="__main__": unittest.main()
