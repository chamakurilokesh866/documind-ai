"""v14.4 image generation fixes.

- Provider fallback chain: configured provider -> HF Inference (HF
  token) -> Pollinations (keyless).
- Indian-language / Hinglish "create an image" requests are routed
  to image generation and translated to English.
- Follow-ups to a generated image create a new image.
- Classic UI sends only role+content history (no base64 images) and
  shows generated images large.

All provider calls are mocked; no network.
"""

import base64
import json
import os
import unittest
import urllib.error
from unittest import mock

from rag import imagegen
from rag.imagegen import ImageGenError, generate_image, image_status
from rag.imageprompt import english_image_prompt, glossary_translate
from rag.ingest import Chunk
from rag.retrieval import HybridRetriever
from rag.router import (classify, image_followup_prompt,
                        indic_image_generation_request)
from rag.web import RagWebApp

ENV = ["IMAGE_API_KEY", "IMAGE_BASE_URL", "IMAGE_MODEL", "IMAGE_SIZE",
       "IMAGE_PROVIDER", "NVIDIA_API_KEY", "IMAGE_FALLBACKS", "HF_TOKEN",
       "HUGGINGFACE_API_KEY", "DOCUMIND_API_KEY", "HF_IMAGE_MODEL",
       "HF_IMAGE_BASE_URL", "LLM_API_KEY", "OPENAI_API_KEY",
       "DOCUMIND_BASE_URL", "LLM_BASE_URL"]

# 8x8 colour PNG (valid, not black).
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAgAAAAICAIAAABLbSncAAAA00lEQVR42gHIADf/"
    "AAAAACUNW0oatm8nEZQ0bLlBx95OIgNbfQALNQcwQmJVT716XBifaXPEds7pgy"
    "kOkIQAFmoOO3dpYITEhZEfqp56z6vV9LgwGcWLACGfFUascGu5y5DGJrXTgdrg"
    "3P/tNyT6kgAs1BxR4Xd27tKb+y3ACIjlFeMKIj4vL5kANwkjXBZ+gSPZpjA0yz"
    "2P8ErqFVdFOmSgAEI+KmdLhYxY4LFlO9Zylvt/8SCMTEWZpwBNczFygIyXjee8"
    "mkLhp50GtPgrwVNQzq5PCFiBWWfbXgAAAABJRU5ErkJggg==")


class _BytesResponse:
    def __init__(self, raw):
        self._raw = raw
        self.headers = {"Content-Type": "image/png"}

    def read(self, _n=-1):
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _http_error(request, code):
    return urllib.error.HTTPError(request.full_url, code, "err", {}, None)


class Base(unittest.TestCase):
    def setUp(self):
        self._saved = {k: os.environ.get(k) for k in ENV}
        for k in ENV:
            os.environ.pop(k, None)
        imagegen.reset_image_slug_state()

    def tearDown(self):
        for k, v in self._saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        imagegen.reset_image_slug_state()


