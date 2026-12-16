"""v14.3: provider fallback chain, ZeroGPU quota handling, honest
health, upload-grounded CV summaries, sources and offline fallbacks."""

import io
import json
import os
import time
import unittest
import urllib.error
from unittest import mock

from rag import answer as answer_mod
from rag import decider
from rag.answer import (LLMConfig, ai_status, call_ai, env_llm_config,
                        env_llm_configs, reset_ai_state, stream_chat_text)
from rag.code_templates import match_template
from rag.text import tokenize
from tests.test_v4 import full_app

HF = "https://lokeshue-documind-1b-api.hf.space/v1"
MSGS = [{"role": "user", "content": "hi"}]
QUOTA_BODY = (b"spaces.zero.errors.ZeroGPUQuotaExceeded: You have exceeded "
              b"your ZeroGPU quota")


class _Resp(io.BytesIO):
    def __init__(self, payload: dict, content_type="application/json"):
        super().__init__(json.dumps(payload).encode())
        self.headers = {"Content-Type": content_type}

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _ok(text):
    return _Resp({"choices": [{"message": {"content": text},
                               "finish_reason": "stop"}]})


class FakeNet:
    """Own model on ZeroGPU fails with quota; NVIDIA answers."""

    def __init__(self, hf_error=500, hf_body=QUOTA_BODY):
        self.calls = []
        self.hf_error = hf_error
        self.hf_body = hf_body

    def __call__(self, request, timeout=None):
        url = request.full_url
        self.calls.append((url.split("/")[2], timeout,
                           request.headers.get("Authorization")))
        if "hf.space" in url:
            if self.hf_error:
                raise urllib.error.HTTPError(
                    url, self.hf_error, "err", {}, io.BytesIO(self.hf_body))
            return _ok("own model answer")
        return _ok("nvidia answer")

    def hosts(self):
        return [c[0].split(".")[0] for c in self.calls]


ENV = {"DOCUMIND_BASE_URL": HF, "NVIDIA_API_KEY": "nvapi-test"}


class ProviderFallback(unittest.TestCase):
    def setUp(self):
        reset_ai_state()

    def tearDown(self):
        reset_ai_state()

    def test_configs_list_every_provider_in_order(self):
        with mock.patch.dict(os.environ, {**ENV, "OPENAI_API_KEY": "sk-x"},
                             clear=True):
            self.assertEqual([c.provider for c in env_llm_configs()],
                             ["documind", "nvidia", "openai"])
            self.assertEqual(env_llm_config().provider, "documind")

    def test_quota_error_falls_back_to_nvidia_and_opens_circuit(self):
        net = FakeNet()
        with mock.patch.dict(os.environ, ENV, clear=True), \
                mock.patch("rag.answer.urllib.request.urlopen", net):
            config = env_llm_config()
            self.assertEqual(call_ai(config, MSGS), "nvidia answer")
            self.assertEqual(net.hosts(),
                             ["lokeshue-documind-1b-api", "integrate"])
            status = ai_status()
            self.assertEqual(status["ai_status"], "degraded")
            self.assertTrue(status["ai_reachable"])
            self.assertEqual(status["ai_provider_in_use"], "nvidia")
            own = status["ai_providers"][0]
            self.assertEqual(own["state"], "circuit_open")
            self.assertEqual(own["last_error"], "quota_exceeded")
            self.assertGreater(own["retry_in_s"], 0)
            # Second question skips the dead own model entirely.
            net.calls.clear()
            self.assertEqual(call_ai(config, MSGS), "nvidia answer")
            self.assertEqual(net.hosts(), ["integrate"])

    def test_plain_500_is_provider_error_and_still_falls_back(self):
        net = FakeNet(hf_body=b"internal error")
        with mock.patch.dict(os.environ, ENV, clear=True), \
                mock.patch("rag.answer.urllib.request.urlopen", net):
            self.assertEqual(call_ai(env_llm_config(), MSGS), "nvidia answer")
            own = ai_status()["ai_providers"][0]
            self.assertEqual(own["last_error"], "provider_error")
            self.assertEqual(own["state"], "failing")  # below threshold

    def test_all_providers_open_fails_fast_with_category(self):
        net = FakeNet()
        with mock.patch.dict(os.environ, {"DOCUMIND_BASE_URL": HF},
                             clear=True), \
                mock.patch("rag.answer.urllib.request.urlopen", net):
            config = env_llm_config()
            with self.assertRaises(answer_mod.AIError) as first:
                call_ai(config, MSGS)
            self.assertEqual(first.exception.category, "quota_exceeded")
            net.calls.clear()
            started = time.monotonic()
            with self.assertRaises(answer_mod.AIError) as second:
                call_ai(config, MSGS)
            self.assertEqual(second.exception.category, "quota_exceeded")
            self.assertEqual(net.calls, [])
            self.assertLess(time.monotonic() - started, 0.5)
            self.assertEqual(ai_status()["ai_status"], "failing")
            self.assertIs(ai_status()["ai_reachable"], False)

    def test_streaming_falls_back_before_first_token(self):
        net = FakeNet()
        with mock.patch.dict(os.environ, ENV, clear=True), \
                mock.patch("rag.answer.urllib.request.urlopen", net):
            text = "".join(stream_chat_text(env_llm_config(), MSGS))
        self.assertEqual(text, "nvidia answer")
        self.assertEqual(net.hosts(), ["lokeshue-documind-1b-api", "integrate"])

    def test_own_model_success_reports_working(self):
        net = FakeNet(hf_error=None)
        with mock.patch.dict(os.environ, ENV, clear=True), \
                mock.patch("rag.answer.urllib.request.urlopen", net):
            self.assertEqual(ai_status()["ai_status"], "configured")
            self.assertEqual(call_ai(env_llm_config(), MSGS),
                             "own model answer")
            status = ai_status()
        self.assertEqual(status["ai_status"], "working")
        self.assertEqual(status["ai_provider_in_use"], "documind")

    def test_fallback_can_be_disabled(self):
        net = FakeNet()
        with mock.patch.dict(os.environ, {**ENV, "AI_PROVIDER_FALLBACK": "0"},
                             clear=True), \
                mock.patch("rag.answer.urllib.request.urlopen", net):
            with self.assertRaises(answer_mod.AIError):
                call_ai(env_llm_config(), MSGS)
        self.assertEqual(net.hosts(), ["lokeshue-documind-1b-api"])


