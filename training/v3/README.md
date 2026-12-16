# Documind-1B v3 — Indian languages first (clean-licence data)

Everything to (re)build the v3 training data and fine-tune **Documind-1B** on a free Kaggle GPU.
Priority (per Lokesh): **English + all major Indian languages first, German last (≤5%)**.

## What's here

| File | What |
|---|---|
| `build_dataset.py` | Downloads, verifies (licence check via the HF Hub API), cleans, dedupes, caps and balances → `out_data/train.jsonl`, `out_data/eval.jsonl`, `out_data/manifest.json`, `stats.md` |
| `synthetic_examples.py` | 272 hand-written Documind examples (identity, "built by Lokesh Chamakuri", not-ChatGPT, greetings in 16 languages/scripts, UPI in 15, India-first knowledge in the Documind answer style, Hinglish/Tenglish/Tanglish, language-switch requests, refusals, honesty). Tagged `documind-synthetic-v3`, repeated x2 in train. |
| `out_data/train.jsonl` / `eval.jsonl` | **93,903 train / 1,905 eval** rows, chat `messages` format, one shared Documind system prompt |
| `stats.md` | Counts per language/source/kind, licence table, dropped datasets, filter rejects, example rows |
| `kaggle_finetune_documind_1b_v3.ipynb` | Kaggle notebook: QLoRA on Qwen2.5-1.5B-Instruct, assistant-only loss, time budget + checkpoints, eval + per-language samples, merge, HF push, GGUF |
| `make_notebook.py` | Regenerates the notebook |
| `push_to_hf.sh` | Downloads the finished Kaggle output and pushes it to `LokeshUE/documind-1b-v3` (private; uses tokens from the environment) |
| `kaggle_dataset/`, `kaggle_kernel/` | Exactly what was uploaded to Kaggle |

## Data mix — clean-licence rebuild (train + eval, 72,034 rows)

Rebuilt on Dec 16, 2026 with **only clean, commercially usable licences** (Apache-2.0, CC BY 4.0, ODC-By, own data).
Removed: Dolly-15k and the Dolly-derived AI4Bharat Hindi Dolly part (CC BY-SA), all of ai4bharat/indic-instruct-data-v0.1 (no licence on its card),
the Alpaca-derived romanized Telugu set (OpenAI-generated), and Hinglish-instruct-10k (its card says synthetic/AI-generated).

Indic **74.9%** · English 22.5% (incl. ~7k Python coding) · German 2.6%.
Hindi 10.9%, Telugu 10.6%, Tamil 10.4%, Punjabi 7.1%, Gujarati 6.7%, Malayalam 6.5%, Marathi 6.3%, Bengali 6.2%, Kannada 5.2%, Urdu 4.9%.
Train **70,605** / eval **1,429**.

**Romanized Hinglish/Tenglish/Tanglish are now only the ~70 hand-written synthetic rows.** I searched HF for replacements and found none that were
both romanized assistant-style and cleanly licensed: chatbot-arena Hinglish (LMSYS terms), Roshan32 Hinglish (persona role-play),
Hinglish-Everyday-Conversations (banter), Telugu GPTeacher romanized (GPT-4 origin, broken translations), telugu-instructions-pure (Alpaca-derived).
Romanized input will still be understood partly through the system prompt and the romanized synthetic examples, but expect weaker romanized replies.
Hindi was topped up with Aya-collection machine-translated Hindi (PIQA + SODA) to replace the removed AI4Bharat Hindi rows.
Odia, Assamese and Tanglish have only a handful of synthetic rows; treat them as **beta**. See stats.md for the full tables.
The previous (unclean) build is kept in prev_v3_unclean/.

## Already done (Dec 16, 2026)

- Private Kaggle dataset: https://www.kaggle.com/datasets/chamakurilokesh/documind-v3-chat-data
- Private Kaggle notebook on GPU T4 (clean-licence data): https://www.kaggle.com/code/chamakurilokesh/documind-1b-v3-indic-qlora
- Kaggle secrets can't be set through the API, so this run **skips the in-notebook HF push**. When it
  finishes, run `./push_to_hf.sh` on the box (or add the secret and re-run, as below).

## Running it yourself on Kaggle (step by step)

