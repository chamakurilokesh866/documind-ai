"""Voice catalog, auto language, spoken-text cleaning, and TTS fallback."""

import unittest
import unittest.mock
from io import BytesIO

from rag.neural_voice import (
    catalog,
    detect_voice_language,
    resolve_voice,
    speakable,
    synthesize,
)


class CatalogTests(unittest.TestCase):
    def test_lists_indian_and_global_neural_voices(self):
        data = catalog()
        self.assertTrue(data["auto"])
        languages = {item["language"] for item in data["voices"]}
        for code in ("te", "hi", "ta", "kn", "ml", "bn", "mr", "gu", "pa", "ur", "en"):
            self.assertIn(code, languages)
        for code in ("en-US", "en-GB", "de", "es", "fr", "it", "pt", "ar", "ja", "ko", "zh"):
            self.assertIn(code, languages)
        self.assertTrue(all(item["id"].endswith("Neural") for item in data["voices"]))


class AutoVoiceTests(unittest.TestCase):
    def test_script_picks_the_matching_voice(self):
        self.assertEqual(detect_voice_language("హైదరాబాద్ గురించి చెప్పండి"), "te")
        self.assertEqual(detect_voice_language("दिल्ली के बारे में बताओ"), "hi")
        self.assertEqual(resolve_voice("హైదరాబాద్", "auto")["id"], "te-IN-ShrutiNeural")
        self.assertEqual(resolve_voice("नमस्ते", "auto")["language"], "hi")

    def test_global_scripts_and_explicit_choice(self):
        self.assertEqual(detect_voice_language("你好，今天天气怎么样"), "zh")
        self.assertEqual(detect_voice_language("こんにちは"), "ja")
        self.assertEqual(detect_voice_language("안녕하세요"), "ko")
        self.assertEqual(detect_voice_language("Hola, gracias por tu ayuda"), "es")
        self.assertEqual(resolve_voice("Hello", "de-DE-KatjaNeural")["language"], "de")
        self.assertEqual(resolve_voice("Hello", "auto")["locale"], "en-IN")


class SpeakableTests(unittest.TestCase):
    def test_strips_markdown_before_speaking(self):
        raw = (
            "## Plan\n\n**Pay** the [invoice](https://example.com) now.\n\n"
            "```python\nprint(1)\n```\n\n"
            "| a | b |\n| --- | --- |\n| 1 | 2 |\n"
        )
        spoken = speakable(raw)
        self.assertNotIn("*", spoken)
        self.assertNotIn("#", spoken)
        self.assertNotIn("print", spoken)
        self.assertNotIn("http", spoken)
        self.assertIn("Pay the invoice now", spoken)

    def test_keeps_voice_replies_short(self):
        spoken = speakable(("This is a sentence. " * 80))
        self.assertLessEqual(len(spoken), 480)
        self.assertTrue(spoken.endswith("."))


class SynthesizeTests(unittest.TestCase):
    def test_returns_audio_from_the_speaker(self):
        result = synthesize("Hello there.", "auto", speaker=lambda text, voice: b"ID3fake")
        self.assertTrue(result["ok"])
        self.assertEqual(result["audio"], b"ID3fake")
        self.assertEqual(result["fallback"], None)
        self.assertEqual(result["spoken"], "Hello there.")

    def test_falls_back_when_the_voice_service_fails(self):
        def boom(text, voice):
            raise RuntimeError("rate limited")

        result = synthesize("**Hello** there.", "hi-IN-SwaraNeural", speaker=boom)
        self.assertFalse(result["ok"])
        self.assertIsNone(result["audio"])
        self.assertEqual(result["fallback"], "device")
        self.assertEqual(result["voice"], "hi-IN-SwaraNeural")
        self.assertEqual(result["spoken"], "Hello there.")
        self.assertIn("unavailable", result["error"])


class EndpointTests(unittest.TestCase):
    def test_sends_mpeg_or_json_fallback(self):
        from rag.core_features import _send_neural

        class Handler:
            def __init__(self):
                self.status = None
                self.headers = {}
                self.body = b""
                self.json = None
                self.command = "POST"
                self.wfile = BytesIO()

            def send_response(self, code):
                self.status = code

            def send_header(self, key, value):
                self.headers[key] = value

            def end_headers(self):
                return None

            def _security_headers(self):
                return None

            def _send_json(self, status, body):
                self.status = status
                self.json = body

        audio = Handler()
        with unittest.mock.patch("rag.neural_voice.synthesize", return_value={
            "ok": True, "audio": b"ID3fake", "mime": "audio/mpeg",
            "spoken": "Hello.", "voice": "en-IN-NeerjaNeural", "language": "en",
            "locale": "en-IN", "label": "India · Neerja", "fallback": None, "error": None,
        }):
            _send_neural(audio, {"text": "Hello.", "voice": "auto"})
        self.assertEqual(audio.status, 200)
        self.assertEqual(audio.headers["Content-Type"], "audio/mpeg")
        self.assertEqual(audio.wfile.getvalue(), b"ID3fake")
        self.assertEqual(audio.headers["X-Documind-Voice"], "en-IN-NeerjaNeural")

        fallback = Handler()
        with unittest.mock.patch("rag.neural_voice.synthesize", return_value={
            "ok": False, "audio": None, "mime": None, "spoken": "Hello.",
            "voice": "en-IN-NeerjaNeural", "language": "en", "locale": "en-IN",
            "label": "India · Neerja", "fallback": "device",
            "error": "Neural voice is unavailable right now.",
        }):
            _send_neural(fallback, {"text": "Hello.", "voice": "auto"})
        self.assertEqual(fallback.status, 200)
        self.assertEqual(fallback.json["fallback"], "device")
        self.assertNotIn("audio", fallback.json)


if __name__ == "__main__":
    unittest.main()
