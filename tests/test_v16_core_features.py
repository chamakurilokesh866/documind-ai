"""v16 core features: voice, OCR, chat history + share links,
answer-from-a-link (SSRF-safe) and exam/study mode."""

import base64
import io
import json
import os
import socket
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

from rag import core_features as cf
from rag.core_features import history, ocr, study, voice, weblink
from rag.core_features.assets import FEATURES_JS, SHARE_HTML, SHARE_JS
from rag.ui_india import INDIA_HTML, INDIA_JS
from rag.web import SECURITY_HEADERS, make_handler
from tests.test_v4 import full_app

ROOT = Path(__file__).resolve().parents[1]
KEYS = ("HF_TOKEN", "HUGGINGFACE_API_KEY", "HUGGING_FACE_HUB_TOKEN",
        "DOCUMIND_API_KEY", "OCR_SPACE_API_KEY", "DOCUMIND_SERVER_TTS",
        "DOCUMIND_BASE_URL", "LLM_BASE_URL", "LLM_API_KEY", "NVIDIA_API_KEY",
        "OPENAI_API_KEY", "SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY")
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")
SESSION = "test-session-v16"

ARTICLE = """
<html><head><title>PM Kisan Yojana - Eligibility</title>
<meta name="description" content="Official guide to PM-KISAN benefits.">
<script>var tracking = "do not index me";</script><style>.x{color:red}</style></head>
<body><nav>Home | Login | Menu</nav>
<main><h1>PM-KISAN eligibility</h1>
<p>Under PM-KISAN every eligible farmer family receives 6000 rupees per year in three equal instalments.</p>
<p>The money is transferred directly into the bank accounts of the farmer families through DBT.</p>
<p>Institutional landholders and income tax payers are not eligible for the scheme benefits.</p>
<p>రైతు కుటుంబాలకు సంవత్సరానికి ఆరు వేల రూపాయలు అందుతాయి.</p></main>
<footer>Copyright footer text</footer></body></html>
"""


def clean_env():
    env = {k: v for k, v in os.environ.items() if k not in KEYS}
    env["DOCUMIND_FEATURES_DB"] = ":memory:"
    return mock.patch.dict(os.environ, env, clear=True)


class _Resp:
    def __init__(self, status=200, headers=None, body=b""):
        self.status = status
        self._headers = {k.lower(): v for k, v in (headers or {}).items()}
        self._buf = io.BytesIO(body)

    def getheader(self, name, default=None):
        return self._headers.get(name.lower(), default)

    def read(self, n=-1):
        return self._buf.read(n)


class _Conn:
    def __init__(self, routes, key):
        self.routes, self.key, self.requested = routes, key, None

    def request(self, method, path, headers=None):
        self.requested = (method, path, headers)

    def getresponse(self):
        return self.routes[self.key + self.requested[1]]

    def close(self):
        pass


def fake_net(routes, dns):
    def resolver(host, port):
        ip = dns[host]
        weblink._check_ip(ip)
        return ip

    def opener(scheme, host, ip, port, timeout):
        return _Conn(routes, f"{scheme}://{host}")
    return resolver, opener