1. **Upload the data**: Kaggle → Datasets → New Dataset → upload `train.jsonl` and `eval.jsonl` (name it `documind-v3-chat-data`, keep it private). Already done above.
2. **Open the notebook**: Code → New Notebook → File → Import Notebook → `kaggle_finetune_documind_1b_v3.ipynb`.
3. **Attach the data**: right panel → Add Input → `documind-v3-chat-data`.
4. **Add the HF token** (optional, for auto-push): Add-ons → Secrets → add `HF_TOKEN` = a Hugging Face *write* token → enable it for this notebook. Never paste tokens into code.
5. **Settings**: Accelerator **GPU T4 x2**, Internet **On**, Persistence **Files only**.
6. **Save Version → Save & Run All (Commit)** so it runs in the background. You can close the browser.
7. When it finishes, the Output tab has `documind-1b-v3/` (merged model), `documind-1b-v3-adapter/`, `documind-1b-v3-q8_0.gguf`,
   `eval_metrics.json`, `sample_generations.json` and `train_log.json`. With the secret set, the model is also pushed to https://huggingface.co/LokeshUE/documind-1b-v3 (private).
8. **Serve**: point the HF Space at `LokeshUE/documind-1b-v3`, or run the GGUF on CPU with llama.cpp / Ollama (`FROM ./documind-1b-v3-q8_0.gguf`).

**Expected time**: about 95k rows and 50M tokens, trained for 1 epoch at MAX_LEN 1536 → roughly 7–10 h on one T4. The notebook stops
training at 10 h (`TRAIN_HOURS_BUDGET`), saves, then merges, evaluates and exports within Kaggle's 12 h limit.
Checkpoints are saved every 250 steps. To continue a run that was cut off, attach the previous run's output as an input and run again; it resumes automatically.
Quick test: set `MAX_TRAIN_ROWS = 20000` (~2 h).

## Rebuilding the data

```bash
python3 -m venv .venv && .venv/bin/pip install pandas pyarrow huggingface_hub
.venv/bin/python build_dataset.py                  # full build, ~2 min after downloads (~1.6 GB)
.venv/bin/python build_dataset.py --no-unverified  # drop sources whose HF card has no licence field
```

## Honest expectations

- A 1.5B model **will still be weaker than ChatGPT**: less knowledge, and more mistakes on reasoning and long answers.
- Indic quality depends on how much data there is and how good it is. About 72% of this mix is Indic, but much of it is short human-written Aya answers or
  machine-translated (NLLB / IndicTrans2) text. Expect clearly better Hindi/Telugu/Tamil than v1's gibberish, but not native-level fluency.
- The Qwen tokenizer is token-hungry for Indic scripts (Telugu/Punjabi use ~2x the tokens of English), so long Indic answers cost more.
- The synthetic Indic sentences were written carefully but **haven't been checked by native speakers**. Please review them before claiming support.
- Facts: the model can still hallucinate. The honesty and abstention examples reduce this but don't remove it, so keep retrieval + citations in the app.

## Licence notes

Base model Qwen2.5-1.5B-Instruct: Apache-2.0. Data: Aya (Apache-2.0), OASST2 (Apache-2.0), self-oss-instruct (ODC-By), GermanQuAD (CC BY 4.0),
aya_collection machine-translated SODA/PIQA (Apache-2.0 collection; origins CC BY 4.0 / AFL-3.0), own repo + synthetic data.
No share-alike (CC BY-SA), non-commercial or unlicensed sources remain.
Dropped datasets and the reasons are listed in `stats.md`.


## v3.1 add-ons (2026-12-16)

| What | Files | Notes |
|---|---|---|
| Romanized Indic data | `romanize.py`, `romanized_templates.py`, `build_romanized.py` → `out_data/romanized.jsonl` (5,225 rows), `out_data/train_v3_1.jsonl` (75,829 rows) | Tenglish first; Hinglish, Tanglish, romanized kn/ml/mr/bn/gu. Licences in stats.md / manifest.json (`v3_1`). |
| Benchmark | `bench/build_bench.py`, `bench/run_bench.py`, `bench/bench.jsonl` (400 items), `bench/README.md` | Held out from all training files. Smoke results in `bench/results/`. |
| DPO prep | `build_dpo_pairs.py` → `out_data/dpo_pairs.jsonl` (4,312 pairs); `make_dpo_notebook.py` → `kaggle_dpo/`; `push_dpo_to_hf.sh` | Kaggle dataset `chamakurilokesh/documind-v3-dpo-data` (private). Kernel NOT pushed yet — run after v5 finishes: `.venv/bin/kaggle kernels push -p kaggle_dpo --accelerator NvidiaTeslaT4`. |
| GGUF CPU copy | `make_gguf.sh`, `prepare_fp16.py` (work dir /workspace/documind-gguf) | `LokeshUE/documind-1b-GGUF` (private). For v3: `./make_gguf.sh LokeshUE/documind-1b-v3 LokeshUE/documind-1b-v3-GGUF documind-1b-v3`. |

