"""v17 fixes: image prompts, uploads, language switching, placeholder,
suggestions, no collapsed answers, speed (Decider skip)."""

import base64
import os
import unittest
from unittest import mock

from rag.features import smart_suggestions
from rag.ui_india import INDIA_CSS, INDIA_JS
from rag.v17 import (
    enforce_language, history_language, is_language_directive,
    language_switch, localized_suggestions, script_strict_ok,
    strip_language_directives, target_script_share,
)
from tests.test_v144_image_generation import ENV, PNG, small_app


def _fake_gen(store):
    def fake(prompt, **kwargs):
        store.append(prompt)
        return {"url": "data:image/png;base64," + base64.b64encode(
            PNG).decode(), "prompt": prompt, "generated": True,
            "provider": "nvidia-nim", "model": "m"}
    return fake


class LanguageDirectiveTests(unittest.TestCase):
    def test_strip(self):
        cases = {
            "a girl in a forest in English": "a girl in a forest",
            "a tiger in the snow, answer in Telugu please": "a tiger in the snow",
            "ఒక పులి చిత్రం తెలుగులో": "ఒక పులి చిత్రం",
            "a sad woman in english": "a sad woman",
            "a cat": "a cat",
            "In English": "",
            "hindi mein batao": "",
        }
        for text, expected in cases.items():
            self.assertEqual(strip_language_directives(text), expected, text)

    def test_directive_detection(self):
        for text in ("In English", "answer in Hindi", "telugu lo cheppu",
                     "తెలుగులో", "Reply in Tamil from now on"):
            self.assertTrue(is_language_directive(text), text)
        for text in ("a girl in a forest in English", "what is UPI",
                     "explain photosynthesis in telugu"):
            self.assertFalse(is_language_directive(text), text)

    def test_switch_persists_but_translation_does_not(self):
        self.assertEqual(language_switch("explain UPI in Hindi"), "hi")
        self.assertIsNone(language_switch("translate hello to Hindi"))
        history = [{"role": "user", "content": "telugu lo cheppu"},
                   {"role": "assistant", "content": "సరే"},
                   {"role": "user", "content": "what is UPI"}]
        self.assertEqual(history_language(history), "te")
        self.assertIsNone(history_language([{"role": "user", "content": "hi"}]))


class ImagePromptTests(unittest.TestCase):
    def setUp(self):
        self._env = {k: os.environ.pop(k) for k in ENV if k in os.environ}

    def tearDown(self):
        os.environ.update(self._env)

    def test_language_phrase_is_not_the_subject(self):
        app = small_app()
        prompts = []
        with mock.patch("rag.web.generate_image", _fake_gen(prompts)):
            status, body = app.ask({
                "question": "generate an image of a tiger in the snow in English",
                "images": False})
        self.assertEqual(status, 200)
        self.assertEqual(prompts, ["a tiger in the snow"])
        self.assertNotIn("English", body["answer"])

    def test_visionmind_language_switch_is_not_drawn(self):
        app = small_app()
        prompts = []
        history = [
            {"role": "user", "content": "generate an image of a sad woman"},
            {"role": "assistant",
             "content": "Here's your VisionMind-1B image of a sad woman."},
        ]
        with mock.patch("rag.web.generate_image", _fake_gen(prompts)):
            status, body = app.ask({"question": "In English",
                                    "model": "visionmind-1b",
                                    "history": history, "images": False})
        self.assertEqual(status, 200)
        self.assertEqual(prompts, [])
        self.assertNotIn("image of In English", body["answer"])

    def test_reply_edit_keeps_subject(self):
        app = small_app()
        prompts = []
        with mock.patch("rag.web.generate_image", _fake_gen(prompts)):
            app.ask({"question": "generate an image of a red car. Edit: "
                                 "make it night, in English",
                     "images": False})
        self.assertTrue(prompts and prompts[0].startswith("a red car"))
        self.assertNotIn("English", prompts[0])


class LanguageTests(unittest.TestCase):
    def test_reply_language_persists_after_switch(self):
        app = small_app()
        status, body = app.ask({
            "question": "what is UPI", "reply_language": "auto",
            "history": [{"role": "user", "content": "telugu lo cheppu"},
                        {"role": "assistant", "content": "సరే"}]})
        self.assertEqual(status, 200)
        self.assertEqual(body["reply_language"], "te")

    def test_leak_detection_and_rewrite(self):
        leaky = "UPI is a payment system used in India for instant transfers. " * 2 + "ఇది"
        good = "యూపీఐ అనేది భారతదేశంలో తక్షణ చెల్లింపుల వ్యవస్థ. " * 3
        self.assertFalse(script_strict_ok(leaky, "te"))
        self.assertTrue(script_strict_ok(good, "te"))
        self.assertTrue(script_strict_ok("short", "te"))
        self.assertIsNone(target_script_share(leaky, "en"))
        with mock.patch("rag.answer.call_ai", return_value=good):
            self.assertEqual(enforce_language(object(), leaky, "te"), good.strip())
        with mock.patch("rag.answer.call_ai", return_value=leaky):
            self.assertEqual(enforce_language(object(), leaky, "te"), leaky)
        self.assertEqual(enforce_language(None, leaky, "te"), leaky)


class SuggestionTests(unittest.TestCase):
    def test_localized_and_answer_aware(self):
        out = localized_suggestions("ISRO గురించి సరళంగా చెప్పండి",
                                    "**చంద్రయాన్** మిషన్", "te")
        self.assertEqual(len(out), 4)
        self.assertIn("ISRO", out[0])
        self.assertIn("చంద్రయాన్", out[3])
        hi = smart_suggestions("UPI क्या है?", "", language="hi")
        self.assertTrue(any("UPI" in s for s in hi))


class UiTests(unittest.TestCase):
    def test_upload_chip_sends_and_clears(self):
        self.assertIn("state.pending", INDIA_JS)
        self.assertIn("Summarize this document", INDIA_JS)
        self.assertIn('(!$("q").value.trim() && !state.pending.length)', INDIA_JS)
        self.assertIn("state.pending = []; renderAttachList();", INDIA_JS)
        self.assertIn("opts.source = ready[0].source", INDIA_JS)

    def test_image_placeholder_progress(self):
        self.assertIn("function startImagePlaceholder", INDIA_JS)
        self.assertIn('"role", "progressbar"', INDIA_JS)
        self.assertIn("card._ph.finish()", INDIA_JS)
        self.assertIn(".img-ph-bar", INDIA_CSS)

    def test_answers_never_collapse(self):
        self.assertNotIn("Read the full answer", INDIA_JS)
        self.assertNotIn('el("details", "more")', INDIA_JS)

    def test_icon_buttons_have_labels(self):
        self.assertIn('x.setAttribute("aria-label", "Remove " + f.name)', INDIA_JS)


if __name__ == "__main__":
    unittest.main()
