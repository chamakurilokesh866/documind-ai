#!/usr/bin/env bash
# make_gguf.sh - turn a Documind HF checkpoint into CPU-friendly GGUF files (Q4_K_M + Q8_0),
# sanity-test them with llama.cpp and (optionally) push them to a PRIVATE Hugging Face repo.
#
#   ./make_gguf.sh LokeshUE/documind-1b     LokeshUE/documind-1b-GGUF     documind-1b
#   ./make_gguf.sh LokeshUE/documind-1b-v3  LokeshUE/documind-1b-v3-GGUF  documind-1b-v3
#   NO_PUSH=1 ./make_gguf.sh <src> <dst> <name>      # build + test only
#   SRC_DIR=kaggle_output/documind-1b-v3 ./make_gguf.sh - <dst> <name>   # use a local folder
#
# Handles plain fp16/bf16 checkpoints, bitsandbytes 4-bit (nf4) saves (dequantized to fp16) and
# PEFT LoRA adapters (merged into their base). Needs HF_TOKEN in the environment (never printed).
set -euo pipefail
SRC="${1:?source HF repo (or - with SRC_DIR)}"; DST="${2:?target HF repo}"; NAME="${3:-documind}"
HERE="$(cd "$(dirname "$0")" && pwd)"
# all tools/outputs live in GGUF_DIR (default /workspace/documind-gguf) so the training venv is never touched
GGUF_DIR="${GGUF_DIR:-/workspace/documind-gguf}"; mkdir -p "$GGUF_DIR"
[ -f "$GGUF_DIR/prepare_fp16.py" ] || cp "$HERE/prepare_fp16.py" "$GGUF_DIR/"
cd "$GGUF_DIR"
LLAMA_TAG="${LLAMA_TAG:-b13358}"; THREADS="${THREADS:-6}"
WORK="work/$NAME"; mkdir -p "$WORK" gguf

# 1) tools: python venv with the llama.cpp converter deps + prebuilt llama.cpp CPU binaries
if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv
  .venv/bin/pip install -q huggingface_hub bitsandbytes peft
fi
if [ ! -d llama.cpp ]; then git clone --depth 1 https://github.com/ggml-org/llama.cpp.git; fi
.venv/bin/pip install -q -r llama.cpp/requirements/requirements-convert_hf_to_gguf.txt \
  --extra-index-url https://download.pytorch.org/whl/cpu >/dev/null
BIN="bin/llama-$LLAMA_TAG"
if [ ! -x "$BIN/llama-quantize" ]; then
  mkdir -p bin
  curl -sL -o llama-bin.tar.gz "https://github.com/ggml-org/llama.cpp/releases/download/$LLAMA_TAG/llama-$LLAMA_TAG-bin-ubuntu-x64.tar.gz"
  tar xzf llama-bin.tar.gz -C bin
fi

# 2) download + normalise to a plain fp16 HF folder
if [ "$SRC" = "-" ]; then SRC_PATH="${SRC_DIR:?set SRC_DIR}"; else
  SRC_PATH="$WORK/hf"
  .venv/bin/python -c "import os,sys;from huggingface_hub import snapshot_download as s;s(sys.argv[1],local_dir=sys.argv[2],token=os.environ.get('HF_TOKEN'))" "$SRC" "$SRC_PATH"
fi
.venv/bin/python prepare_fp16.py "$SRC_PATH" "$WORK/fp16"

# 3) convert + quantize
.venv/bin/python llama.cpp/convert_hf_to_gguf.py "$WORK/fp16" --outtype f16 --outfile "gguf/$NAME-f16.gguf"
for Q in Q4_K_M Q8_0; do "$BIN/llama-quantize" "gguf/$NAME-f16.gguf" "gguf/$NAME-$Q.gguf" "$Q" | tail -1; done

# 4) sanity test (English / Telugu / Hindi) through llama-server's OpenAI API + CPU speed
PORT="${PORT:-8099}"
"$BIN/llama-server" -m "gguf/$NAME-Q4_K_M.gguf" --port "$PORT" -c 2048 -t "$THREADS" --jinja > "$WORK/server.log" 2>&1 &
SP=$!; trap 'kill $SP 2>/dev/null || true' EXIT
for i in $(seq 60); do curl -sf "localhost:$PORT/health" >/dev/null && break; sleep 1; done
.venv/bin/python - "$PORT" > "$WORK/sanity.json" <<'PY'
import json, sys, urllib.request
port = sys.argv[1]
SYS = "You are Documind, a friendly AI assistant built by Lokesh Chamakuri, made mainly for Indian users. Reply in the same language and script the user writes in."
out = []
for p in ["What is the capital of India? Answer in one sentence.", "భారతదేశ రాజధాని ఏది?", "भारत की राजधानी क्या है?"]:
    body = json.dumps({"messages": [{"role": "system", "content": SYS}, {"role": "user", "content": p}],
                       "max_tokens": 80, "temperature": 0}).encode()
    r = json.load(urllib.request.urlopen(urllib.request.Request(f"http://localhost:{port}/v1/chat/completions", body, {"Content-Type": "application/json"}), timeout=300))
    out.append({"prompt": p, "answer": r["choices"][0]["message"]["content"], "tok_per_s": round(r.get("timings", {}).get("predicted_per_second", 0), 1)})
print(json.dumps(out, ensure_ascii=False, indent=1))
PY
cat "$WORK/sanity.json"
kill $SP 2>/dev/null || true
"$BIN/llama-bench" -m "gguf/$NAME-Q4_K_M.gguf" -m "gguf/$NAME-Q8_0.gguf" -t "$THREADS" -p 128 -n 64 -r 2 2>/dev/null | grep -E "^\|" | tee "$WORK/bench.md"

# 5) push (private) - model card is gguf/README-$NAME.md if present, else a minimal one
[ "${NO_PUSH:-0}" = "1" ] && { echo "NO_PUSH=1: skipping upload"; exit 0; }
.venv/bin/python - "$DST" "$NAME" "$SRC" <<'PY'
import os, sys
from huggingface_hub import HfApi
dst, name, src = sys.argv[1:4]
api = HfApi(token=os.environ["HF_TOKEN"])
api.create_repo(dst, private=True, exist_ok=True, repo_type="model")
card = f"gguf/README-{name}.md"
if not os.path.exists(card):
    open(card, "w").write(f"---\nlicense: apache-2.0\nbase_model: {src}\ntags: [gguf, llama.cpp]\n---\n# {name} GGUF\n\nQ4_K_M and Q8_0 GGUF builds of {src} for CPU inference with llama.cpp.\n")
api.upload_file(path_or_fileobj=card, path_in_repo="README.md", repo_id=dst)
for q in ["Q4_K_M", "Q8_0"]:
    api.upload_file(path_or_fileobj=f"gguf/{name}-{q}.gguf", path_in_repo=f"{name}-{q}.gguf", repo_id=dst)
print("pushed https://huggingface.co/" + dst)
PY
