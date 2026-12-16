# Learning from users (v15.1)

"Auto-train", done safely: Documind gets better from users' feedback **without
live weight updates**. There are two loops.

```
 user ── 👍/👎 (+ optional correction) ──► /api/feedback ──► PII scrub ──► store
   │                                                         (Supabase or data/learning/*.jsonl)
   └─ opted-in chats ─► /api/ask(stream) learn_consent ─► PII scrub ─► store
                                                                    │
     ONLINE (seconds, no retraining)                                │
       learned-answer index ◄────────────────────────────────────────┤
       • upvoted / approved answers are injected as source "learned-answers"
       • chunks behind downvoted answers are demoted for similar questions
       • cached answer for that question is evicted
                                                                    │
     OFFLINE (you decide when)                                      │
       scripts/review_feedback.py  (approve / reject corrections)  ◄┤
       scripts/export_feedback_dataset.py → feedback_sft.jsonl + feedback_dpo.jsonl
       → merge into documind-training-v3/out_data → Kaggle fine-tune → push to HF
```

## Consent and privacy

* Off by default. The first time someone rates an answer, the card shows a
  notice ("Phone numbers, emails, Aadhaar/PAN numbers and addresses are
  removed before anything is stored…") with **Share feedback** / **Don't
  share** and an "Always share my chats" checkbox; it can be changed anytime
  in Settings → *Help improve Documind*. Privacy mode always turns it off.
* The server enforces it: without `consent: true` (feedback) or
  `learn_consent: true` (chat logging), **no question/answer text is
  stored**. A thumbs-down still evicts the cached answer in memory.
* Everything stored is scrubbed by `rag/learning/pii.py`: emails, phone
  numbers (Indian, German, international), Aadhaar (Verhoeff-checked or
  4-4-4), VIDs, PAN, card numbers (Luhn), IBAN, IFSC, UPI IDs, passport
  numbers, IP addresses, street addresses / house numbers / PIN codes. The
  export scrubs again.
* Voters are stored as a salted hash (`LEARNING_SALT`), never as raw
  user/session ids. Tables have RLS on with no public policies.

## Online loop (no retraining)

`rag/learning/learned.py` + `retriever.py` wrap the retriever:

* **Learned answers.** An answer whose net votes reach
  `LEARNING_MIN_UPVOTES` (default 1), or an **approved** correction, becomes
  the learned answer for that question. When a new question overlaps it by
  at least `LEARNING_MATCH_THRESHOLD` (default 0.6 token Jaccard), it is
  placed first in the retrieval results as source `learned-answers`, so the
  normal grounded path (LLM with citation, or extractive) answers from it.
  Only for the shared corpus, never inside a user's uploaded documents or an
  explicit source filter.
* **Demotion.** For questions similar to a downvoted one (≥ 0.5 overlap),
  the chunks behind the bad answer score ×0.6 per net downvote (floor ×0.3).
  A learned answer that later gets more 👎 than 👍 is dropped.
* **Corrections are user-written**, so they stay `pending` until approved:
  `python scripts/review_feedback.py list | approve <id> | reject <id>`
  (or set `status` in the Supabase table). `LEARNING_AUTO_APPROVE_CORRECTIONS=1`
  skips review (not recommended for a public app).
* With Supabase the index refreshes in the background every
  `LEARNING_REFRESH_SECONDS` (120); locally it rebuilds on every new row.
  `GET /api/learning/stats` shows counts (no text).

## Offline loop: the retraining cycle

1. **Review** pending corrections: `python scripts/review_feedback.py list`,
   then `approve`/`reject`.
2. **Export** (same store as the app; Supabase env vars pick Supabase):
   ```
   python scripts/export_feedback_dataset.py --out feedback_export \
       --manifest /workspace/documind-training-v3/out_data/manifest.json
   ```
   * `feedback_sft.jsonl` – `{"messages":[system,user,assistant],"lang","source":"user-feedback","kind"}`
     from upvoted answers and approved corrections (same format as
     `out_data/train.jsonl`).
   * `feedback_dpo.jsonl` – TRL conversational preference rows
     `{"prompt":[system,user],"chosen":[assistant],"rejected":[assistant]}`
     from 👎 answers paired with the approved correction (or an upvoted
     answer) for the same question.
   * Options: `--min-upvotes 2`, `--since 2026-12-01`, `--include-pending`.
3. **Merge** into the dataset: append `feedback_sft.jsonl` to
   `documind-training-v3/out_data/train.jsonl` (dedupe, keep a held-out slice
   for eval), and keep `feedback_dpo.jsonl` for the DPO pass on top of v3.
4. **Fine-tune on Kaggle** with the existing notebook
   (`kaggle_finetune_documind_1b_v3.ipynb`), then the DPO round.
5. **Evaluate** against the current model on the held-out set; only switch if
   it is better.
6. **Push to Hugging Face** with `push_to_hf.sh` (new repo/revision), rebuild
   the GGUF with `make_gguf.sh`, and point the Space at it.

There are no live weight updates: the model only changes when you run this
cycle.

## Storage

`supabase/migrations/20261216_learning_feedback.sql` creates
`documind_feedback` and `documind_conversations` (RLS on, anon/authenticated
revoked). Without Supabase everything goes to `data/learning/*.jsonl`
(git-ignored; on Render's free tier that disk is ephemeral, so use Supabase in
production).

| Env | Default | Meaning |
|---|---|---|
| `LEARNING_ENABLED` | 1 | master switch |
| `LEARNING_BACKEND` | auto | auto / local / supabase |
| `LEARNING_DIR` | data/learning | local JSONL folder |
| `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` | – | same as the app DB |
| `LEARNING_MIN_UPVOTES` | 1 | net votes for a learned answer |
| `LEARNING_MATCH_THRESHOLD` | 0.6 | question overlap to use it |
| `LEARNING_AUTO_APPROVE_CORRECTIONS` | 0 | skip review |
| `LEARNING_REFRESH_SECONDS` | 120 | Supabase index refresh |
| `LEARNING_SALT` | built-in | salt for voter hashes (set your own) |