class AuthAndTimeouts(unittest.TestCase):
    def setUp(self):
        reset_ai_state()

    def test_hf_token_authenticates_hf_space(self):
        net = FakeNet(hf_error=None)
        with mock.patch.dict(os.environ, {"DOCUMIND_BASE_URL": HF,
                                          "HF_TOKEN": "hf_testtoken"},
                             clear=True), \
                mock.patch("rag.answer.urllib.request.urlopen", net):
            call_ai(env_llm_config(), MSGS)
        self.assertEqual(net.calls[0][2], "Bearer hf_testtoken")

    def test_documind_api_key_wins_over_hf_token(self):
        with mock.patch.dict(os.environ, {"DOCUMIND_BASE_URL": HF,
                                          "DOCUMIND_API_KEY": "hf_primary",
                                          "HF_TOKEN": "hf_other"},
                             clear=True):
            self.assertEqual(env_llm_config().api_key, "hf_primary")

    def test_no_empty_bearer_for_keyless_local_model(self):
        net = FakeNet(hf_error=None)
        seen = {}

        def local(request, timeout=None):
            seen["auth"] = request.headers.get("Authorization")
            return _ok("local")
        with mock.patch.dict(os.environ, {
                "DOCUMIND_BASE_URL": "http://localhost:11434/v1"},
                clear=True), \
                mock.patch("rag.answer.urllib.request.urlopen", local):
            self.assertEqual(call_ai(env_llm_config(), MSGS), "local")
        self.assertIsNone(seen["auth"])
        del net

    def test_own_model_gets_longer_timeout(self):
        net = FakeNet()
        with mock.patch.dict(os.environ, ENV, clear=True), \
                mock.patch("rag.answer.urllib.request.urlopen", net):
            call_ai(env_llm_config(), MSGS)
        self.assertGreaterEqual(net.calls[0][1], 45)
        self.assertLessEqual(net.calls[1][1], 18)

    def test_timeout_env_override(self):
        cfg = LLMConfig(base_url=HF, model="documind-1b", api_key="",
                        provider="documind")
        with mock.patch.dict(os.environ, {"DOCUMIND_TIMEOUT_SECONDS": "60"},
                             clear=True):
            self.assertEqual(answer_mod._provider_timeout(cfg, 18), 60)
            # tiny budgets (suggestions/probes) stay tiny
            self.assertEqual(answer_mod._provider_timeout(cfg, 5), 5)


