# Multilingual evaluation suite (v14)

Dataset: `training/eval/multilingual_eval.jsonl` (18 cases).
Runner: `python -m rag.multilingual_eval` (deterministic,
offline, `use_llm=False`).

Categories: transliteration (EN→Telugu/Hindi/Tamil, proper
names), translation, native generation routing, mixed-language,
correction (exact Lokesh case + variants), context follow-up,
document, document-only, general, coding. Each case checks
expected/forbidden text, language, intent, knowledge mode,
correction detection and verification pass.

Latest run: **18/18 passed (100.0%)**.

Honest scope: this measures routing, script, correction and
context behaviour. It does not measure live model fluency or
factual accuracy; held-out model evaluation remains in
`docs/EVALUATION_PLAN.md`.
