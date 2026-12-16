# Speed (v15.1)

Code: `rag/perf/` (cache, hedge, fastpath, prompt) plus small hooks in
`rag/answer.py` and `rag/web.py`. Every feature can be switched off with an
environment variable, so before/after can always be compared.

## What makes answers faster

| Feature | What it does | Env (default) |
|---|---|---|
| Token streaming (SSE) | `/api/ask/stream` streams provider tokens to the UI as they arrive (already in v11; now also through the hedged path). | – |
| Hedged provider calls | If the own model (ZeroGPU Space) has not produced its first token after N seconds, the next provider (llama.cpp CPU copy, then NVIDIA/OpenAI) is started **in parallel**; the first token wins and the slower request is cancelled. A provider that fails fast hands over immediately (the v14.3 fallback chain and circuit breaker still apply). Streaming and non-streaming calls. | `AI_HEDGE_AFTER_SECONDS` (6, `0` = off) |
| Response cache | LRU + TTL. Key = **normalized** question (case, punctuation, "please/can you tell me" removed, Unicode-aware for Indic scripts) + retrieval query + document set (uploads, session, source filter) + agent/language. Guest, history-free answers only; grounded AI answers now cache too. A thumbs-down evicts that question; consented feedback clears the cache. | `RESPONSE_CACHE_SIZE` (512), `RESPONSE_CACHE_TTL_SECONDS` (600) |
| Retrieval cache | Memoizes `search()` per retriever object (token + chunk count, so session retrievers rebuilt after an upload never see stale results). | `RETRIEVAL_CACHE_SIZE` (1024) |
| Warm-up | At startup (background thread, never delays the port): warm retrieval queries in English/Hindi/Telugu/German, build the learned-answer index, pre-gzip the UI. Static UI is gzipped once per process instead of per request. | – |
| Fast path | Instant answers with no retrieval and no model call: arithmetic (`12*7`, `15% of 2400`), today's date / time (IST), "who are you / tum kaun ho / నువ్వు ఎవరు", ok/bye. Greetings/thanks/help were already instant. | `PERF_FAST_PATH` (1) |
| Prompt trimming | Keeps system + latest user turn, the last 6 history messages capped at 1500 chars each, total ≤ 12 000 chars (oldest history dropped first, then the context is cut in the middle). | `AI_MAX_PROMPT_CHARS` (12000), `AI_MAX_HISTORY_TURNS` (6), `AI_MAX_TURN_CHARS` (1500) |
| Configurable max_tokens | Global and per provider. | `AI_MAX_TOKENS` (1024), `<PROVIDER>_MAX_TOKENS` e.g. `DOCUMIND_MAX_TOKENS`, `LLAMACPP_MAX_TOKENS` (512), `NVIDIA_MAX_TOKENS` |
| llama.cpp provider | Own model as GGUF on any OpenAI-compatible llama.cpp server, e.g. a free HF CPU Space – no GPU quota. Order: DOCUMIND → **LLAMACPP** → LLM → NVIDIA → OPENAI. Key optional; on `*.hf.space` the server's `HF_TOKEN` is used when no key is set. | `LLAMACPP_BASE_URL`, `LLAMACPP_API_KEY`, `LLAMACPP_MODEL` (documind-1b), `LLAMACPP_TIMEOUT_SECONDS` (60) |

Hosting the llama.cpp server for free: `deploy/llamacpp-space/` (Dockerfile,
start.sh and a step-by-step README for a Hugging Face Docker Space on free
CPU hardware). The GGUF files come from `LokeshUE/documind-1b-GGUF`
(built by `make_gguf.sh`).

## Benchmark

`scripts/bench_latency.py` starts local mock OpenAI-compatible servers (no
network, no quota) and measures time-to-first-token (TTFT) and total time of
`RagWebApp.ask_stream`. Mock settings (defaults): own model cold TTFT 15 s,
warm TTFT 1.2 s, fallback TTFT 0.8 s, 40 tokens at 20 ms, plus 250 ms of
prefill per 1000 prompt characters (CPU-like). "Before" is the same script
run against the previous commit (`feat/india-first-ui` + `fix/reliability-sources`):

```
python scripts/bench_latency.py                                  # after
PYTHONPATH=/path/to/old/checkout python scripts/bench_latency.py # before
```

| Scenario (mean per ask) | Before TTFT | After TTFT | Before total | After total |
|---|---|---|---|---|
| Small talk / maths / time / identity (4 asks) | 1.554 s | **0.001 s** | 2.170 s | **0.002 s** |
| Same question, 4 wordings ("What is photosynthesis?", "Please tell me what is photosynthesis!", …) | 2.364 s | **0.595 s** | 3.199 s | **0.797 s** |
| Cold own model (15 s), general question | 15.763 s | **6.853 s** | 16.584 s | **7.673 s** |
| Own model out of ZeroGPU quota (429) | 0.896 s | 0.897 s | 1.739 s | 1.725 s |
| Warm own model, 12-turn long chat history | 7.345 s | **4.782 s** | 7.345 s | **4.783 s** |

(The quota case was already fast thanks to the v14.3 circuit breaker.)
With `AI_HEDGE_AFTER_SECONDS=3` the cold-model case drops to about 3.9 s; the
trade-off is more fallback-provider calls when the own model is merely slow.