class TestFallbackChain(Base):
    def test_no_key_uses_keyless_pollinations(self):
        seen = []

        def fake(request, timeout=None):
            seen.append(request.full_url)
            return _BytesResponse(PNG)

        with mock.patch("rag.imagegen.urllib.request.urlopen", fake):
            result = generate_image("a tiger in a forest")
        # v14.5: Nebula (keyless, no watermark) is tried before
        # Pollinations; the mock answers it with an image, not a job.
        self.assertIn("nebula", seen[0])
        poll = [u for u in seen if u.startswith(
            "https://image.pollinations.ai/prompt/a%20tiger%20in%20a%20forest")]
        self.assertEqual(len(poll), 1)
        self.assertEqual(result["provider"], "pollinations")
        self.assertTrue(result["url"].startswith("data:image/png;base64,"))
        self.assertTrue(result["fallback_used"])
        self.assertEqual(result["primary_error"], "not_configured")

    def test_nvidia_failure_falls_back(self):
        os.environ["NVIDIA_API_KEY"] = "nvapi-secret"
        seen = []

        def fake(request, timeout=None):
            seen.append(request.full_url)
            if "nvidia.com" in request.full_url:
                raise _http_error(request, 401)
            return _BytesResponse(PNG)

        with mock.patch("rag.imagegen.urllib.request.urlopen", fake):
            result = generate_image("a cat")
        self.assertEqual(result["provider"], "pollinations")
        self.assertEqual(result["primary_error"], "auth")
        self.assertNotIn("nvapi-secret", json.dumps(result))

    def test_hf_before_pollinations_when_token_present(self):
        os.environ["HF_TOKEN"] = "hf_testtoken"
        seen = []

        def fake(request, timeout=None):
            seen.append(request.full_url)
            if "huggingface.co" in request.full_url:
                self.assertEqual(request.get_header("Authorization"),
                                 "Bearer hf_testtoken")
                raise _http_error(request, 503)
            return _BytesResponse(PNG)

        with mock.patch("rag.imagegen.urllib.request.urlopen", fake):
            result = generate_image("a cat")
        self.assertIn("huggingface.co", seen[0])
        self.assertEqual(result["provider"], "pollinations")

    def test_hf_success(self):
        os.environ["DOCUMIND_API_KEY"] = "hf_documind"
        with mock.patch("rag.imagegen.urllib.request.urlopen",
                        lambda request, timeout=None: _BytesResponse(PNG)):
            result = generate_image("a cat")
        self.assertEqual(result["provider"], "hf-inference")

    def test_non_hf_documind_key_not_sent_to_hf(self):
        os.environ["DOCUMIND_API_KEY"] = "nvapi-not-hf"
        self.assertEqual(imagegen.available_fallbacks(), ["nebula", "pollinations"])

    def test_all_fail_raises_and_rejects_json_or_black(self):
        def fake(request, timeout=None):
            return _BytesResponse(b'{"error":"limit"}')

        with mock.patch("rag.imagegen.urllib.request.urlopen", fake):
            with self.assertRaises(ImageGenError) as ctx:
                generate_image("a cat")
        self.assertEqual(ctx.exception.category, "bad_response")

    def test_fallbacks_off_restores_not_configured(self):
        os.environ["IMAGE_FALLBACKS"] = "off"
        with self.assertRaises(ImageGenError) as ctx:
            generate_image("a cat")
        self.assertEqual(ctx.exception.category, "not_configured")

    def test_status_reports_fallbacks(self):
        status = image_status()
        self.assertTrue(status["configured"])
        self.assertIn("pollinations", status["fallback_providers"])


def small_app():
    chunks = [Chunk("c1", "geo.md", "Geo", "India",
                    "New Delhi is the capital of India.", 0, {})]
    return RagWebApp(HybridRetriever(chunks))


