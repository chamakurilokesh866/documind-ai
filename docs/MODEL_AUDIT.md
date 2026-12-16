# Documind model audit (v12.1, 2026-12-15)

First deliverable of the model-infrastructure update: an honest audit of
the existing Documind model family before any further implementation.
Machine-readable registries: `training/model_registry.json`,
`training/dataset_registry.json`. Evaluation: `docs/EVALUATION_PLAN.md`.

## Correction up front: base model and parameter count

The product name is **Documind-1B**, but the actual base checkpoint is
**`Qwen/Qwen2.5-1.5B-Instruct` — 1.5B parameters**, Apache 2.0, ungated.
It is **not** a Qwen 3B checkpoint, and it is **not** trained from
scratch. Anyone describing it (README, LinkedIn, HR) should say:
"1.5B-parameter open base, QLoRA fine-tuned on 28,150 examples".
Training a 1B model from random weights needs ~a trillion tokens and
GPU clusters for weeks; fine-tuning an open base is the industry-standard
route at €0 (see `training/README.md`).

## Documind-1B (language)

| Item | Audited fact |
|---|---|
| Base checkpoint | `Qwen/Qwen2.5-1.5B-Instruct` (1.5B params, Apache 2.0) |
| Architecture | Qwen2.5 decoder-only transformer; exact config (layers/hidden/vocab) must be read from the checkpoint `config.json` at merge time and recorded here — not assumed |
| Tokenizer | Qwen2.5 tokenizer shipped with the base; handles Indic scripts reasonably (v3 plan relies on this) |
| Method | QLoRA: 4-bit frozen base + LoRA adapters, merged after training |
| Framework | Kaggle notebook (`training/kaggle_finetune_documind_1b.ipynb`), TRL/PEFT-style SFT; in-notebook fixes already baked in (max_length, warmup_steps, single-GPU device map) |
| Data v1 | **28,150 examples** = SQuAD v2 20,000 + Dolly 8,000 + CV templates 150; GermanQuAD skipped (dataset scripts unsupported) |
| Config v1 | 2 epochs, max_length 1024, effective batch 16 (8 x grad-accum 2), 3,520 steps |
| Hardware | Kaggle free GPU T4 x2; local constraint 8 GB RAM, €0 |
| Progress | Started 2026-12-15 17:31 CET; still running at 20:53 CET check, output 0 B, step/loss not flushed to Kaggle log view; ETA ~22:15 CET, auto-check 22:30 CET |
| Checkpoints | None downloaded yet; expected merged `documind-1b/` + tokenizer + epoch checkpoints in Kaggle output |
| Evaluation | Not yet run for v1; v2 notebook has a 12-prompt scored benchmark. No frontier claims without independent benchmarks |
| In app today | Hosted: [`LokeshUE/documind-1b`](https://huggingface.co/LokeshUE/documind-1b) served by the Space [`LokeshUE/documind-1b-api`](https://huggingface.co/spaces/LokeshUE/documind-1b-api) (ZeroGPU) at `https://lokeshue-documind-1b-api.hf.space/v1`, wired via `DOCUMIND_*`; plus retrieval + calibration artefact `data/model/documind-1b.json` |

Prepared next versions (do not overwrite v1 artefacts):

- **v2** (`kaggle_finetune_documind_1b_v2.ipynb`): adds
  `training/data/documind_instruction.jsonl` (**1,361 examples**:
  EN 1,093 / DE 268; dataset_qa 456, german_vocab 232,
  summarise/grounded_qa/abstention/explain 139 each, job_skills 56,
  coding 23, conversation 20, cv_guidance 12, cv_keywords 6),
  upweighted x3, optional coding set capped 4k (licence-check),
  LoRA r32/alpha64, 3 epochs.
- **v3 Indian languages** (`training/INDIAN_LANGUAGES.md`): ~60k
  balanced Indic mix from AI4Bharat sources, per-language minimums
  (2k instruction + 200 held-out eval prompts, native review) before
  claiming support; low-resource languages stay beta.

## VisionMind-1B (image) — trained

| Item | Audited fact |
|---|---|
| Base | `stable-diffusion-v1-5/stable-diffusion-v1-5`, ~1.07B total (UNet ~860M + CLIP ~123M + VAE ~83M), CreativeML OpenRAIL-M |
| Method | LoRA rank 16 on UNet attention, fp16, gradient checkpointing — an adapter we own, not an independent foundation model |
| Data | COCO 2017 val captions, 5,000 pairs (4,750 train / 250 val, 512px) |
| Run | Kaggle T4 x2, 1,500/1,500 steps, final loss **0.2168**, 1h 23m |
| Evaluation | CLIPScore base **0.3216 -> LoRA 0.3354**; 5.02 s/image |
| Outputs | Adapter `pytorch_lora_weights.safetensors`, checkpoints step-250..1500, samples, export zip 11.84 MB (Kaggle output) |
| In app today | NVIDIA FLUX chain (disclosed in `/api/health`); own LoRA swaps in via `IMAGE_BASE_URL` once hosted |

## CodeMind-1B / ResearchMind-1B

Agent personas + routing over the shared engine today, **not** separate
checkpoints. Specialised fine-tunes (Chat/Code/Vision/Research/
Multilingual/Embeddings) are only justified if held-out evaluation
shows a shared base + adapters/tools is insufficient — adapters are
cheaper to train, host and keep consistent at €0.

## Platform integration (provider priority)

Own models first, external as disclosed fallback — implemented in
`rag/answer.py` env precedence and mirrored in the registry:

1. `DOCUMIND_BASE_URL` / `DOCUMIND_MODEL` / `DOCUMIND_API_KEY` — own
   Documind endpoint (hosted or local Ollama/vLLM; key optional for
   localhost).
2. `LLM_*` — generic own-hosted OpenAI-compatible endpoint (legacy).
3. `NVIDIA_API_KEY` — external fallback (NIM prototyping terms).
4. `OPENAI_API_KEY` — external fallback.

The answering engine/model is disclosed in health/UI; third-party
models are never presented as proprietary Documind models. Image and
research engines follow the same rule (`IMAGE_*`, `PERPLEXITY_*`).

## Model infrastructure (registry-first, €0)

- **Registry/versioning**: `training/model_registry.json` (models,
  versions, status, training snapshots, serving path).
- **Dataset registry**: `training/dataset_registry.json` (licence,
  format, quality, used-in). Validation rules live there too.
- **Training/fine-tuning pipeline**: versioned Kaggle notebooks in
  `training/`; reproducible configs recorded in the registry.
- **Evaluation pipeline**: `docs/EVALUATION_PLAN.md` (held-out only).
- **Checkpoint management**: Kaggle output -> download -> archive
  unchanged; never overwrite/delete checkpoints, datasets, tokenizer
  or training scripts. Back up before modifying any artefact.
- **Quantization/conversion**: GGUF Q4/Q8 for Ollama, AWQ for vLLM.
- **Inference/deployment**: OpenAI-compatible endpoint + env swap,
  no UI change. **Monitoring**: training dashboard view in the app
  (static registry snapshot, honestly labelled until a live training
  API exists) + `/api/health` `model_registry` summary.
- **Resource limits**: Kaggle free GPU quotas/session length, Render
  free sleep/ephemeral disk, NIM prototyping rate limits, 8 GB local
  RAM. No frontier-scale training on insufficient hardware.

## Gaps / next actions

1. Finish v1 run; record final loss, eval, checkpoint hashes/sizes here.
2. Host v1 (Ollama/vLLM/HF endpoint) and set `DOCUMIND_*` in Render;
   verify health shows own model answering.
3. Run v2, compare on the held-out benchmark before promoting.
4. Host VisionMind LoRA; swap `IMAGE_BASE_URL`.
5. Rotate/set `IMAGE_API_KEY`, `DECIDER_API_KEY`; activate Supabase.

## Update 2026-12-16 (v14.3): hosted model and reliability

- **Status:** Documind-1B v1 finished training on Kaggle (T4 x2, ~4h, 28,150
  examples, final loss 0.9998) and is public on Hugging Face as
  `LokeshUE/documind-1b` (Qwen2.5-1.5B-Instruct QLoRA, merged, stored as 4-bit
  bitsandbytes safetensors). It is served by the Gradio/FastAPI Space
  `LokeshUE/documind-1b-api` on ZeroGPU with an OpenAI-compatible
  `POST /v1/chat/completions`.
- **Root cause of production AI failures:** ZeroGPU gives anonymous callers a
  tiny GPU quota; the Space then answers HTTP 500 `ZeroGPUQuotaExceeded`. The
  app only used the first configured provider, so every answer fell back to
  extractive text.
- **Fixes in the app:** fallback chain across all configured providers,
  quota detection + circuit breaker, longer own-model timeout, HF token auth
  (`DOCUMIND_API_KEY` / `HF_TOKEN`), honest health states.
- **Still recommended:** authenticate with a Hugging Face token (PRO accounts
  get far more ZeroGPU quota), or move the Space to dedicated GPU hardware /
  GGUF + Ollama for a production API. In the Space, mount Gradio under
  `/ui` so its `/health` and `/v1/models` routes return JSON instead of the
  Gradio page.
- **Quality notes from live tests:** short grounded English answers are good;
  free-form German is fluent but often wrong; Hindi/Telugu output was garbled
  (v1 had no Indic training data; see the v3 Indian-languages plan).

