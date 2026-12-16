#!/usr/bin/env bash
# Download the finished Kaggle run output and push the merged model to Hugging Face.
# Run on the box AFTER the kernel status is COMPLETE. Uses KAGGLE_KEY and HF_TOKEN from the
# environment (never written to disk). Default target: LokeshUE/documind-1b-v3 (private).
set -euo pipefail
cd "$(dirname "$0")"
export KAGGLE_API_TOKEN="$KAGGLE_KEY"
KERNEL=chamakurilokesh/documind-1b-v3-indic-qlora
REPO="LokeshUE/documind-1b-v3"
if [ $# -ge 1 ]; then REPO="$1"; fi
.venv/bin/kaggle kernels status "$KERNEL"
mkdir -p kaggle_output && .venv/bin/kaggle kernels output "$KERNEL" -p kaggle_output
test -f kaggle_output/documind-1b-v3/config.json || { echo "merged model not found in output"; exit 1; }
.venv/bin/python - "$REPO" <<'PY'
import os, sys
from huggingface_hub import HfApi
repo = sys.argv[1]; api = HfApi(token=os.environ["HF_TOKEN"])
api.create_repo(repo, private=True, exist_ok=True)
api.upload_folder(folder_path="kaggle_output/documind-1b-v3", repo_id=repo, commit_message="Documind-1B v3 (Indic-first QLoRA)")
if os.path.isdir("kaggle_output/documind-1b-v3-adapter"):
    api.upload_folder(folder_path="kaggle_output/documind-1b-v3-adapter", repo_id=repo, path_in_repo="adapter")
for f in ["eval_metrics.json", "sample_generations.json", "train_log.json", "documind-1b-v3-q8_0.gguf"]:
    p = os.path.join("kaggle_output", f)
    if os.path.exists(p):
        api.upload_file(path_or_fileobj=p, path_in_repo=f, repo_id=repo)
print("pushed https://huggingface.co/" + repo)
PY