class DeciderNonBlocking(unittest.TestCase):
    def setUp(self):
        decider.reset_decider_state()

    def tearDown(self):
        decider.reset_decider_state()

    def test_timeout_opens_circuit_and_next_call_is_instant(self):
        calls = []

        def slow(*args, **kwargs):
            calls.append(1)
            raise decider.DeciderError("timeout")
        env = {"DECIDER_API_KEY": "k", "DECIDER_ENABLED": "1"}
        with mock.patch.dict(os.environ, env, clear=True), \
                mock.patch("rag.decider._call_once", slow):
            with self.assertRaises(decider.DeciderError):
                decider.decide("state", [decider.routing_question()])
            first_calls = len(calls)
            started = time.monotonic()
            with self.assertRaises(decider.DeciderError) as ctx:
                decider.decide("state", [decider.routing_question()])
            self.assertEqual(ctx.exception.category, "circuit_open")
            self.assertEqual(len(calls), first_calls)
            self.assertLess(time.monotonic() - started, 0.2)
            self.assertTrue(decider.decider_status()["decider_circuit_open"])


class OfflineAnswers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.env = mock.patch.dict(os.environ, {}, clear=True)
        cls.env.start()
        cls.app = full_app()

    @classmethod
    def tearDownClass(cls):
        cls.env.stop()

    def setUp(self):
        reset_ai_state()

    def ask(self, question, **extra):
        status, body = self.app.ask({"question": question, **extra})
        self.assertEqual(status, 200)
        return body

    def test_coding_template_matches_task(self):
        body = self.ask("write a python function to reverse a string")
        self.assertIn("[::-1]", body["answer"])
        self.assertNotIn("is_prime", body["answer"])
        self.assertIsNone(match_template("write a kubernetes operator"))
        self.assertIn("reverseString",
                      match_template("reverse a string in javascript"))

    def test_unknown_coding_task_is_honest_not_canned(self):
        body = self.ask("write python code for a kubernetes operator")
        self.assertNotIn("is_prime", body["answer"])
        self.assertNotIn("def ", body["answer"])

    def test_summarise_my_cv_uses_the_upload(self):
        status, _ = self.app.upload({
            "session_id": "v143cvsession", "filename": "cv.txt",
            "text": "Asha Test. Education: M.Sc. Data Science, UE Berlin. "
                    "Experience: Warehouse assistant at Hermes. Skills: "
                    "Python, SQL, Power BI."})
        self.assertEqual(status, 200)
        body = self.ask("summarise my CV", session_id="v143cvsession")
        self.assertFalse(body["abstained"])
        self.assertIn("Hermes", body["answer"])
        self.assertNotIn("Lebenslauf", body["answer"])

    def test_typo_query_is_answered(self):
        body = self.ask("Werkstudnet hours")
        self.assertFalse(body["abstained"])
        self.assertIn("Werkstudent", body["answer"])

    def test_citation_prefers_users_own_words(self):
        body = self.ask("what is photosynthesis")
        self.assertIn("hotosynthesis", body["answer"])
        self.assertNotIn("Greenhouse gases", body["answer"])

    def test_pictures_request_never_says_no_evidence(self):
        fake = [{"thumbnail": "https://example.org/t.jpg",
                 "url": "https://example.org/i.jpg", "title": "Berlin",
                 "source": "Openverse", "creator": "x", "license": "cc0",
                 "license_url": "", "page": "https://example.org"}]
        with mock.patch("rag.web.search_images", return_value=fake):
            body = self.ask("show me pictures of Berlin", images=True)
        self.assertFalse(body["abstained"])
        self.assertIn("pictures of", body["answer"])

    def test_abstention_is_localised(self):
        body = self.ask("ISRO అంటే ఏమిటి?")
        if body["abstained"]:
            self.assertNotIn("reliable evidence", body["answer"])

    def test_team_steps_never_repeat_canned_text(self):
        status, body = self.app.team(None, {
            "task": "build a python tool to track my Werkstudent hours"})
        self.assertEqual(status, 200)
        answers = [s["answer"] for s in body["team"]["steps"]
                   if s.get("status") not in ("skipped",)]
        self.assertEqual(len(answers), len(set(answers)))


class IndicTokens(unittest.TestCase):
    def test_indic_scripts_are_tokenised_without_stopwords(self):
        self.assertEqual(tokenize("भारत की राजधानी क्या है?"),
                         ["भारत", "राजधानी"])
        self.assertIn("isro", tokenize("ISRO అంటే ఏమిటి?"))
        self.assertNotIn("అంటే", tokenize("ISRO అంటే ఏమిటి?"))


if __name__ == "__main__":
    unittest.main()
