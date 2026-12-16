# Documind-1B teacher distillation (v3.2)

Student base: Qwen/Qwen2.5-1.5B-Instruct (Apache-2.0); current live student: LokeshUE/documind-1b.

## Teachers (licences checked 2026-12-16 on the HF API, model card and LICENSE file)
| # | Model | Licence evidence | Role |
|---|---|---|---|
| 1 | [sarvamai/sarvam-m](https://huggingface.co/sarvamai/sarvam-m) (24B, Mistral-Small-3.1 base) | card: `license: apache-2.0`; LICENSE.txt starts "Apache License Version 2.0, January 2004"; card: "Full support for both Indic scripts and romanized versions of Indian languages" | Phase A, Indic and romanized (run via the [neuralnets/sarvam-m-4bit-q](https://huggingface.co/neuralnets/sarvam-m-4bit-q) bnb-4bit quant, tagged MIT; override with TEACHER_A) |
| 2 | [Qwen/Qwen3-8B](https://huggingface.co/Qwen/Qwen3-8B) / [Qwen3-8B-AWQ](https://huggingface.co/Qwen/Qwen3-8B-AWQ) | card: `license: apache-2.0`; LICENSE "Apache License Version 2.0" | Phase B (en/code/de) and fallback for A |
| 3 | [Qwen/Qwen3-14B-AWQ](https://huggingface.co/Qwen/Qwen3-14B-AWQ) | card: `license: apache-2.0` | optional stronger alternative to #2 |
| 4 | [Qwen/Qwen3-4B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) | card: `license: apache-2.0`; LICENSE Apache 2.0 | fast fallback |
| 5 | [Qwen/Qwen2.5-7B-Instruct](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct) | card: `license: apache-2.0` | backup (weaker on Indic) |

Apache-2.0 places no restriction on using outputs to train other models, and it allows commercial use.

Excluded: sarvamai/sarvam-1 (non-commercial); Qwen/Qwen2.5-3B-Instruct (LICENSE is "Qwen RESEARCH LICENSE AGREEMENT"); CohereLabs/aya-expanse-8b (cc-by-nc-4.0); google/gemma-* (Gemma terms, manually gated); Llama-family (custom licence with its own terms, not verified); sarvamai/sarvam-translate (GPL-3.0, a translation model).

## Files
- build_teacher_prompts.py builds kaggle_teacher_dataset/prompts.jsonl, deduped (exact match plus 6-gram overlap) against out_data/eval.jsonl and bench/bench.jsonl
- quality.py is the filter: script/language match, romanized-vs-English, length, truncation, refusals, leak markers (think tags, identity strings, CJK), and 4-gram repetition
- kaggle_teacher/ holds the notebook (main_cell.py, gen.py, kernel-metadata.json); make_teacher_notebook.py rebuilds it
- launch_teacher.sh pushes the kernel when a GPU slot is free (use --once for a single check); it keeps a slot free for the DPO routine
- merge_teacher.py --download writes out_data/train_v3_2.jsonl, sft_teacher_v1.jsonl, dpo_pairs_v3_2.jsonl and distill_summary.json