class WebLinkSafetyTest(unittest.TestCase):
    def test_blocks_dangerous_urls(self):
        for url in ("file:///etc/passwd", "ftp://example.com/x",
                    "http://127.0.0.1/", "http://10.0.0.8/admin",
                    "http://169.254.169.254/latest/meta-data/",
                    "http://[::1]/", "http://localhost:80/",
                    "http://0.0.0.0/", "http://192.168.1.1/",
                    "http://[::ffff:127.0.0.1]/", "http://printer.local/",
                    "http://user:pw@example.com/", "http://example.com:8080/",
                    "javascript:alert(1)", "", None, "x" * 3000):
            with self.subTest(url=url):
                with self.assertRaises(weblink.LinkError):
                    weblink.validate_url(url)

    def test_accepts_public_urls(self):
        scheme, host, port, url = weblink.validate_url("https://pmkisan.gov.in/a?b=1#top")
        self.assertEqual((scheme, host, port), ("https", "pmkisan.gov.in", 443))
        self.assertNotIn("#top", url)
        self.assertTrue(weblink.validate_url("example.com/page")[3].startswith("https://"))

    def test_dns_answers_must_all_be_public(self):
        public = (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))
        private = (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.1.2.3", 443))
        with mock.patch("socket.getaddrinfo", return_value=[public]):
            self.assertEqual(weblink.resolve_public("example.com", 443), "93.184.216.34")
        with mock.patch("socket.getaddrinfo", return_value=[public, private]):
            with self.assertRaises(weblink.LinkError):
                weblink.resolve_public("rebind.example", 443)

    def test_redirect_to_private_host_is_blocked(self):
        routes = {"https://good.example/": _Resp(302, {"Location": "http://evil.example/"})}
        resolver, opener = fake_net(routes, {"good.example": "93.184.216.34",
                                             "evil.example": "127.0.0.1"})
        with self.assertRaises(weblink.LinkError):
            weblink.fetch_page("https://good.example/", resolver=resolver, opener=opener)

    def test_size_and_type_limits(self):
        big = _Resp(200, {"Content-Type": "text/html", "Content-Length": str(10 ** 8)}, b"x")
        exe = _Resp(200, {"Content-Type": "application/octet-stream"}, b"MZ")
        stream = _Resp(200, {"Content-Type": "text/html"}, b"a" * (weblink.MAX_HTML_BYTES + 10))
        for resp in (big, exe, stream):
            resolver, opener = fake_net({"https://site.example/": resp},
                                        {"site.example": "93.184.216.34"})
            with self.assertRaises(weblink.LinkError):
                weblink.fetch_page("https://site.example/", resolver=resolver, opener=opener)

    def test_fetch_and_readable_text(self):
        routes = {
            "https://gov.example/old": _Resp(301, {"Location": "/new"}),
            "https://gov.example/new": _Resp(200, {"Content-Type": "text/html; charset=utf-8"},
                                             ARTICLE.encode("utf-8")),
        }
        resolver, opener = fake_net(routes, {"gov.example": "93.184.216.34"})
        page = weblink.fetch_page("https://gov.example/old", resolver=resolver, opener=opener)
        self.assertEqual(page["final_url"], "https://gov.example/new")
        name, title, doc = weblink.build_document(page)
        self.assertEqual(name, "PM Kisan Yojana - Eligibility (gov.example).md")
        self.assertTrue(weblink.source_name("https://gov.example/x", "\u0c06\u0c30\u0c41").startswith("web-gov-example-"))
        self.assertEqual(title, "PM Kisan Yojana - Eligibility")
        self.assertIn("6000 rupees", doc)
        self.assertIn("ఆరు వేల", doc)
        self.assertIn("Source URL: https://gov.example/new", doc)
        for junk in ("do not index me", "color:red", "Copyright footer", "Login | Menu"):
            self.assertNotIn(junk, doc)

    def test_page_without_text(self):
        page = {"final_url": "https://x.example/", "content_type": "text/html",
                "body": b"<html><body><script>app()</script></body></html>"}
        with self.assertRaises(weblink.LinkError):
            weblink.build_document(page)


class AppFlowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = full_app()

    def setUp(self):
        self._env = clean_env()
        self._env.start()
        history.set_backend(None)

    def tearDown(self):
        history.set_backend(None)
        self._env.stop()

    def test_link_is_indexed_and_answered_with_citation(self):
        page = {"url": "https://gov.example/new", "final_url": "https://gov.example/new",
                "content_type": "text/html", "body": ARTICLE.encode("utf-8")}
        with mock.patch.object(weblink, "fetch_page", return_value=page):
            status, body = cf.link_to_session(self.app, None, {
                "url": "https://gov.example/new", "session_id": SESSION})
        self.assertEqual(status, 200, body)
        self.assertIn("gov.example", body["source"])
        status, answer = self.app.ask({"question": "How much money does a farmer family get per year?",
                                       "session_id": SESSION, "source": body["source"]})
        self.assertEqual(status, 200)
        self.assertIn(body["source"], json.dumps(answer["citations"]))
        self.assertIn("6000", answer["answer"])

    def test_link_errors_are_422(self):
        status, body = cf.link_to_session(self.app, None, {"url": "http://127.0.0.1/", "session_id": SESSION})
        self.assertEqual(status, 422)
        self.assertEqual(body["code"], "link_error")

    def test_ocr_without_engines_falls_back_to_browser(self):
        status, body = ocr.extract({"image_base64": base64.b64encode(PNG).decode(), "language": "te"})
        self.assertEqual(status, 503)
        self.assertEqual(body["fallback"], "browser")
        self.assertEqual(body["browser_langs"], "eng+tel")
        self.assertEqual(ocr.status()["ocr"], "browser")

    def test_ocr_validation(self):
        self.assertEqual(ocr.extract({})[0], 400)
        self.assertEqual(ocr.extract({"image_base64": "%%%"})[0], 400)
        self.assertEqual(ocr.extract({"image_base64": base64.b64encode(b"MZ\x90 not an image").decode()})[0], 400)
        self.assertEqual(ocr.extract("nope")[0], 400)

    def test_ocr_with_hf_vision_and_indexing(self):
        reply = {"choices": [{"message": {"content": "आधार कार्ड\nनाम: राम कुमार\nजन्म तिथि 01/01/1990"}}]}
        with mock.patch.dict(os.environ, {"HF_TOKEN": "hf_test"}), \
                mock.patch.object(ocr, "hf_json", return_value=reply) as call:
            status, body = cf.ocr_and_index(self.app, None, {
                "image_base64": "data:image/png;base64," + base64.b64encode(PNG).decode(),
                "language": "hi", "index": True, "session_id": SESSION, "filename": "aadhaar.png"})
        self.assertEqual(status, 200, body)
        self.assertEqual(body["engine"], "hf-vision")
        self.assertTrue(body["indexed"])
        self.assertIn("राम कुमार", body["text"])
        prompt = call.call_args[0][1]["messages"][0]["content"][0]["text"]
        self.assertIn("Hindi", prompt)
        self.assertIn("aadhaar.txt", json.dumps(body["upload"]["uploads"]))

    def test_ocr_provider_failure_falls_back(self):
        with mock.patch.dict(os.environ, {"HF_TOKEN": "hf_test"}), \
                mock.patch.object(ocr, "hf_json", side_effect=ocr.HFError("quota", 429)):
            status, body = ocr.extract({"image_base64": base64.b64encode(PNG).decode()})
        self.assertEqual(status, 502)
        self.assertEqual(body["fallback"], "browser")
        self.assertEqual(body["code"], "quota")

    def test_ocr_no_text_marker(self):
        self.assertEqual(ocr.clean_text("NO_TEXT"), "")
        self.assertEqual(ocr.clean_text("\x60\x60\x60\nhello\n\x60\x60\x60"), "hello")

    def test_study_from_uploaded_document(self):
        status, _ = self.app.upload({"session_id": SESSION, "filename": "polity.txt", "text": (
            "The Constitution of India was adopted on 26 November 1949 by the Constituent Assembly. "
            "It came into effect on 26 January 1950, which is celebrated as Republic Day. "
            "Dr B R Ambedkar chaired the Drafting Committee of the Constituent Assembly. "
            "The Preamble declares India a sovereign socialist secular democratic republic. "
            "Fundamental Rights are described in Part III of the Constitution. "
            "The Directive Principles of State Policy are listed in Part IV of the Constitution. "
            "The President of India is the constitutional head of the Union executive.")})
        self.assertEqual(status, 200)
        status, body = cf.study_set(self.app, None, {"session_id": SESSION, "source": "polity.txt", "count": 5})
        self.assertEqual(status, 200, body)
        s = body["study"]
        self.assertEqual(s["method"], "extractive")
        self.assertGreaterEqual(len(s["mcqs"]), 3)
        for m in s["mcqs"]:
            self.assertEqual(len(m["options"]), 4)
            self.assertEqual(len({o.lower() for o in m["options"]}), 4)
            self.assertIn(m["answer_index"], range(4))
            self.assertIn("_____", m["question"])
            self.assertTrue(m["explanation"])
        self.assertTrue(s["flashcards"])

    def test_study_topic_from_corpus_and_errors(self):
        status, body = cf.study_set(self.app, None, {"topic": "Anmeldung Buergeramt Berlin", "count": 3})
        self.assertEqual(status, 200, body)
        self.assertTrue(body["study"]["mcqs"])
        self.assertEqual(cf.study_set(self.app, None, {})[0], 400)
        self.assertEqual(cf.study_set(self.app, None, {"source": "missing.txt", "session_id": SESSION})[0], 400)
        self.assertEqual(cf.study_set(self.app, None, {"text": "Too short."})[0], 422)

    def test_study_uses_llm_json_when_available(self):
        good = json.dumps({"mcqs": [
            {"question": "Capital of Telangana?", "options": ["A) Hyderabad", "B) Chennai", "C) Pune", "D) Patna"],
             "answer": "A", "explanation": "Hyderabad is the capital."},
            {"question": "Largest state by area?", "options": ["Goa", "Rajasthan", "Kerala", "Assam"],
             "answer_index": 1, "explanation": "Rajasthan."},
            {"question": "bad", "options": ["x", "x", "y", "z"], "answer_index": 0}]})
        s = study.generate("India", "India facts " * 50, 5, "en", llm=lambda m: "Sure!\n" + good)
        self.assertEqual(s["method"], "ai")
        self.assertEqual(len(s["mcqs"]), 2)
        self.assertEqual(s["mcqs"][0]["options"][0], "Hyderabad")
        self.assertEqual(s["mcqs"][0]["answer_index"], 0)
        broken = study.generate("T", ARTICLE, 4, llm=lambda m: (_ for _ in ()).throw(RuntimeError()))
        self.assertEqual(broken["method"], "extractive")

    def test_deterministic_study_handles_indic_text(self):
        text = ("తెలంగాణ రాష్ట్రం రాజధాని హైదరాబాద్ నగరం చాలా పెద్దది. "
                "గోదావరి నది తెలంగాణ రాష్ట్రంలో ప్రవహించే ముఖ్యమైన నది. "
                "చార్మినార్ హైదరాబాద్ నగరంలో ఉన్న ప్రసిద్ధ కట్టడం చాలా పాతది. "
                "బతుకమ్మ పండుగ తెలంగాణ రాష్ట్రంలో ఘనంగా జరుపుకునే పండుగ.")
        s = study.deterministic_set("తెలంగాణ", text, 4)
        self.assertTrue(s["mcqs"])
        for m in s["mcqs"]:
            self.assertEqual(len(set(m["options"])), 4)

    def test_voice_without_token_falls_back(self):
        audio = base64.b64encode(b"\x1a\x45\xdf\xa3" + b"0" * 4000).decode()
        status, body = voice.transcribe({"audio_base64": audio, "mime": "audio/webm;codecs=opus"})
        self.assertEqual(status, 503)
        self.assertEqual(body["fallback"], "browser")
        self.assertEqual(voice.status()["stt"], "browser")
        self.assertEqual(voice.transcribe({"audio_base64": audio, "mime": "video/x-msvideo"})[0], 400)
        self.assertEqual(voice.transcribe({"mime": "audio/webm"})[0], 400)
        huge = base64.b64encode(b"0" * (voice.MAX_AUDIO_BYTES + 1)).decode()
        self.assertEqual(voice.transcribe({"audio_base64": huge})[0], 413)

    def test_voice_whisper_with_language_hint(self):
        audio = base64.b64encode(b"RIFF" + b"0" * 4000).decode()
        with mock.patch.dict(os.environ, {"HF_TOKEN": "hf_test"}), \
                mock.patch.object(voice, "hf_json", return_value={"text": " నమస్కారం,  ఎలా ఉన్నారు? "}) as call:
            status, body = voice.transcribe({"audio_base64": audio, "mime": "audio/wav", "language": "te"})
        self.assertEqual(status, 200)
        self.assertEqual(body["text"], "నమస్కారం, ఎలా ఉన్నారు?")
        self.assertEqual(call.call_args[0][1]["parameters"]["generate_kwargs"]["language"], "telugu")
        self.assertIn("whisper-large-v3-turbo", call.call_args[0][0])

    def test_voice_retries_without_hint_and_reports_quota(self):
        audio = base64.b64encode(b"RIFF" + b"0" * 4000).decode()
        with mock.patch.dict(os.environ, {"HF_TOKEN": "hf_test"}), \
                mock.patch.object(voice, "hf_json", side_effect=voice.HFError("bad_request", 400)), \
                mock.patch.object(voice, "hf_post", return_value=(b'{"text":"hello"}', "application/json")):
            status, body = voice.transcribe({"audio_base64": audio, "mime": "audio/wav", "language": "hi"})
        self.assertEqual((status, body["text"], body["language"]), (200, "hello", "auto"))
        with mock.patch.dict(os.environ, {"HF_TOKEN": "hf_test"}), \
                mock.patch.object(voice, "hf_post", side_effect=voice.HFError("quota", 429)):
            status, body = voice.transcribe({"audio_base64": audio, "mime": "audio/wav"})
        self.assertEqual((status, body["fallback"], body["code"]), (502, "browser", "quota"))

    def test_server_tts_is_opt_in(self):
        self.assertEqual(voice.speak({"text": "నమస్తే", "language": "te"})[0], 503)
        self.assertEqual(voice.speak({"text": "x", "language": "zz"})[0], 400)
        with mock.patch.dict(os.environ, {"HF_TOKEN": "hf_test", "DOCUMIND_SERVER_TTS": "1"}), \
                mock.patch.object(voice, "hf_post", return_value=(b"fLaC....", "audio/flac")) as call:
            status, body = voice.speak({"text": "నమస్తే", "language": "te"})
        self.assertEqual(status, 200)
        self.assertEqual(body["mime"], "audio/flac")
        self.assertIn("mms-tts-tel", call.call_args[0][0])

    def test_hf_token_never_leaks_in_errors(self):
        err = urllib.error.HTTPError("u", 403, "Forbidden", {}, io.BytesIO(b"token hf_secret bad"))
        with mock.patch.dict(os.environ, {"HF_TOKEN": "hf_secret"}), \
                mock.patch("urllib.request.urlopen", side_effect=err):
            status, body = voice.transcribe({"audio_base64": base64.b64encode(b"0" * 2000).decode(),
                                             "mime": "audio/wav"})
        self.assertEqual(status, 502)
        self.assertNotIn("hf_secret", json.dumps(body))


class HistoryTest(unittest.TestCase):
    def tearDown(self):
        history.set_backend(None)

    def test_owner_keys(self):
        self.assertEqual(history.owner_key({"id": 7}, None), "u:7")
        dev = history.owner_key(None, "a" * 32)
        self.assertTrue(dev.startswith("d:") and "a" * 32 not in dev)
        for bad in (None, "", "short", "z" * 40, "a" * 65):
            self.assertIsNone(history.owner_key(None, bad))

    def test_clean_turns(self):
        turns = [{"role": "system", "content": "x"}, "junk",
                 {"role": "user", "content": "q" * 20000, "extra": 1},
                 {"role": "assistant", "content": "a", "question": "q",
                  "data": {"citations": [{"n": 1, "title": "T", "url": "javascript:alert(1)"},
                                         {"n": 2, "source": "s.md", "url": "https://ok.example/"}],
                           "trust_panel": {"big": "x" * 5000}}}]
        out = history.clean_turns(turns)
        self.assertEqual([t["role"] for t in out], ["user", "assistant"])
        self.assertEqual(len(out[0]["content"]), history.MAX_TURN_CHARS)
        self.assertNotIn("extra", out[0])
        self.assertNotIn("url", out[1]["citations"][0])
        self.assertEqual(out[1]["citations"][1]["url"], "https://ok.example/")
        self.assertNotIn("trust_panel", json.dumps(out))

    def test_local_backend_shares(self):
        history.set_backend(history.SqliteShares(":memory:"))
        self.assertEqual(history.list_chats("d:x"), (200, {"backend": "local", "chats": [],
                                                          "message": "Chats are kept in this browser."}))
        self.assertEqual(history.create_share("d:x", {"turns": [{"role": "user", "content": "hi"}]})[0], 400)
        status, body = history.create_share("d:x", {"title": "Ration card", "turns": [
            {"role": "user", "content": "How to apply?"}, {"role": "assistant", "content": "Visit the portal."}]})
        self.assertEqual(status, 200)
        self.assertFalse(body["persistent"])
        status, share = history.get_share(body["id"])
        self.assertEqual(share["share"]["title"], "Ration card")
        self.assertEqual(history.get_share("nope!")[0], 404)
        self.assertEqual(history.get_share("A" * 12)[0], 404)

    def test_supabase_flow_with_fake_backend(self):
        class Fake:
            kind, persistent = "supabase", True

            def __init__(self):
                self.rows = {}

            def list_chats(self, owner):
                return [dict(v, id=k[1]) for k, v in self.rows.items() if k[0] == owner]

            def save_chat(self, owner, cid, title, turns, updated):
                self.rows[(owner, cid)] = {"title": title, "turns": turns, "updated": updated}

            def rename_chat(self, owner, cid, title):
                if (owner, cid) in self.rows:
                    self.rows[(owner, cid)]["title"] = title
                    return True
                return False

            def delete_chat(self, owner, cid):
                return self.rows.pop((owner, cid), None) is not None
        fake = Fake()
        history.set_backend(fake)
        owner = history.owner_key(None, "b" * 32)
        self.assertEqual(history.save_chat(owner, {"id": "bad id!"})[0], 400)
        self.assertEqual(history.save_chat(None, {"id": "c1234"})[0], 400)
        self.assertEqual(history.save_chat(owner, {"id": "c1234", "title": "  GST   help ",
                                                   "turns": [{"role": "user", "content": "GST?"}]})[0], 200)
        _, listed = history.list_chats(owner)
        self.assertEqual(listed["chats"][0]["title"], "GST help")
        self.assertEqual(history.list_chats(history.owner_key(None, "c" * 32))[1]["chats"], [])
        self.assertTrue(history.rename_chat(owner, {"id": "c1234", "title": "GST"})[1]["renamed"])
        self.assertTrue(history.delete_chat(owner, "c1234")[1]["deleted"])
        self.assertFalse(history.delete_chat(owner, "c1234")[1]["deleted"])

    def test_supabase_requests_are_owner_scoped(self):
        seen = []

        class R(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        def fake_urlopen(req, timeout=None):
            seen.append(req)
            return R(b"[]")
        backend = history.SupabaseHistory("https://proj.supabase.co", "service-key")
        with mock.patch("urllib.request.urlopen", side_effect=fake_urlopen):
            backend.save_chat("d:abc", "c1234", "T", [], 5)
            backend.list_chats("d:abc")
            backend.delete_chat("d:abc", "c1234")
        self.assertIn("on_conflict=owner_key%2Cid", seen[0].full_url)
        self.assertIn("merge-duplicates", seen[0].get_header("Prefer"))
        for req in seen[1:]:
            self.assertIn("owner_key=eq.d%3Aabc", req.full_url)
        with self.assertRaises(history.HistoryError):
            history.SupabaseHistory("http://evil.example", "k")

    def test_migration_file(self):
        sql = (ROOT / "supabase" / "migrations" / "20261216_core_features.sql").read_text()
        for needle in ("documind_conversations", "documind_shares",
                       "primary key (owner_key, id)", "enable row level security",
                       "revoke all on public.documind_shares from anon"):
            self.assertIn(needle, sql)


class UiAssetsTest(unittest.TestCase):
    def test_no_html_sinks(self):
        for js in (FEATURES_JS, SHARE_JS):
            for sink in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function"):
                self.assertNotIn(sink, js)
        self.assertNotRegex(SHARE_HTML, r"<script\b[^>]*>[^<]+</script>")
        self.assertNotRegex(SHARE_HTML, r"\son[a-z]+\s*=")

    def test_ui_wiring(self):
        self.assertIn('/static/features.js', INDIA_HTML)
        self.assertIn('/static/features.css', INDIA_HTML)
        for hook in ("chatItem", "beforeAsk", "serverOcr", "ocrLangs", "shareChat",
                     "answerDone", "speakFallback", "chatsSaved", "window.DocuMind ="):
            self.assertIn(hook, INDIA_JS)
        for route in ("/api/voice/transcribe", "/api/ocr", "/api/link", "/api/study",
                      "/api/history", "/api/share", "/api/features/status"):
            self.assertIn(route, FEATURES_JS)
        for code in ("te-IN", "hi-IN", "ta-IN", "kn-IN", "ml-IN", "bn-IN", "mr-IN", "gu-IN", "en-IN"):
            self.assertIn(code, INDIA_JS)
        self.assertIn("microphone=(self)", SECURITY_HEADERS["Permissions-Policy"])


class LiveServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._env = clean_env()
        cls._env.start()
        history.set_backend(None)
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(full_app()))
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        history.set_backend(None)
        cls._env.stop()

    def req(self, path, method="GET", body=None, headers=None):
        data = json.dumps(body).encode() if body is not None else None
        h = {"Content-Type": "application/json"} if data else {}
        h.update(headers or {})
        request = urllib.request.Request(self.base + path, data=data, method=method, headers=h)
        try:
            with urllib.request.urlopen(request, timeout=10) as r:
                raw = r.read()
                return r.status, raw, r.headers
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read(), exc.headers

    def test_static_and_status(self):
        status, raw, headers = self.req("/static/features.js")
        self.assertEqual(status, 200)
        self.assertIn("javascript", headers["Content-Type"])
        self.assertIn(b"DocuMindHooks", raw)
        self.assertIn("microphone=(self)", headers["Permissions-Policy"])
        status, raw, _ = self.req("/api/features/status")
        data = json.loads(raw)
        self.assertEqual(data["voice"]["stt"], "browser")
        self.assertEqual(data["ocr"]["ocr"], "browser")
        self.assertEqual(data["history"]["history"], "local")

    def test_share_roundtrip_and_page(self):
        status, raw, _ = self.req("/api/share", "POST", {"title": "Aadhaar update", "turns": [
            {"role": "user", "content": "How do I update my address?"},
            {"role": "assistant", "content": "Use **myAadhaar** online.",
             "data": {"citations": [{"n": 1, "title": "UIDAI", "url": "https://uidai.gov.in/"}]}}]})
        self.assertEqual(status, 200, raw)
        share = json.loads(raw)
        self.assertTrue(share["url"].startswith("/share/"))
        status, raw, headers = self.req(share["url"])
        self.assertEqual(status, 200)
        self.assertIn(b"/static/share.js", raw)
        self.assertEqual(headers["X-Robots-Tag"], "noindex")
        status, raw, _ = self.req("/api/share/" + share["id"])
        self.assertEqual(json.loads(raw)["share"]["turns"][1]["citations"][0]["url"], "https://uidai.gov.in/")
        self.assertEqual(self.req("/api/share/doesnotexist1")[0], 404)

    def test_history_local_and_validation(self):
        self.assertEqual(self.req("/api/history")[0], 400)
        status, raw, _ = self.req("/api/history", headers={"X-DocuMind-Owner": "d" * 32})
        self.assertEqual((status, json.loads(raw)["backend"]), (200, "local"))
        status, raw, _ = self.req("/api/history/c1234", "DELETE", headers={"X-DocuMind-Owner": "d" * 32})
        self.assertEqual(status, 200)

    def test_post_routes(self):
        status, raw, _ = self.req("/api/link", "POST", {"url": "http://169.254.169.254/", "session_id": SESSION})
        self.assertEqual(status, 422)
        status, raw, _ = self.req("/api/study", "POST", {"text": ARTICLE * 2, "count": 3})
        self.assertEqual(status, 200, raw)
        self.assertTrue(json.loads(raw)["study"]["mcqs"])
        status, raw, _ = self.req("/api/ocr", "POST", {"image_base64": base64.b64encode(PNG).decode()})
        self.assertEqual((status, json.loads(raw)["fallback"]), (503, "browser"))
        status, raw, _ = self.req("/api/voice/transcribe", "POST", {"audio_base64": base64.b64encode(b"0" * 3000).decode(), "mime": "audio/webm"})
        self.assertEqual((status, json.loads(raw)["fallback"]), (503, "browser"))
        self.assertEqual(self.req("/api/study", "POST")[0], 400)


if __name__ == "__main__":
    unittest.main()
