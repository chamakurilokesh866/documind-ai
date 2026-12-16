# gpt-oss-20b teacher/provider

- OpenAI open-weight model, Apache-2.0. **Not ChatGPT** (closed).
- ~21B params (3.6B active): too large to fine-tune or serve on
  free Kaggle T4 / free hosting (QLoRA needs ~24GB VRAM).
- Use: labelled third-party selector in app + teacher distillation.
- Env (Render/server only): `HF_TOKEN`, optional `GPT_OSS_MODEL`
  (default `openai/gpt-oss-20b`), optional `GPT_OSS_BASE_URL`.
  Without HF token, NVIDIA `openai/gpt-oss-20b` is tried if served.
- Distill: `python3 training/distill_gpt_oss.py --dry-run`, then
  without flag. Rows must pass script/relevance/depth gates.
