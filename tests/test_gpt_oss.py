"""gpt-oss-20b third-party teacher/provider (not ChatGPT)."""
import json
import os
import unittest
from pathlib import Path
from unittest.mock import patch

from rag.answer import (GPT_OSS_HF_DEFAULT_MODEL, env_llm_config,
                        gpt_oss_config, gpt_oss_status,
                        set_requested_provider, reset_requested_provider)
from rag.model import AGENT_MODES, GPT_OSS_ID, GPT_OSS_NAME
from rag.router import normalize_agent_mode, resolve_agent
from training.distill_gpt_oss import build_row, validate_row

CLEAN = {k: "" for k in ("HF_TOKEN", "HUGGINGFACE_API_KEY",
                         "GPT_OSS_MODEL", "GPT_OSS_BASE_URL",
                         "NVIDIA_API_KEY")}


class GptOssTests(unittest.TestCase):
    def test_hf_config_default_and_env_model(self):
        with patch.dict(os.environ, {**CLEAN, "HF_TOKEN": "x"}):
            c = gpt_oss_config()
            self.assertEqual(c.provider, "gpt-oss-hf")
            self.assertEqual(c.model, GPT_OSS_HF_DEFAULT_MODEL)
        with patch.dict(os.environ, {**CLEAN, "HF_TOKEN": "x",
                                     "GPT_OSS_MODEL": "openai/gpt-oss-120b"}):
            self.assertEqual(gpt_oss_config().model, "openai/gpt-oss-120b")

    def test_nvidia_fallback_and_unconfigured(self):
        with patch.dict(os.environ, {**CLEAN, "NVIDIA_API_KEY": "x"}):
            c = gpt_oss_config()
            self.assertEqual(c.provider, "gpt-oss-nvidia")
            self.assertEqual(c.model, "openai/gpt-oss-20b")
        with patch.dict(os.environ, CLEAN):
            self.assertIsNone(gpt_oss_config())
            self.assertFalse(gpt_oss_status()["gpt_oss_configured"])

    def test_status_third_party_apache_no_key(self):
        with patch.dict(os.environ, {**CLEAN, "HF_TOKEN": "secret"}):
            s = gpt_oss_status()
            self.assertTrue(s["gpt_oss_third_party"])
            self.assertEqual(s["gpt_oss_licence"], "Apache-2.0")
            self.assertNotIn("secret", json.dumps(s))

    def test_selector_routing_labelled_not_chatgpt(self):
        self.assertIn(GPT_OSS_ID, AGENT_MODES)
        self.assertEqual(normalize_agent_mode("gpt-oss"), "gpt-oss")
        self.assertEqual(resolve_agent("gpt-oss", "general"),
                         (GPT_OSS_NAME, False))
        self.assertIn("third-party", GPT_OSS_NAME)
        self.assertNotIn("ChatGPT", GPT_OSS_NAME)
        ui = Path("rag/ui.py").read_text()
        self.assertIn('data-model="gpt-oss"', ui)
        self.assertIn("not ChatGPT", ui)

    def test_requested_provider_override(self):
        with patch.dict(os.environ, {**CLEAN, "HF_TOKEN": "x"}):
            token = set_requested_provider("gpt-oss")
            try:
                self.assertEqual(env_llm_config().provider, "gpt-oss-hf")
            finally:
                reset_requested_provider(token)

    def test_registry_entry(self):
        reg = json.loads(Path("training/model_registry.json").read_text())
        entry = [m for m in reg["models"]
                 if m["id"] == "gpt-oss-20b-third-party"][0]
        self.assertEqual(entry["base_licence"], "Apache-2.0")
        self.assertIn("not ChatGPT", entry["parameter_note"])
        providers = [p["provider"] for p in reg["provider_priority"]]
        self.assertIn("gpt-oss-hf", providers)

    def test_distillation_gates(self):
        good = ("Werkstudent hours in Germany are 20 per week during "
                "semester. For example, first key step is checking your "
                "contract. " + "Detailed explanation with caveats. " * 30)
        self.assertEqual(validate_row(
            "How many hours can a Werkstudent work in Germany?", good), [])
        self.assertTrue(validate_row("Explain UPI", "UPI is fast."))
        self.assertTrue(validate_row("Explain UPI", "??? " * 100))
        row = build_row("q", good, "en", "openai/gpt-oss-20b")
        self.assertTrue(row["third_party"])
        self.assertEqual(row["teacher_licence"], "Apache-2.0")


if __name__ == "__main__":
    unittest.main()
