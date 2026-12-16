"""v15.1: speed layer (rag/perf) + learning from users (rag/learning)."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import time
import unittest
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from rag import answer as answer_mod  # noqa: E402
from rag.learning import pii  # noqa: E402
from rag.learning.learned import LEARNED_SOURCE, LearnedIndex  # noqa: E402
from rag.learning.service import LearningService, reset_service  # noqa: E402
from rag.learning.store import LocalBackend, SupabaseBackend, backend_from_env  # noqa: E402
from rag.perf.cache import TTLCache, cached_search, normalize_question  # noqa: E402
from rag.perf.fastpath import IST, arithmetic, fast_answer  # noqa: E402
from rag.perf.hedge import hedged_call, hedged_stream  # noqa: E402
from rag.perf.prompt import max_tokens_for, trim_messages  # noqa: E402
from rag.web import RagWebApp  # noqa: E402

_PROVIDER_PREFIXES = ("DOCUMIND_", "LLM_", "NVIDIA_", "OPENAI_", "HF_", "HUGGINGFACE",
                      "PERPLEXITY", "DEEPSEEK", "SUPABASE", "LLAMACPP", "DECIDER",
                      "AI_", "LEARNING_", "PERF_", "RESPONSE_CACHE")


class _CleanEnv(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        env = {k: v for k, v in os.environ.items() if not k.startswith(_PROVIDER_PREFIXES)}
        env.update({"LEARNING_DIR": self._tmp.name + "/learning",
                    "LEARNING_BACKEND": "local", "DOCUMIND_DB_PATH": "none",
                    "DOCUMIND_FEEDBACK_PATH": self._tmp.name + "/fb.jsonl"})
        self._env = mock.patch.dict(os.environ, env, clear=True)
        self._env.start()
        reset_service()
        answer_mod.reset_ai_state()

    def tearDown(self):
        reset_service()
        answer_mod.reset_ai_state()
        self._env.stop()
        self._tmp.cleanup()


_APP = None


def _app() -> RagWebApp:
    global _APP
    if _APP is None:
        _APP = RagWebApp.from_directories(ROOT / "data" / "corpus", ROOT / "data" / "datasets")
    _APP._cache.clear()
    return _APP


# ---------------------------------------------------------------- perf ----

class TestCache(unittest.TestCase):
    def test_lru_eviction_and_ttl(self):
        now = [0.0]
        c = TTLCache(maxsize=2, ttl=10, clock=lambda: now[0])
        c.put("a", 1)
        c.put("b", 2)
        self.assertEqual(c.get("a"), 1)  # a is now most recent
        c.put("c", 3)                    # evicts b
        self.assertIsNone(c.get("b"))
        self.assertEqual(c.get("c"), 3)
        now[0] = 11
        self.assertIsNone(c.get("a"))    # expired
        self.assertEqual(c.stats()["hits"], 2)

    def test_tag_invalidation_and_disabled(self):
        c = TTLCache(maxsize=10, ttl=100)
        c.put("k1", "x", tags=("what is bm25",))
        c.put("k2", "y", tags=("what is bm25",))
        c.put("k3", "z", tags=("other",))
        self.assertEqual(c.invalidate_tag("what is bm25"), 2)
        self.assertIsNone(c.get("k1"))
        self.assertEqual(c.get("k3"), "z")
        off = TTLCache(maxsize=0)
        off.put("a", 1)
        self.assertIsNone(off.get("a"))

    def test_normalize_question(self):
        self.assertEqual(normalize_question("Please tell me: What is BM25??"), "what is bm25")
        self.assertEqual(normalize_question("WHAT is   bm25"), "what is bm25")
        # Indic letters and combining marks survive, punctuation does not
        self.assertEqual(normalize_question("भारत की राजधानी क्या है?"), "भारत की राजधानी क्या है")
        self.assertEqual(normalize_question("తెలంగాణ రాజధాని ఏది?"), "తెలంగాణ రాజధాని ఏది")

    def test_cached_search_identity(self):
        app = _app()
        r1 = cached_search(app.retriever, "What is BM25?", top_k=3)
        r2 = cached_search(app.retriever, "What is BM25?", top_k=3)
        self.assertEqual([r.chunk.chunk_id for r in r1], [r.chunk.chunk_id for r in r2])
        self.assertIs(r1[0], r2[0])  # served from the memo
        direct = app.retriever.search("What is BM25?", top_k=3)
        self.assertEqual([r.chunk.chunk_id for r in direct], [r.chunk.chunk_id for r in r1])


class TestFastPath(_CleanEnv):
    def test_arithmetic(self):
        self.assertEqual(arithmetic("what is 12*7"), "12×7 = **84**")
        self.assertIn("360", arithmetic("15% of 2400"))
        self.assertIn("49", arithmetic("(3+4)^2"))
        self.assertIn("2.5", arithmetic("10 divided by 4"))
        for q in ("2026-12-16", "Python 3.11", "call 9848012345", "what is BM25",
                  "explain x", "2**999999"):
            self.assertIsNone(arithmetic(q), q)

    def test_identity_date_time_bye(self):
        self.assertIn("Lokesh Chamakuri", fast_answer("Who are you?"))
        self.assertIn("Documind", fast_answer("నువ్వు ఎవరు?"))
        self.assertIn("Documind", fast_answer("tum kaun ho"))
        now = datetime(2026, 12, 16, 9, 5, tzinfo=IST)
        self.assertIn("16 December 2026", fast_answer("today's date", now=now))
        self.assertIn("9:05 AM", fast_answer("what time is it?", now=now))
        self.assertIn("Bye", fast_answer("bye"))
        for q in ("hi", "What is photosynthesis?", "write a python function",
                  "who are you voting for in the election and why"):
            self.assertIsNone(fast_answer(q), q)

    def test_switch_off(self):
        os.environ["PERF_FAST_PATH"] = "0"
        self.assertIsNone(fast_answer("what is 2+2"))

    def test_web_fast_path_skips_model(self):
        app = _app()
        with mock.patch.object(answer_mod, "_stream_provider",
                               side_effect=AssertionError("no model call")):
            status, body = app.ask({"question": "what is 12*7"})
        self.assertEqual(status, 200)
        self.assertIn("84", body["answer"])
        self.assertEqual(body["mode"], "chat")
        events = list(app.ask_stream({"question": "Who are you?"}))
        deltas = "".join(e["data"]["text"] for e in events if e["event"] == "delta")
        self.assertIn("Documind", deltas)


class TestPrompt(_CleanEnv):
    def test_trim_keeps_system_and_last(self):
        msgs = [{"role": "system", "content": "S"}]
        for i in range(10):
            msgs.append({"role": "user", "content": f"u{i} " + "x" * 3000})
            msgs.append({"role": "assistant", "content": f"a{i} " + "y" * 3000})
        msgs.append({"role": "user", "content": "final question"})
        out = trim_messages(msgs)
        self.assertEqual(out[0], {"role": "system", "content": "S"})
        self.assertEqual(out[-1]["content"], "final question")
        self.assertLessEqual(len(out), 1 + 6 + 1)
        self.assertEqual(out[1]["role"], "user")
        self.assertLessEqual(sum(len(m["content"]) for m in out), 12000)
        self.assertTrue(all(len(m["content"]) <= 1500 for m in out[1:-1]))
        self.assertEqual(len(msgs[1]["content"]), 3003)  # input untouched

    def test_trim_cuts_huge_context_in_middle(self):
        out = trim_messages([{"role": "user", "content": "A" * 20000 + "QUESTION"}],
                            max_chars=5000)
        self.assertLessEqual(len(out[0]["content"]), 5000)
        self.assertTrue(out[0]["content"].endswith("QUESTION"))

    def test_short_prompt_unchanged(self):
        msgs = [{"role": "system", "content": "s"}, {"role": "user", "content": "q"}]
        self.assertEqual(trim_messages(msgs), msgs)

    def test_max_tokens(self):
        self.assertEqual(max_tokens_for(), 1024)
        self.assertEqual(max_tokens_for("llamacpp"), 512)
        os.environ["AI_MAX_TOKENS"] = "600"
        os.environ["NVIDIA_MAX_TOKENS"] = "300"
        self.assertEqual(max_tokens_for("documind"), 600)
        self.assertEqual(max_tokens_for("nvidia"), 300)
        p = answer_mod._chat_payload("m", [{"role": "user", "content": "q"}],
                                     stream=True, provider="nvidia")
        self.assertEqual(p["max_tokens"], 300)
        p = answer_mod._chat_payload("m", [{"role": "user", "content": "q"}],
                                     stream=False, max_tokens=4096)
        self.assertEqual(p["max_tokens"], 4096)


class TestHedge(unittest.TestCase):
    @staticmethod
    def _gen(name, delay, tokens=3, fail=None, log=None):
        def run():
            time.sleep(delay)
            if fail:
                raise fail
            for i in range(tokens):
                if log is not None:
                    log.append(f"{name}{i}")
                yield f"{name}{i} "
                time.sleep(0.01)
        return run

    def test_slow_primary_is_raced_and_cancelled(self):
        log = []
        gens = {"own": self._gen("own", 2.0, log=log), "fb": self._gen("fb", 0.05)}
        firsts = []
        started = time.monotonic()
        text = "".join(hedged_stream(["own", "fb"], lambda p: gens[p](),
                                     hedge_after=0.2,
                                     on_first_token=lambda p, t: firsts.append(p)))
        elapsed = time.monotonic() - started
        self.assertEqual(text, "fb0 fb1 fb2 ")
        self.assertEqual(firsts, ["fb"])
        self.assertLess(elapsed, 1.0)
        time.sleep(2.2)
        self.assertLessEqual(len(log), 1)  # loser stopped after (at most) one piece

    def test_fast_failure_falls_back_immediately(self):
        errors = []
        gens = {"own": self._gen("own", 0.0, fail=answer_mod.AIError("quota_exceeded")),
                "fb": self._gen("fb", 0.0)}
        started = time.monotonic()
        text = "".join(hedged_stream(["own", "fb"], lambda p: gens[p](), hedge_after=5,
                                     on_error=lambda p, e: errors.append((p, e.category))))
        self.assertEqual(text, "fb0 fb1 fb2 ")
        self.assertEqual(errors, [("own", "quota_exceeded")])
        self.assertLess(time.monotonic() - started, 1.0)

    def test_all_fail_raises_last(self):
        gens = {"a": self._gen("a", 0, fail=answer_mod.AIError("timeout")),
                "b": self._gen("b", 0, fail=answer_mod.AIError("auth"))}
        with self.assertRaises(answer_mod.AIError) as ctx:
            list(hedged_stream(["a", "b"], lambda p: gens[p](), hedge_after=1))
        self.assertEqual(ctx.exception.category, "auth")

    def test_hedging_off_is_serial(self):
        calls = []

        def open_stream(p):
            calls.append(p)
            return self._gen(p, 0.3)()
        text = "".join(hedged_stream(["a", "b"], open_stream, hedge_after=0))
        self.assertEqual(text, "a0 a1 a2 ")
        self.assertEqual(calls, ["a"])

    def test_empty_stream_counts_as_failure(self):
        gens = {"a": self._gen("a", 0, tokens=0), "b": self._gen("b", 0)}
        text = "".join(hedged_stream(["a", "b"], lambda p: gens[p](), hedge_after=5,
                                     empty_error=lambda: answer_mod.AIError("empty_response")))
        self.assertEqual(text, "b0 b1 b2 ")

    def test_mid_stream_failure_keeps_partial(self):
        def broken():
            yield "part "
            raise answer_mod.AIError("network")
        text = "".join(hedged_stream(["a"], lambda p: broken(), hedge_after=1))
        self.assertEqual(text, "part ")

    def test_hedged_call(self):
        def call(p):
            time.sleep(1.5 if p == "slow" else 0.05)
            return p + "-answer"
        started = time.monotonic()
        self.assertEqual(hedged_call(["slow", "fast"], call, hedge_after=0.2), "fast-answer")
        self.assertLess(time.monotonic() - started, 1.2)


class _Mock:
    """Tiny OpenAI-compatible SSE server."""

    def __init__(self, name, ttft):
        self.name, self.ttft, self.calls = name, ttft, 0
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):  # noqa: N802
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                outer.calls += 1
                outer.last = body
                try:
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.end_headers()
                    time.sleep(outer.ttft)
                    for i in range(3):
                        chunk = {"choices": [{"delta": {"content": f"{outer.name}{i} "}}]}
                        self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode())
                        self.wfile.flush()
                    self.wfile.write(b"data: [DONE]\n\n")
                except (BrokenPipeError, ConnectionResetError):
                    pass
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}/v1"

    def close(self):
        self.server.shutdown()
        self.server.server_close()


class TestProviders(_CleanEnv):
    def test_llamacpp_provider_order_and_key(self):
        os.environ.update({"DOCUMIND_BASE_URL": "https://own.example/v1", "DOCUMIND_API_KEY": "k1",
                           "LLAMACPP_BASE_URL": "https://lokeshue-documind-cpu.hf.space/v1",
                           "HF_TOKEN": "hf_test", "NVIDIA_API_KEY": "nv"})
        configs = answer_mod.env_llm_configs()
        self.assertEqual([c.provider for c in configs], ["documind", "llamacpp", "nvidia"])
        cpu = configs[1]
        self.assertEqual(cpu.api_key, "hf_test")  # HF Space: server HF token reused
        self.assertEqual(cpu.model, "documind-1b")
        self.assertEqual(answer_mod._provider_timeout(cpu, 18), 60)
        os.environ["LLAMACPP_TIMEOUT_SECONDS"] = "90"
        self.assertEqual(answer_mod._provider_timeout(cpu, 18), 90)
        self.assertTrue(answer_mod.ai_status() is not None)

    def test_llamacpp_requires_base_url_and_safe_scheme(self):
        os.environ["LLAMACPP_API_KEY"] = "x"
        self.assertEqual(answer_mod.env_llm_configs(), [])
        os.environ["LLAMACPP_BASE_URL"] = "http://example.com/v1"   # plain http, not local
        self.assertEqual(answer_mod.env_llm_configs(), [])
        os.environ["LLAMACPP_BASE_URL"] = "http://localhost:8080/v1"
        self.assertEqual(answer_mod.env_llm_configs()[0].provider, "llamacpp")

    def test_stream_chat_text_hedges_to_fallback(self):
        own, fb = _Mock("own", 3.0), _Mock("fb", 0.05)
        try:
            os.environ.update({"DOCUMIND_BASE_URL": own.url, "DOCUMIND_API_KEY": "x",
                               "NVIDIA_BASE_URL": fb.url, "NVIDIA_API_KEY": "x",
                               "AI_HEDGE_AFTER_SECONDS": "0.5"})
            cfg = answer_mod.env_llm_config()
            started = time.monotonic()
            pieces = list(answer_mod.stream_chat_text(cfg, [{"role": "user", "content": "hi"}]))
            self.assertLess(time.monotonic() - started, 2.5)
            self.assertEqual("".join(pieces), "fb0 fb1 fb2 ")
            self.assertEqual(own.calls, 1)
            self.assertEqual(fb.calls, 1)
        finally:
            own.close()
            fb.close()

    def test_llamacpp_payload_uses_its_max_tokens(self):
        cpu = _Mock("cpu", 0.0)
        try:
            os.environ.update({"LLAMACPP_BASE_URL": cpu.url.replace("127.0.0.1", "localhost")})
            cfg = answer_mod.env_llm_config()
            self.assertEqual(cfg.provider, "llamacpp")
            text = "".join(answer_mod.stream_chat_text(cfg, [{"role": "user", "content": "q"}]))
            self.assertEqual(text, "cpu0 cpu1 cpu2 ")
            self.assertEqual(cpu.last["max_tokens"], 512)
        finally:
            cpu.close()


class TestWebCache(_CleanEnv):
    def test_normalized_question_hits_cache(self):
        app = _app()
        s1, b1 = app.ask({"question": "What is BM25?"})
        with mock.patch("rag.web.answer_question",
                        side_effect=AssertionError("should be cached")):
            s2, b2 = app.ask({"question": "please tell me what is bm25"})
        self.assertEqual((s1, s2), (200, 200))
        self.assertEqual(b1["answer"], b2["answer"])
        self.assertGreaterEqual(app._cache.stats()["hits"], 1)


# ------------------------------------------------------------ learning ----

class TestPII(unittest.TestCase):
    def test_scrubs_indian_and_german_pii(self):
        cases = {
            "mail me at lokesh.c@example.com": "[EMAIL]",
            "call +91 98480 12345": "[PHONE]",
            "or 9848012345 now": "[PHONE]",
            "landline 040-23456789": "[PHONE]",
            "+49 30 12345678": "[PHONE]",
            "My aadhaar is 2345 6789 0123": "[AADHAAR]",
            "aadhaar 499118665246": "[AADHAAR]",
            "PAN ABCPE1234F": "[PAN]",
            "card 4111 1111 1111 1111": "[CARD]",
            "pay lokesh@okaxis": "[UPI_ID]",
            "I live at Krowelstr. 42, 13581 Berlin": "[ADDRESS]",
            "Flat no 203, Sai Residency, Ameerpet": "[ADDRESS]",
            "12 MG Road, Bengaluru": "[ADDRESS]",
            "IBAN DE89 3704 0044 0532 0130 00": "[IBAN]",
        }
        for text, token in cases.items():
            out = pii.scrub(text)
            self.assertIn(token, out, text)
        self.assertNotIn("13581", pii.scrub("Krowelstr. 42, 13581 Berlin"))

    def test_keeps_normal_text(self):
        for text in ("What is BM25 and how does RRF work in 2024?",
                     "Python 3.11 released in 2022 with 25% speedup",
                     "ROI 7.5% for 5 years on 100000 rupees", "The answer is 42.",
                     "భారతదేశ రాజధాని న్యూఢిల్లీ"):
            self.assertEqual(pii.scrub(text), text)

    def test_checksums(self):
        self.assertTrue(pii.verhoeff_ok("499118665246"))
        self.assertTrue(pii.luhn_ok("4111111111111111"))
        self.assertFalse(pii.luhn_ok("4111111111111112"))
        self.assertEqual(pii.scrub_obj({"a": ["x@y.io"]}), {"a": ["[EMAIL]"]})


class TestLearningService(_CleanEnv):
    def _fb(self, **kw):
        base = {"rating": "like", "question": "What is the capital of Telangana?",
                "answer": "Hyderabad is the capital of Telangana.", "consent": True,
                "session_id": "sess-12345678"}
        base.update(kw)
        return base

    def test_no_consent_stores_no_text(self):
        svc = LearningService()
        status, body = svc.record_feedback(self._fb(consent=False))
        self.assertEqual((status, body["stored"]), (200, "rating_only"))
        self.assertEqual(svc.feedback_rows(), [])
        status, body = svc.record_feedback(self._fb(privacy_mode=True))
        self.assertEqual(body["stored"], "rating_only")
        self.assertFalse(Path(os.environ["LEARNING_DIR"]).exists())

    def test_validation(self):
        svc = LearningService()
        self.assertEqual(svc.record_feedback({"rating": "meh"})[0], 400)
        self.assertEqual(svc.record_feedback(self._fb(question=""))[0], 400)
        self.assertEqual(svc.record_feedback(self._fb(correction=5))[0], 400)
        self.assertEqual(svc.record_feedback(self._fb(correction="x" * 5000))[0], 400)
        self.assertEqual(svc.record_feedback(self._fb(reason="bogus"))[0], 400)
        self.assertEqual(svc.record_feedback("nope")[0], 400)

    def test_consented_feedback_is_scrubbed(self):
        svc = LearningService()
        status, body = svc.record_feedback(self._fb(
            rating="dislike", question="My number is 9848012345, what is my PAN ABCPE1234F?",
            answer="Contact me at a@b.com", correction="Use Krowelstr. 42 instead"))
        self.assertEqual((status, body["stored"], body["status"]), (200, "feedback", "pending"))
        row = svc.feedback_rows()[0]
        blob = json.dumps(row)
        for leaked in ("9848012345", "ABCPE1234F", "a@b.com", "Krowelstr"):
            self.assertNotIn(leaked, blob)
        self.assertNotIn("sess-12345678", blob)  # voter is hashed
        self.assertEqual(row["rating"], "down")

    def test_legacy_v13_export_gets_scrubbed_text(self):
        from rag.feedback import export_training, record_feedback
        svc = LearningService()
        svc.record_feedback(self._fb(question="email x@y.com about it"), 7, legacy=record_feedback)
        export = export_training(7)
        self.assertEqual(export["sft_rows"], 1)
        self.assertNotIn("x@y.com", export["sft_jsonl"])

    def test_log_turn_requires_consent(self):
        svc = LearningService()
        self.assertFalse(svc.log_turn(question="q", answer="a", consent=False))
        self.assertTrue(svc.log_turn(question="call 9848012345", answer="ok", consent=True))
        rows = svc.conversation_rows()
        self.assertEqual(len(rows), 1)
        self.assertIn("[PHONE]", rows[0]["question"])

    def test_upvote_becomes_learned_answer(self):
        svc = LearningService()
        svc.record_feedback(self._fb())
        idx = svc.learned_index()
        self.assertEqual(idx.stats()["learned_answers"], 1)
        match = idx.best_match("what is the capital of telangana")
        self.assertIsNotNone(match)
        self.assertIsNone(idx.best_match("how do volcanoes form"))

    def test_downvotes_cancel_and_demote(self):
        svc = LearningService()
        svc.record_feedback(self._fb(session_id="voter-aaaa1"))
        svc.record_feedback(self._fb(rating="dislike", session_id="voter-bbbb2",
                                     sources=[{"source": "x", "chunk_id": "c-1"}]))
        svc.record_feedback(self._fb(rating="dislike", session_id="voter-cccc3",
                                     sources=[{"source": "x", "chunk_id": "c-1"}]))
        idx = svc.learned_index()
        self.assertEqual(idx.stats()["learned_answers"], 0)
        self.assertEqual(idx.stats()["demoted_chunks"], 1)

    def test_one_vote_per_voter(self):
        os.environ["LEARNING_MIN_UPVOTES"] = "2"
        svc = LearningService()
        svc.record_feedback(self._fb())
        svc.record_feedback(self._fb())  # same session: still one vote
        self.assertEqual(svc.learned_index().stats()["learned_answers"], 0)
        svc.record_feedback(self._fb(session_id="another-voter"))
        self.assertEqual(svc.learned_index().stats()["learned_answers"], 1)

    def test_correction_needs_review(self):
        svc = LearningService()
        _s, body = svc.record_feedback(self._fb(
            rating="dislike", answer="Warangal", correction="Hyderabad is the capital."))
        self.assertEqual(svc.learned_index().stats()["learned_answers"], 0)
        svc.review(body["id"], "approved")
        idx = svc.learned_index()
        self.assertEqual(idx.stats()["learned_answers"], 1)
        self.assertEqual(idx.entries[0].kind, "correction")
        svc.review(body["id"], "rejected")
        self.assertEqual(svc.learned_index().stats()["learned_answers"], 0)
        with self.assertRaises(ValueError):
            svc.review(body["id"], "maybe")

    def test_auto_approve_flag(self):
        os.environ["LEARNING_AUTO_APPROVE_CORRECTIONS"] = "1"
        svc = LearningService()
        svc.record_feedback(self._fb(rating="dislike", answer="Warangal",
                                     correction="Hyderabad."))
        self.assertEqual(svc.learned_index().entries[0].answer, "Hyderabad.")

    def test_disabled(self):
        os.environ["LEARNING_ENABLED"] = "0"
        svc = LearningService()
        self.assertEqual(svc.record_feedback(self._fb())[1]["learning"], "off")
        self.assertIsNone(svc.learned_index())


class TestLearnedRetrieval(_CleanEnv):
    def test_learned_answer_boosted_and_downvoted_chunk_demoted(self):
        app = _app()
        q = "Who maintains the Documind learning loop project?"
        status, body = app.feedback(None, {
            "rating": "like", "question": q, "consent": True,
            "answer": "Lokesh Chamakuri maintains the Documind learning loop project."})
        self.assertEqual((status, body["stored"]), (200, "feedback"))
        prep, err = app._prepare({"question": "who maintains the documind learning loop project"})
        self.assertIsNone(err)
        results = prep["retriever"].search(prep["retrieval_query"], top_k=5)
        self.assertEqual(results[0].chunk.source, LEARNED_SOURCE)
        self.assertIn("Lokesh", results[0].chunk.text)
        # unrelated questions are untouched
        prep2, _ = app._prepare({"question": "What is BM25?"})
        plain = app.retriever.search(prep2["retrieval_query"], top_k=5)
        wrapped = prep2["retriever"].search(prep2["retrieval_query"], top_k=5)
        self.assertEqual([r.chunk.chunk_id for r in plain], [r.chunk.chunk_id for r in wrapped])
        # a source filter never gets learned answers
        filtered = prep["retriever"].search(prep["retrieval_query"], top_k=5,
                                            source=app._sources[0])
        self.assertTrue(all(r.chunk.source != LEARNED_SOURCE for r in filtered))

    def test_downvote_demotes_top_chunk(self):
        app = _app()
        q = "How does hybrid retrieval rank documents?"
        before = app.retriever.search(q, top_k=5)
        self.assertGreaterEqual(len(before), 4)
        top = before[0].chunk.chunk_id
        for voter in ("v-111111", "v-222222", "v-333333"):
            app.feedback(None, {"rating": "dislike", "question": q, "consent": True,
                                "session_id": voter, "answer": "It sorts them alphabetically."})
        prep, _ = app._prepare({"question": q})
        after = prep["retriever"].search(q, top_k=5)
        idx = [r.chunk.chunk_id for r in after]
        self.assertNotEqual(idx[0], top)
        self.assertEqual(len(after), 5)

    def test_feedback_evicts_cache_and_consent_logging(self):
        app = _app()
        app.ask({"question": "What is BM25?"})
        self.assertGreater(app._cache.stats()["size"], 0)
        status, body = app.feedback(None, {"rating": "dislike", "question": "What is BM25?",
                                           "answer": "meh"})
        self.assertEqual(body["stored"], "rating_only")
        self.assertEqual(app._cache.stats()["size"], 0)
        # consented chat turn is logged (scrubbed); privacy mode never logs
        app.ask({"question": "my email is z@z.com, what is BM25?", "learn_consent": True})
        app.ask({"question": "What is TF-IDF?", "learn_consent": True, "privacy_mode": True})
        app.ask({"question": "What is RRF?"})
        from rag.learning import get_service
        rows = get_service().conversation_rows()
        self.assertEqual(len(rows), 1)
        self.assertIn("[EMAIL]", rows[0]["question"])
        stats = app.learning_stats()
        self.assertEqual(stats["learning"]["backend"], "local")
        self.assertIn("hits", stats["cache"])


class _FakePostgrest:
    def __init__(self, fail=False):
        self.rows, self.fail, self.patches = [], fail, []
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, code, payload=b""):
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def do_POST(self):  # noqa: N802
                assert self.headers["apikey"] == "service-key"
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if outer.fail:
                    return self._send(500)
                outer.rows.append((self.path, body))
                self._send(201)

            def do_GET(self):  # noqa: N802
                if outer.fail:
                    return self._send(500)
                rows = [b for p, b in outer.rows if p.startswith("/rest/v1/documind_feedback")]
                self._send(200, json.dumps(rows).encode())

            def do_PATCH(self):  # noqa: N802
                outer.patches.append((self.path, json.loads(
                    self.rfile.read(int(self.headers["Content-Length"])))))
                self._send(204)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"

    def close(self):
        self.server.shutdown()
        self.server.server_close()


class TestStores(_CleanEnv):
    def test_backend_selection(self):
        self.assertIsInstance(backend_from_env({"LEARNING_DIR": "/tmp/x"}), LocalBackend)
        sb = backend_from_env({"SUPABASE_URL": "https://p.supabase.co",
                               "SUPABASE_SERVICE_ROLE_KEY": "k"})
        self.assertIsInstance(sb, SupabaseBackend)
        self.assertIsInstance(backend_from_env({"SUPABASE_URL": "https://p.supabase.co",
                                                "SUPABASE_SERVICE_ROLE_KEY": "k",
                                                "LEARNING_BACKEND": "local"}), LocalBackend)

    def test_supabase_insert_read_patch(self):
        fake = _FakePostgrest()
        try:
            local = LocalBackend(os.environ["LEARNING_DIR"])
            sb = SupabaseBackend(fake.url, "service-key", local)
            sb.append("feedback", {"id": "1", "consent": True, "rating": "up",
                                   "question": "q", "answer": "a"}, background=False)
            self.assertEqual(fake.rows[0][0], "/rest/v1/documind_feedback")
            self.assertEqual(len(sb.feedback_rows()), 1)
            self.assertTrue(sb.set_status("1", "approved", "now"))
            self.assertIn("id=eq.1", fake.patches[0][0])
            self.assertEqual(local.read("feedback"), [])
        finally:
            fake.close()

    def test_supabase_failure_falls_back_to_local(self):
        fake = _FakePostgrest(fail=True)
        try:
            local = LocalBackend(os.environ["LEARNING_DIR"])
            sb = SupabaseBackend(fake.url, "service-key", local)
            sb.append("feedback", {"id": "2", "consent": True}, background=False)
            self.assertEqual(sb.last_error, "http_500")
            self.assertEqual([r["id"] for r in local.read("feedback")], ["2"])
            self.assertEqual([r["id"] for r in sb.feedback_rows()], ["2"])
        finally:
            fake.close()


class TestExport(_CleanEnv):
    def _rows(self):
        return [
            {"id": "1", "consent": True, "rating": "up", "voter": "a", "question": "What is UPI?",
             "answer": "UPI is India's instant payment system.", "language": "en", "status": "auto"},
            {"id": "2", "consent": True, "rating": "down", "voter": "b", "question": "what is upi",
             "answer": "UPI is a courier company.", "status": "auto"},
            {"id": "3", "consent": True, "rating": "down", "voter": "c",
             "question": "Capital of Telangana?", "answer": "Warangal",
             "correction": "Hyderabad is the capital. Call 9848012345.", "status": "approved"},
            {"id": "4", "consent": True, "rating": "down", "voter": "d", "question": "Best tea?",
             "answer": "Coffee", "correction": "Assam tea", "status": "pending"},
            {"id": "5", "consent": False, "rating": "up", "question": "secret", "answer": "x"},
            {"id": "6", "consent": True, "rating": "up", "question": "spam q", "answer": "spam",
             "status": "rejected"},
        ]

    def test_build_sft_and_dpo(self):
        import export_feedback_dataset as ex
        result = ex.build(self._rows())
        kinds = sorted(r["kind"] for r in result["sft"])
        self.assertEqual(kinds, ["correction", "upvoted"])
        for row in result["sft"]:
            self.assertEqual([m["role"] for m in row["messages"]], ["system", "user", "assistant"])
            self.assertEqual(row["source"], "user-feedback")
        self.assertNotIn("9848012345", json.dumps(result))
        self.assertEqual(len(result["dpo"]), 2)
        upi = [d for d in result["dpo"] if d["kind"] == "upvote_vs_downvote"][0]
        self.assertIn("instant payment", upi["chosen"][0]["content"])
        self.assertIn("courier", upi["rejected"][0]["content"])
        self.assertEqual([m["role"] for m in upi["prompt"]], ["system", "user"])
        self.assertNotIn("secret", json.dumps(result))
        self.assertNotIn("spam", json.dumps(result))
        with_pending = ex.build(self._rows(), include_pending=True)
        self.assertEqual(len(with_pending["sft"]), 3)
        self.assertEqual(len(ex.build(self._rows(), min_upvotes=2)["sft"]), 1)

    def test_cli_writes_files_in_training_format(self):
        import export_feedback_dataset as ex
        src = Path(self._tmp.name) / "rows.jsonl"
        src.write_text("\n".join(json.dumps(r) for r in self._rows()), encoding="utf-8")
        out = Path(self._tmp.name) / "export"
        self.assertEqual(ex.main(["--input", str(src), "--out", str(out)]), 0)
        sft = [json.loads(l) for l in (out / "feedback_sft.jsonl").read_text().splitlines()]
        self.assertEqual(set(sft[0]), {"messages", "lang", "source", "kind"})
        self.assertIn("Lokesh Chamakuri", sft[0]["messages"][0]["content"])
        manifest = json.loads((out / "manifest.json").read_text())
        self.assertEqual((manifest["sft_rows"], manifest["dpo_pairs"]), (2, 2))

    def test_review_cli(self):
        import review_feedback as rv
        svc = LearningService()
        _s, body = svc.record_feedback({"rating": "dislike", "question": "Capital of AP?",
                                        "answer": "Chennai", "correction": "Amaravati",
                                        "consent": True})
        self.assertEqual(rv.main(["list"]), 0)
        self.assertEqual(rv.main(["approve", body["id"]]), 0)
        self.assertEqual(LearningService().feedback_rows()[0]["status"], "approved")
        self.assertEqual(rv.main([]), 2)


class TestArtifacts(unittest.TestCase):
    def test_ui_has_consent_and_correction(self):
        from rag.ui_india import INDIA_JS, INDIA_CSS
        for marker in ("learn_consent", "learnBox", "Help improve Documind",
                       "Aadhaar/PAN", "What should the answer be?", "correction",
                       '"/api/feedback"', "consent:"):
            self.assertIn(marker, INDIA_JS, marker)
        self.assertIn(".learn-box", INDIA_CSS)

    def test_migration(self):
        sql = (ROOT / "supabase" / "migrations" / "20261216_learning_feedback.sql").read_text()
        for marker in ("create table if not exists public.documind_feedback",
                       "create table if not exists public.documind_conversations",
                       "enable row level security", "revoke all", "question_norm",
                       "check (status in ('auto', 'pending', 'approved', 'rejected'))"):
            self.assertIn(marker, sql)

    def test_llamacpp_space_files(self):
        d = ROOT / "deploy" / "llamacpp-space"
        docker = (d / "Dockerfile").read_text()
        self.assertIn("ghcr.io/ggml-org/llama.cpp:server", docker)
        self.assertIn("LokeshUE/documind-1b-GGUF", docker)
        self.assertIn("7860", docker)
        start = (d / "start.sh").read_text()
        self.assertIn("--hf-repo", start)
        self.assertIn("LLAMA_API_KEY", start)
        readme = (d / "README.md").read_text()
        self.assertIn("sdk: docker", readme)
        self.assertIn("LLAMACPP_BASE_URL", readme)
        for doc in ("SPEED.md", "LEARNING.md"):
            self.assertTrue((ROOT / "docs" / doc).exists())

    def test_bench_script_importable(self):
        import bench_latency
        self.assertTrue(callable(bench_latency.run))


if __name__ == "__main__":
    unittest.main()
