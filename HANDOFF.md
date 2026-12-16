# Documind AI — Handoff (16 Dec 2026, ~03:10 Berlin time)

Repo: https://github.com/chamakurilokesh866/documind-ai

## Ready-to-paste prompt for the next AI

```
You are continuing work on Documind AI for Lokesh Chamakuri.
Repo: https://github.com/chamakurilokesh866/documind-ai (pure-Python stdlib RAG assistant).
Live: https://documind-ai-h4cm.onrender.com
Product goal: works like ChatGPT, India-first: English and all Indian languages first, German last.
Answers must be accurate, well styled, ChatGPT-like, with no scores shown. UI uses SVG icon buttons, not text buttons.

HARD RULES
- Never push to main. Never merge PRs. Lokesh merges himself.
- Do not change Render or Hugging Face Space settings. Do not switch Render to NVIDIA.
- Never print secrets/tokens. No auth workarounds, no scraping tokens.
- Only commercially clean data and model licences.
  Rejected: Dolly, ai4bharat indic-instruct, Telugu Alpaca, Hinglish-instruct, GPT-generated sets,
  Sarvam-1 (non-commercial), Qwen2.5-3B (research licence), aya-expanse (NC), Gemma, Llama, sarvam-translate (GPL).
  Allowed teachers: sarvamai/sarvam-m (Apache-2.0), Qwen3-8B / Qwen3-14B-AWQ,
  Qwen3-4B-Instruct-2507, Qwen2.5-7B (all Apache-2.0).
- Push incrementally and be usage-efficient.

BRANCHES
- Open PRs #1-#7. #7 = branch release/v16, which integrates #1-#6 plus the image realism work.
  Lokesh should merge ONLY #7.
- Read HANDOFF.md on release/v16 (this file) and training/v3/ inside the repo for the Kaggle notebooks and scripts.

PENDING WORK (in priority order)
1. Teacher distillation (Kaggle): follow training/v3/distill/RUN_PIPELINE.md.
   Step 1 teacher notebook https://www.kaggle.com/code/chamakurilokesh/documind-teacher-distill
   (kernel chamakurilokesh/documind-teacher-distill, dataset chamakurilokesh/documind-distill-prompts).
   As of 16 Dec 03:06 its latest version is only the saved CPU draft (RUN_DISTILL = False): distillation has NOT run.
   Run it on GPU T4 x2 with RUN_DISTILL = True once a GPU slot is free (Kaggle allows 2 GPU sessions).
   Step 2: python3 distill/merge_teacher.py --download, then upload to HF dataset LokeshUE/documind-distill-v1.
   Step 3: SFT notebook https://www.kaggle.com/code/chamakurilokesh/documind-1b-v3-2-sft -> HF LokeshUE/documind-1b-v3-2.
   Step 4: DPO notebook https://www.kaggle.com/code/chamakurilokesh/documind-1b-v3-2-dpo -> HF LokeshUE/documind-1b-v3-2-dpo.
   Step 5: GGUF with bash distill/make_gguf_v3_2.sh -> LokeshUE/documind-1b-v3-2-dpo-GGUF.
2. Kaggle runs in progress: CodeMind-1B (chamakurilokesh/codemind-1b-qlora) and the v5/v3 Indic QLoRA
   (chamakurilokesh/documind-1b-v3-indic-qlora) were both RUNNING at 03:06.
   Check with: kaggle kernels status chamakurilokesh/<kernel>. When finished, check the output, then evaluate.
3. Sarvam-1 vs Documind-1B benchmark, 400 items: training/v3/bench/ (scripts). It was running on the
   assistant's box in /workspace/documind-training-v3/bench/sarvam_compare/ (results are not in the repo).
   If results are missing, rerun run_bench.py for both models and report accuracy per language.
4. Student hub: branch feat/student-hub was NOT pushed. The unfinished code is only on the assistant's box
   (/workspace/da15-student/repo/rag/student/, uncommitted). If you cannot get those files, rebuild it on top of
   release/v16: student profile, scholarship/scheme matcher, college predictor, chat intents.
   Plan: https://cursor.com/canvas/store-0f04f99e-f5c9-4d4f-8200-891f919f4692/18af0316-9ebb-465d-b90b-14889381d60d
   Open it as a PR; do not merge.
5. Known issues:
   - Current model gives weak Telugu/Hindi output (distillation should fix this).
   - Indic PDF shaping needs the optional 'uharfbuzz' package in the Render build (Lokesh decides).
   - The Nebula image provider is slow (~45 s) and external.

Run tests with: python3 -m unittest discover -s tests
```

