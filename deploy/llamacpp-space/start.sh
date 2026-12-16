#!/bin/sh
# Start llama-server with the Documind GGUF downloaded from the Hugging Face Hub.
#   GGUF_REPO / GGUF_FILE  which model file (defaults: LokeshUE/documind-1b-GGUF, Q4_K_M)
#   HF_TOKEN               Space secret; needed because the GGUF repo is private
#   LLAMA_API_KEY          optional Space secret; when set, clients must send
#                          "Authorization: Bearer <LLAMA_API_KEY>" (use it on a PUBLIC Space)
set -eu
mkdir -p "$LLAMA_CACHE"
set -- \
  --hf-repo "$GGUF_REPO" --hf-file "$GGUF_FILE" \
  --host 0.0.0.0 --port "${PORT:-7860}" \
  --alias "$MODEL_ALIAS" \
  --ctx-size "$CTX_SIZE" --threads "$THREADS" --parallel "$PARALLEL" \
  --jinja --no-webui
if [ -n "${LLAMA_API_KEY:-}" ]; then
  set -- "$@" --api-key "$LLAMA_API_KEY"
fi
if [ -x /app/llama-server ]; then exec /app/llama-server "$@"; fi
exec llama-server "$@"
