#!/usr/bin/env bash
# Step 5: GGUF for the v3.2 model (runs on the box, CPU). Reuses ../make_gguf.sh.
#   bash distill/make_gguf_v3_2.sh            # uses LokeshUE/documind-1b-v3-2-dpo, falls back to LokeshUE/documind-1b-v3-2
#   SRC=LokeshUE/documind-1b-v3-2 bash distill/make_gguf_v3_2.sh
#   NO_PUSH=1 bash distill/make_gguf_v3_2.sh  # build + sanity test only
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -z "${SRC:-}" ]; then
  if curl -sf -o /dev/null -H "Authorization: Bearer $HF_TOKEN" https://huggingface.co/api/models/LokeshUE/documind-1b-v3-2-dpo; then
    SRC=LokeshUE/documind-1b-v3-2-dpo
  else
    SRC=LokeshUE/documind-1b-v3-2
  fi
fi
NAME="$(basename "$SRC")"
echo "GGUF source: $SRC -> LokeshUE/$NAME-GGUF"
./make_gguf.sh "$SRC" "LokeshUE/$NAME-GGUF" "$NAME"
