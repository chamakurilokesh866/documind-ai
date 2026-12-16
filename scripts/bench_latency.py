#!/usr/bin/env python3
"""Latency benchmark with mocked OpenAI-compatible providers (no network).

Starts two local mock servers - "own model" (DOCUMIND_*, slow / cold like a
ZeroGPU Space) and "fallback" (NVIDIA_*, fast) - and measures time-to-first-
token (TTFT) and total time of RagWebApp.ask_stream for a few scenarios.

Run it against any checkout to compare before/after:

  python scripts/bench_latency.py                 # this checkout
  PYTHONPATH=/path/to/old/checkout python /path/to/scripts/bench_latency.py

Mock timings are configurable (--own-ttft etc.). The mock also charges
prefill time per prompt character (--prefill-ms-per-kchar), like a CPU
llama.cpp server, so prompt trimming shows up in the numbers.
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

if not os.environ.get("PYTHONPATH"):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


class MockProvider:
    def __init__(self, name: str, ttft: float, tok_interval: float,
                 tokens: int, prefill_ms_per_kchar: float = 0.0,
                 fail: str | None = None):
        self.name, self.ttft, self.tok_interval = name, ttft, tok_interval
        self.tokens, self.prefill = tokens, prefill_ms_per_kchar
        self.fail = fail
        self.calls = 0
        self.prompt_chars: list[int] = []
        provider = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):  # noqa: N802
                length = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(length) or b"{}")
                provider.calls += 1
                chars = sum(len(str(m.get("content") or ""))
                            for m in body.get("messages") or [])
                provider.prompt_chars.append(chars)
                if provider.fail == "quota":
                    time.sleep(0.15)
                    data = json.dumps({"error": "You have exceeded your GPU quota"}).encode()
                    self.send_response(429)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return
                delay = provider.ttft + provider.prefill * chars / 1000.0 / 1000.0
                words = [f"{provider.name}{i} " for i in range(provider.tokens)]
                try:
                    if body.get("stream"):
                        self.send_response(200)
                        self.send_header("Content-Type", "text/event-stream")
                        self.end_headers()
                        time.sleep(delay)
                        for w in words:
                            chunk = {"choices": [{"delta": {"content": w}, "index": 0}]}
                            self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode())
                            self.wfile.flush()
                            time.sleep(provider.tok_interval)
                        self.wfile.write(b"data: [DONE]\n\n")
                        self.wfile.flush()
                    else:
                        time.sleep(delay + provider.tok_interval * len(words))
                        data = json.dumps({"choices": [{"message": {
                            "role": "assistant", "content": "".join(words)},
                            "finish_reason": "stop"}]}).encode()
                        self.send_response(200)
                        self.send_header("Content-Type", "application/json")
                        self.send_header("Content-Length", str(len(data)))
                        self.end_headers()
                        self.wfile.write(data)
                except (BrokenPipeError, ConnectionResetError):
                    pass  # hedged loser was cancelled

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server.server_address[1]}/v1"


def _clean_env():
    for key in list(os.environ):
        if key.startswith(("DOCUMIND_", "LLM_", "NVIDIA_", "OPENAI_", "HF_",
                           "HUGGINGFACE", "PERPLEXITY", "DEEPSEEK", "SUPABASE",
                           "LLAMACPP", "DECIDER")):
            os.environ.pop(key, None)
    os.environ["DOCUMIND_DB_PATH"] = "none"
    os.environ["LEARNING_BACKEND"] = "local"
    os.environ.setdefault("LEARNING_DIR", "/tmp/documind-bench-learning")


def _new_app():
    import importlib
    import rag.answer as answer
    if hasattr(answer, "reset_ai_state"):
        answer.reset_ai_state()
    with answer._ai_state_lock:  # circuit breakers from earlier scenarios
        getattr(answer, "_provider_state", {}).clear()
    web = importlib.import_module("rag.web")
    root = Path(web.__file__).resolve().parents[1]
    return web.RagWebApp.from_directories(root / "data" / "corpus",
                                          root / "data" / "datasets")


def _ask(app, question: str, history=None) -> tuple[float, float, str]:
    payload = {"question": question, "history": history or []}
    started = time.perf_counter()
    first = None
    text = ""
    for event in app.ask_stream(payload, None):
        if event.get("event") == "delta" and (event["data"].get("text") or "").strip():
            if first is None:
                first = time.perf_counter() - started
            text += event["data"]["text"]
        if event.get("event") in ("done", "error"):
            break
    total = time.perf_counter() - started
    return (first if first is not None else total), total, text


def run(args) -> dict:
    _clean_env()
    own = MockProvider("own", args.own_ttft, args.tok_interval, args.tokens,
                       args.prefill_ms_per_kchar)
    fast = MockProvider("fb", args.fallback_ttft, args.tok_interval, args.tokens)
    quota = MockProvider("quota", 0, 0, 0, fail="quota")
    warm = MockProvider("ownwarm", args.warm_ttft, args.tok_interval, args.tokens,
                        args.prefill_ms_per_kchar)
    results = {}

    def configure(primary, fallback=fast):
        os.environ["DOCUMIND_BASE_URL"] = primary.url
        os.environ["DOCUMIND_API_KEY"] = "bench"
        os.environ["NVIDIA_BASE_URL"] = fallback.url
        os.environ["NVIDIA_API_KEY"] = "bench"

    def scenario(name, primary, questions, history=None, fallback=fast):
        configure(primary, fallback)
        app = _new_app()
        ttfts, totals, sample = [], [], ""
        for q in questions:
            ttft, total, text = _ask(app, q, history)
            ttfts.append(ttft)
            totals.append(total)
            sample = sample or text[:40]
        results[name] = {"ttft_s": round(statistics.mean(ttfts), 3),
                         "total_s": round(statistics.mean(totals), 3),
                         "n": len(questions), "sample": sample}
        print(f"{name:<34} TTFT {results[name]['ttft_s']:>7.3f}s   "
              f"total {results[name]['total_s']:>7.3f}s   ({len(questions)} asks)",
              flush=True)

    scenario("small_talk_math", warm,
             ["what is 12*7", "15% of 2400", "what time is it", "who are you?"])
    scenario("repeat_question_variants", warm,
             ["What is photosynthesis?", "what is photosynthesis",
              "Please tell me what is photosynthesis!", "WHAT IS PHOTOSYNTHESIS"])
    scenario("cold_own_model_general_q", own,
             ["Explain the water cycle for a class 6 student"])
    scenario("own_model_quota_error", quota,
             ["Explain how UPI payments work", "Explain how a credit score works"])
    long_history = []
    for i in range(6):
        long_history.append({"role": "user", "content": f"question {i} " + "context " * 240})
        long_history.append({"role": "assistant", "content": f"answer {i} " + "details " * 240})
    scenario("warm_own_model_long_history", warm,
             ["And how does that compare with monsoon rainfall in Kerala?"],
             history=long_history)
    results["_prompt_chars_last_long_history"] = warm.prompt_chars[-1] if warm.prompt_chars else None
    return results


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--own-ttft", type=float, default=15.0,
                    help="cold own-model (ZeroGPU) time to first token, s")
    ap.add_argument("--warm-ttft", type=float, default=1.2,
                    help="warm own-model time to first token, s")
    ap.add_argument("--fallback-ttft", type=float, default=0.8)
    ap.add_argument("--tok-interval", type=float, default=0.02)
    ap.add_argument("--tokens", type=int, default=40)
    ap.add_argument("--prefill-ms-per-kchar", type=float, default=250.0,
                    help="extra TTFT per 1000 prompt characters (CPU-like prefill)")
    ap.add_argument("--json", help="write results here")
    args = ap.parse_args(argv)
    import rag
    print(f"benchmarking {Path(rag.__file__).resolve().parent}", flush=True)
    results = run(args)
    if args.json:
        Path(args.json).write_text(json.dumps(results, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
