# v14 — Language, Context, Reasoning & Trust Verification

## Root-cause analysis (Lokesh/Telugu failure)

Conversation: "write Lokesh name in Telugu text" → "लोकेश"
(Devanagari); "that is hindi" → a definition of "Namaste".

1. **Language, script and task were conflated** into one
   `route.language` string. Nothing recorded that the input was
   English, the requested output was Telugu, the requested script
   was Telugu script, and the task was transliteration (not
   translation, not native generation).
2. **No correction detection.** "that is hindi" was classified as
   a brand-new topic; the word "Hindi"/"Namaste" matched
   greeting/definition paths, so the previous request and answer
   were ignored.
3. **Translation/transliteration forced document retrieval**,
   quoting unrelated corpus text instead of answering directly.
4. **No post-generation verification.** Script validation existed
   (v13) only inside one AI-chat path; nothing checked relevance,
   instruction compliance or context consistency, and failures
   were shown to the user as-is.
5. **Fabricated trust percentages.** Truth Score 50% / grounded
   0% / Decision 92% were heuristic inventions; "grounded 0%" was
   displayed next to correct general answers, implying wrongness,
   and routing confidence was presented like answer confidence.

## Architecture improvements

- `rag/verify.py` (new): `analyze_language` (input language /
  requested language / requested script / task / subject),
  `detect_correction` (resolves "that is Hindi", "wrong answer",
  "you misunderstood", "I asked something else" against the
  previous user request + assistant answer), `verify_answer`
  (relevance, language, script, instruction, context, grounding;
  factual correctness is "not independently verified" unless
  cited evidence exists), `regen_instruction`.
- Router: new `language` intent (translation/transliteration,
  general-AI, no retrieval) and `knowledge_mode`
  (`general` | `document` | `hybrid`) on every route.
- `answer_question`: corrections outrank all intents/agents and
  re-answer the original request with acknowledgement (verified
  name table first, then AI with explicit correction instruction,
  then deterministic re-route). Every answer is verified; failure
  gets exactly one controlled regeneration; persistent
  script/instruction/grounding failure becomes an honest
  uncertainty acknowledgement. No loops.
- Web: corrections bypass research/image/memory direct answers;
  streaming language/correction turns use the verified
  whole-answer path; Decider may only recommend abstention —
  it no longer mints a truth score. Body adds `verification`,
  `language_analysis`, `correction`, `knowledge_mode`.
- Trust Panel: separated metrics (factual correctness, grounding,
  relevance, instruction compliance, language, script, context)
  as ✓/✗/— labels with evidence counts and a "How is this
  calculated?" explanation. `score`/`grounded_pct` are `null`.
  Routing confidence is labelled as routing only.

## Files changed

`rag/verify.py` (new), `rag/router.py`, `rag/answer.py`,
`rag/features.py`, `rag/web.py`, `rag/ui.py`, `rag/__init__.py`
(14.0.0), `rag/multilingual_eval.py` (new),
`training/eval/multilingual_eval.jsonl` (new),
`tests/test_v14_language_context_trust.py` (new), legacy trust
assertions in `tests/test_v7_features.py`,
`tests/test_v8_research_decider.py`,
`tests/test_v9_team_languages.py`, `tests/test_v12_studios.py`,
`README.md`, this doc, `docs/MULTILINGUAL_EVAL.md`.

Database changes: none. Model/inference changes: none (same
providers; verification is deterministic code around generation).

## Evaluation

`python -m rag.multilingual_eval` — 18 deterministic offline
cases (EN→TE/HI/TA transliteration, translation, native,
mixed-language, correction ×3 incl. exact Lokesh case, context
follow-up, document, document-only, general, coding).
Before v14: exact Lokesh correction case failed (definition of
"Namaste"); trust showed invented 50%/0%/92%.
After v14: **18/18 passed (100%)**, exact expected reply:
"You're right. I used Hindi script instead of Telugu. The
correct Telugu spelling is లోకేష్."

This suite measures routing/script/correction behaviour, not
live model quality or frontier performance.

## Remaining limitations

- Verified transliteration table covers common names only;
  unknown names need server AI (honest abstention offline).
- Relevance/factual checks are heuristic; factual correctness
  still needs cited evidence or human review.
- Correction detection is pattern-based (EN + common
  transliterations); unusual phrasings may miss.
- Streaming general/coding answers are verified in the final
  body, not token-by-token.

## Deployment / rollback

Deploy as usual (push to `main`, Render auto-deploys; health
`version: v14`). Rollback: revert the v14 commits — no database
migration, no env changes, API fields are additive except
`truth_score.score`/`grounded_pct` becoming `null` (clients must
not render them as percentages).
