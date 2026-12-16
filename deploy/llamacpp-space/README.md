---
title: Documind 1B CPU (llama.cpp)
emoji: 🦙
colorFrom: gray
colorTo: green
sdk: docker
app_port: 7860
pinned: false
license: apache-2.0
short_description: OpenAI-compatible CPU endpoint for Documind-1B (GGUF)
---

# Documind-1B on llama.cpp (free CPU hosting)

This folder is a ready-to-use **Hugging Face Docker Space** that serves the
GGUF build of `LokeshUE/documind-1b` (repo `LokeshUE/documind-1b-GGUF`,
produced by `make_gguf.sh`) through llama.cpp's OpenAI-compatible server
(`/v1/chat/completions`, streaming supported). It needs **no GPU and has no
ZeroGPU quota**, so Documind keeps answering with its own model when the
ZeroGPU Space is out of quota.

Nothing here is created automatically. To host it (about 5 minutes):

1. On huggingface.co: **New Space** → SDK **Docker** → hardware **CPU basic
   (free)**. Name it e.g. `documind-1b-cpu`. Choose *Private* (recommended)
   or *Public*.
2. Upload the three files of this folder (`Dockerfile`, `start.sh`,
   `README.md`) to the Space repo (web upload or `git push`).
3. Space **Settings → Variables and secrets**:
   * secret `HF_TOKEN` = a *read* token that can read the private
     `LokeshUE/documind-1b-GGUF` repo (required);
   * public Space only: secret `LLAMA_API_KEY` = a long random string;
   * optional variables: `GGUF_FILE` (e.g. `documind-1b-Q8_0.gguf` for
     quality, slower), `THREADS`, `CTX_SIZE`, `PARALLEL`.
4. Wait for the build (first start downloads ~1 GB), then check
   `https://<user>-documind-1b-cpu.hf.space/health` → `{"status":"ok"}`.
5. In the Documind web service (Render dashboard → Environment), add:

   | Variable | Value |
   |---|---|
   | `LLAMACPP_BASE_URL` | `https://<user>-documind-1b-cpu.hf.space/v1` |
   | `LLAMACPP_API_KEY` | private Space: leave unset (the server's `HF_TOKEN` is used) or set an HF read token; public Space: the `LLAMA_API_KEY` value |
   | `LLAMACPP_MODEL` | optional, default `documind-1b` |
   | `LLAMACPP_MAX_TOKENS` | optional, default `512` (CPU is ~8-15 tokens/s on 2 vCPU) |
   | `LLAMACPP_TIMEOUT_SECONDS` | optional, default `60` |

Provider order then becomes: own model on ZeroGPU (`DOCUMIND_*`) → own
model on CPU (`LLAMACPP_*`) → `LLM_*` → NVIDIA → OpenAI, with hedging: if
the ZeroGPU Space has not produced a token within `AI_HEDGE_AFTER_SECONDS`
(default 6 s), the CPU Space is raced in parallel and the first to answer wins.

Notes
* Free CPU Spaces sleep after 48 h without traffic; the first request after
  sleeping takes a minute or two (the hedging/fallback chain covers it).
* Q4_K_M (~1 GB) is the speed/quality sweet spot on 2 vCPUs. Q8_0 is closer
  to the full model but about half as fast.
* Local test: `docker build -t documind-cpu . && docker run -p 7860:7860 -e HF_TOKEN=... documind-cpu`
  then set `LLAMACPP_BASE_URL=http://localhost:7860/v1`.
