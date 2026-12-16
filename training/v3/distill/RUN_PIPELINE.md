# Documind-1B v3.2 pipeline (teacher distillation) - run order

All notebooks are private and saved as CPU drafts with the RUN flag **False** (they print instructions and stop).

| Step | What | Where |
|---|---|---|
| 1 | Teacher distillation (Sarvam-M + Qwen3-8B, Apache-2.0) | https://www.kaggle.com/code/chamakurilokesh/documind-teacher-distill |
| 2 | Merge teacher output into train_v3_2 / sft_teacher_v1 / dpo_pairs_v3_2, upload to HF dataset LokeshUE/documind-distill-v1 | box: `python3 distill/merge_teacher.py --download`, then the upload snippet below |
| 3 | QLoRA SFT -> LokeshUE/documind-1b-v3-2 | https://www.kaggle.com/code/chamakurilokesh/documind-1b-v3-2-sft |
| 4 | DPO on top of step 3 -> LokeshUE/documind-1b-v3-2-dpo | https://www.kaggle.com/code/chamakurilokesh/documind-1b-v3-2-dpo |
| 5 | GGUF (Q4_K_M, Q8_0) -> LokeshUE/documind-1b-v3-2-dpo-GGUF | box: `bash distill/make_gguf_v3_2.sh` |

## Manual run steps (each notebook)
1. Open the notebook URL.
2. Settings (right panel) > Accelerator: **GPU T4 x2**. Internet: **ON**.
3. In the RUN SWITCH cell set the flag to True (`RUN_DISTILL`, `RUN_SFT` or `RUN_DPO`).
4. Add-ons > Secrets: make sure **HF_TOKEN** is attached and switched on.
5. **Save Version > Save & Run All**.

Only run a step after the previous one has finished. Kaggle allows 2 GPU sessions at a time.

## Automatic teacher launch
`bash distill/launch_teacher.sh --once` pushes step 1 with RUN_DISTILL = True on GPU T4 x2 when a slot is free (exit 0 = pushed/running, 3 = no slot). The CPU draft is treated as not yet run.

## Upload merged data (step 2)
```
cd /workspace/documind-training-v3 && python3 distill/merge_teacher.py --download
python3 - <<'PY'
import os
from huggingface_hub import HfApi
api = HfApi(token=os.environ["HF_TOKEN"]); repo = "LokeshUE/documind-distill-v1"
api.create_repo(repo, repo_type="dataset", private=True, exist_ok=True)
for f in ["train_v3_2.jsonl", "sft_teacher_v1.jsonl", "dpo_pairs_v3_2.jsonl", "eval.jsonl"]:
    api.upload_file(path_or_fileobj="out_data/" + f, path_in_repo=f, repo_id=repo, repo_type="dataset")
PY
```
