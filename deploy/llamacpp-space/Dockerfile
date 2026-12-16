# Documind-1B (GGUF) on llama.cpp's OpenAI-compatible server.
# Runs on a free Hugging Face CPU Space (2 vCPU / 16 GB) or any Docker host.
# See README.md in this folder (and docs/SPEED.md) for setup.
FROM ghcr.io/ggml-org/llama.cpp:server

# HF Spaces run the container as uid 1000 with a read-only image: keep the
# model cache in a writable place.
ENV LLAMA_CACHE=/tmp/llama-cache \
    HOME=/tmp \
    PORT=7860 \
    GGUF_REPO=LokeshUE/documind-1b-GGUF \
    GGUF_FILE=documind-1b-Q4_K_M.gguf \
    MODEL_ALIAS=documind-1b \
    CTX_SIZE=4096 \
    THREADS=2 \
    PARALLEL=2

COPY start.sh /start.sh
EXPOSE 7860
HEALTHCHECK --interval=30s --timeout=5s --start-period=180s \
  CMD curl -fsS "http://127.0.0.1:${PORT}/health" || exit 1
ENTRYPOINT ["/bin/sh", "/start.sh"]