## Actual state checked on 16 Dec 2026, ~03:06-03:10 Berlin time

### Git branches on GitHub
- main e4097c3
- fix/reliability-sources (PR #1), feat/india-first-ui (PR #2), feat/core-features (PR #3), feat/speed-learning (PR #4), fix/image-generation (PR #5, f3c1ec1), feat/doc-studio (PR #6)
- release/v16 (PR #7): includes the image realism / Nebula provider / watermark fix merge from fix/image-generation
- **feat/student-hub does not exist on GitHub.** It exists only locally in /workspace/da15-student/repo, with no commits of its own (still at 418c613) and uncommitted rag/student/ (profile.py, schemes.py, predictor.py, intent.py, catalog.py, service.py, webhooks.py, data/schemes.json, data/cutoffs.json). The files are copied into this repo at handoff/student-hub/student/ (unfinished, no tests run).

### Kaggle
| Kernel | Status at ~03:07 |
|---|---|
| chamakurilokesh/documind-teacher-distill | COMPLETE, but only the CPU draft (RUN_DISTILL = False), so no distillation output |
| chamakurilokesh/documind-1b-v3-2-sft | COMPLETE (latest run 02:05; probably the saved draft, not verified) |
| chamakurilokesh/documind-1b-v3-2-dpo | COMPLETE (latest run 02:05; probably the saved draft, not verified) |
| chamakurilokesh/codemind-1b-qlora | RUNNING |
| chamakurilokesh/documind-1b-v3-indic-qlora (v5 SFT) | RUNNING |

Kaggle CLI on the box: `export KAGGLE_API_TOKEN="$KAGGLE_KEY" KAGGLE_USERNAME=ChamakuriLokesh`, binary /workspace/documind-training-v3/.venv/bin/kaggle.

### Distillation files (on the box in /workspace/documind-training-v3/distill/, copied into the repo at training/v3/distill/)
Present: TEACHERS.md, RUN_PIPELINE.md, build_teacher_prompts.py, launch_teacher.sh, merge_teacher.py, quality.py, make_teacher_notebook.py, make_v32_notebooks.py, make_gguf_v3_2.sh, kaggle_teacher/ (notebook + gen.py + main_cell.py + kernel-metadata.json), kaggle_teacher_run/, kaggle_sft_v32/ (documind_1b_v3_2_sft.ipynb), kaggle_dpo_v32/ (documind_1b_v3_2_dpo.ipynb), kaggle_teacher_dataset/ (prompts.jsonl is 6.8 MB and was NOT copied; it can be rebuilt with build_teacher_prompts.py).

### Benchmark
Scripts: /workspace/documind-training-v3/bench/ (README.md, build_bench.py, run_bench.py, system_prompt.txt) and bench/sarvam_compare/ (run_resume.py, fewshot_proxy.py, strip_proxy.py, tokenizer_compare.*, speed_bench.md, sarvam1_LICENSE.md). Copied to training/v3/bench/.
Progress at 03:06: Documind side had 123 of 400 done plus a resumed run in progress; Sarvam-1 side had about 17 of 400. Result files stay on the box only.

### Other training files copied to training/v3/
README.md, build_dataset.py, build_dpo_pairs.py, build_romanized.py, romanize.py, romanized_templates.py, synthetic_examples.py, prepare_fp16.py, make_notebook.py, make_dpo_notebook.py, make_gguf.sh, push_to_hf.sh, push_dpo_to_hf.sh, kaggle_finetune_documind_1b_v3.ipynb, kaggle_dpo/, kaggle_kernel/kernel-metadata.json, stats.md. Large datasets, raw data, models and .venv were not copied.