class TestRoutingAndAsk(Base):
    def test_indic_requests_route_to_generation(self):
        for text in ["एक शेर की तस्वीर बनाओ", "एक बाघ की तस्वीर बनाइए",
                     "పులి చిత్రాన్ని గీయండి", "புலியின் படம் வரை",
                     "বাঘের ছবি আঁকো", "ek sher ki tasveer banao",
                     "tiger ka image banao", "generate karo tiger ki image",
                     "ಹುಲಿಯ ಚಿತ್ರ ಬರೆಯಿರಿ", "شیر کی تصویر بناؤ",
                     "diwali ka poster banao"]:
            self.assertEqual(classify(text).intent, "image_generate", text)

    def test_non_generation_requests_unchanged(self):
        self.assertNotEqual(classify("मुझे शेर की तस्वीर दिखाओ").intent,
                            "image_generate")
        self.assertNotEqual(classify("मेरा CV बनाओ").intent,
                            "image_generate")
        self.assertEqual(classify("generate an image of a tiger").intent,
                         "image_generate")
        self.assertEqual(classify("show me pictures of berlin").intent,
                         "image")
        self.assertFalse(indic_image_generation_request(
            "photo editing kaise karte hain banao image"))

    def test_glossary_translation(self):
        cases = {
            "एक शेर की तस्वीर बनाओ": "lion",
            "పులి చిత్రాన్ని గీయండి": "tiger",
            "புலியின் படம் வரை": "tiger",
            "tiger ka image banao": "tiger",
            "diwali ka poster banao": "diwali poster",
            "रात में जंगल में हाथी": "night forest elephant",
        }
        for text, expected in cases.items():
            self.assertEqual(
                english_image_prompt(text, use_ai=False)[0], expected, text)
        self.assertEqual(english_image_prompt("a tiger")[0], "a tiger")

    def test_followups(self):
        history = [
            {"role": "user",
             "content": "generate an image of a tiger in a forest"},
            {"role": "assistant",
             "content": "Here's your VisionMind-1B image of a tiger in a forest."},
        ]
        self.assertIn("different art style", image_followup_prompt(
            "Create a variation in a different style", history))
        self.assertIn("photorealistic", image_followup_prompt(
            "Make it more realistic and detailed", history))
        self.assertIsNone(image_followup_prompt(
            "Write a caption for this image", history))
        self.assertIsNone(image_followup_prompt(
            "Create a variation in a different style",
            [{"role": "user", "content": "hi"},
             {"role": "assistant", "content": "Hello!"}]))

    def test_ask_indic_generates_with_english_prompt(self):
        app = small_app()
        prompts = []

        def fake_generate(prompt, **kwargs):
            prompts.append(prompt)
            return {"url": "data:image/png;base64," + base64.b64encode(
                PNG).decode(), "prompt": prompt, "generated": True,
                "provider": "pollinations", "model": "pollinations/flux"}

        with mock.patch("rag.web.generate_image", fake_generate):
            status, body = app.ask(
                {"question": "एक शेर की तस्वीर बनाओ", "images": False})
        self.assertEqual(status, 200)
        self.assertEqual(body["route"]["intent"], "image_generate")
        self.assertEqual(prompts, ["lion"])
        self.assertEqual(len(body["generated_images"]), 1)
        self.assertEqual(body["generated_images"][0]["model_prompt"], "lion")

    def test_ask_followup_generates_variation(self):
        app = small_app()
        prompts = []

        def fake_generate(prompt, **kwargs):
            prompts.append(prompt)
            return {"url": "data:image/png;base64," + base64.b64encode(
                PNG).decode(), "prompt": prompt, "generated": True,
                "provider": "nvidia-nim", "model": "m"}

        history = [
            {"role": "user",
             "content": "generate an image of a tiger in a forest"},
            {"role": "assistant",
             "content": "Here's your VisionMind-1B image of a tiger in a forest."},
        ]
        with mock.patch("rag.web.generate_image", fake_generate):
            status, body = app.ask({
                "question": "Create a variation in a different style",
                "history": history, "images": False})
        self.assertEqual(body["route"]["intent"], "image_generate")
        self.assertTrue(prompts and prompts[0].startswith(
            "a tiger in a forest"))

    def test_failure_message_is_clear(self):
        app = small_app()

        def fail(prompt, **kwargs):
            raise ImageGenError("timeout")

        with mock.patch("rag.web.generate_image", fail), \
                mock.patch("rag.web.search_images", return_value=[]):
            status, body = app.ask(
                {"question": "generate an image of a cat", "images": False})
        self.assertIn("couldn't generate", body["answer"])
        self.assertIn("took too long", body["answer"])
        self.assertEqual(body["generated_images"], [])

    def test_empty_prompt_asks_for_description(self):
        app = small_app()
        with mock.patch("rag.web.generate_image") as gen:
            status, body = app.ask(
                {"question": "generate an image", "images": False})
        gen.assert_not_called()
        self.assertIn("What should the image show", body["answer"])


class TestClassicUi(unittest.TestCase):
    def test_history_strips_images_and_gallery_large(self):
        from rag.ui import INDEX_HTML
        start = INDEX_HTML.index("function historyTurns()")
        block = INDEX_HTML[start:start + 900]
        self.assertIn("content: String(t.content", block)
        self.assertNotIn("return c ? c.turns : [];", block)
        self.assertIn("generated-gallery", INDEX_HTML)
        self.assertIn(".gallery.generated-gallery img", INDEX_HTML)


if __name__ == "__main__":
    unittest.main()


def setUpModule():
    global _dm_saved_fallbacks
    _dm_saved_fallbacks = os.environ.get("IMAGE_FALLBACKS")
    os.environ["IMAGE_FALLBACKS"] = "off"


def tearDownModule():
    if _dm_saved_fallbacks is None:
        os.environ.pop("IMAGE_FALLBACKS", None)
    else:
        os.environ["IMAGE_FALLBACKS"] = _dm_saved_fallbacks
