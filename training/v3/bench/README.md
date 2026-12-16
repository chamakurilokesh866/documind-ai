# Documind benchmark (held-out, Indic-first)

`bench.jsonl` — 400 items, built by `build_bench.py` (seed 2026). Nothing in it appears in `train.jsonl`,
`train_v3_1.jsonl`, `romanized.jsonl` or `dpo_pairs.jsonl` (exact prompt match or >=50% shared word 8-grams).

| Category | Items | What it checks |
|---|---:|---|
| qa | 177 | held-out eval rows (en, hi, te, ta, kn, ml, mr, bn, gu, pa, ur, small de): chrF vs reference + language/script |
| romanized | 62 | romanized questions (Tenglish, Hinglish, Tanglish, kn/ml/mr/bn/gu): answer must stay romanized; factual ones key-checked |
| lang_switch | 34 | English prompt "Reply in X" -> answer in X's script |
| rag | 60 | fictional contexts (answer only in the context), questions in en/hi/te natively + others via "Answer in X": key accuracy, false abstention |
| rag_abstain | 36 | same contexts, unanswerable question -> must abstain |
| abstain | 31 | live / private / future facts with no context -> must abstain |

Note: 196 of the 1,429 rows in `out_data/eval.jsonl` have prompts that are exact duplicates of train prompts (Aya has
repeats), so eval loss from the v3 notebook is a bit optimistic. The benchmark skips all of them.

## Run

```bash
# local GGUF via llama-server (OpenAI API)
llama-server -m documind-1b-Q4_K_M.gguf --port 8089 --jinja &
python bench/run_bench.py --base-url http://localhost:8089/v1 --model documind-1b --sample 80
# live HF Space (keep it small - ZeroGPU quota!)
python bench/run_bench.py --base-url https://lokeshue-documind-1b-api.hf.space/v1 --model documind-1b --api-key-env HF_TOKEN --sample 10
# transformers (GPU or CPU)
python bench/run_bench.py --hf-model LokeshUE/documind-1b-v3
```

Results go to `bench/results/<run>.jsonl` + `.md` (per-language and per-category tables:
script_match, lang_match, chrF, key_acc, abstain_rate, false_abstain, latency). The abstention detector and the
same-script language check are keyword heuristics, so read a few answers too.
