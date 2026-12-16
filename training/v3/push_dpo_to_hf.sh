#!/usr/bin/env bash
# Download the finished DPO kernel output and push the merged model to a PRIVATE HF repo (default LokeshUE/documind-1b-v3-dpo).
set -euo pipefail
cd "$(dirname "$0")"
export KAGGLE_API_TOKEN="$KAGGLE_KEY"
KERNEL=chamakurilokesh/documind-1b-v3-dpo
REPO="${1:-LokeshUE/documind-1b-v3-dpo}"
.venv/bin/kaggle kernels status "$KERNEL"
mkdir -p kaggle_dpo_output && .venv/bin/kaggle kernels output "$KERNEL" -p kaggle_dpo_output
test -f kaggle_dpo_output/documind-1b-v3-dpo/config.json || { echo "merged DPO model not found in output"; exit 1; }
.venv/bin/python - "$REPO" <<'PY'
import os, sys
from huggingface_hub import HfApi
repo = sys.argv[1]; api = HfApi(token=os.environ["HF_TOKEN"])
api.create_repo(repo, private=True, exist_ok=True)
api.upload_folder(folder_path="kaggle_dpo_output/documind-1b-v3-dpo", repo_id=repo, commit_message="Documind-1B v3-DPO")
for f in ["dpo_metrics.json", "dpo_sample_generations.json"]:
    p = os.path.join("kaggle_dpo_output", f)
    if os.path.exists(p): api.upload_file(path_or_fileobj=p, path_in_repo=f, repo_id=repo)
print("pushed https://huggingface.co/" + repo)
PY
