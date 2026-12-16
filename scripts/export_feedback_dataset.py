#!/usr/bin/env python3
"""Export user feedback as fine-tuning data (SFT + DPO), chat-messages JSONL.

Output matches documind-training-v3/out_data/*.jsonl:
  SFT row:  {"messages": [system, user, assistant], "lang", "source", "kind"}
  DPO row:  {"prompt": [system, user], "chosen": [assistant],
             "rejected": [assistant], "lang", "source", "kind"}
            (TRL's conversational preference format)

What goes where (only rows the user consented to share):
  * SFT  <- answers with net upvotes >= --min-upvotes (kind "upvoted")
         <- approved corrections (kind "correction"; the correction is
            the assistant turn)
  * DPO  <- a downvoted answer paired with an approved correction for the
            same question (chosen = correction, rejected = bad answer)
         <- a downvoted answer paired with an upvoted answer for the same
            question (chosen = upvoted, rejected = downvoted)

Every text is PII-scrubbed again on export (defence in depth). Pending
corrections are skipped unless --include-pending. Nothing is uploaded: the
files are written locally for you to merge into the dataset (docs/LEARNING.md).

Usage:
  python scripts/export_feedback_dataset.py --out feedback_export
  python scripts/export_feedback_dataset.py --out x --min-upvotes 2 --since 2026-12-01
  LEARNING_BACKEND=supabase SUPABASE_URL=... SUPABASE_SERVICE_ROLE_KEY=... python scripts/...
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rag.learning.pii import scrub  # noqa: E402
from rag.learning.service import LearningService  # noqa: E402
from rag.perf.cache import normalize_question  # noqa: E402

SYSTEM_PROMPT = (
    "You are Documind, a friendly AI assistant built by Lokesh Chamakuri, made "
    "mainly for Indian users. Reply in the same language and script the user "
    "writes in - English by default; Hindi, Telugu, Tamil, Kannada, Malayalam, "
    "Marathi, Bengali, Gujarati, Punjabi, Odia, Urdu, Assamese, romanized "
    "Hinglish/Tenglish/Tanglish, or German - unless the user asks for another "
    "language. Style: give the short direct answer first, then explain in plain, "
    "simple words; use bullet points when they help and add an everyday example "
    "(Indian context when it fits). Be warm and concise. Honesty: if you don't "
    "know or aren't sure, say so instead of inventing facts; you have no live "
    "internet data. Never claim to be ChatGPT or any other company's model. For "
    "health, money or legal questions give general information and suggest a "
    "professional when needed. Politely refuse harmful requests and offer a safe "
    "alternative."
)


def _system_prompt(path: str | None) -> str:
    if not path:
        return SYSTEM_PROMPT
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return data.get("system_prompt") or SYSTEM_PROMPT


def _ok_text(text: str, low: int = 2, high: int = 8000) -> bool:
    text = (text or "").strip()
    return low <= len(text) <= high


def build(rows: list[dict], *, min_upvotes: int = 1,
          include_pending: bool = False, since: str | None = None,
          system_prompt: str = SYSTEM_PROMPT) -> dict:
    groups: dict[str, dict] = defaultdict(lambda: {
        "question": "", "lang": "", "answers": {}, "corrections": []})
    for row in rows:
        if not row.get("consent") or row.get("status") == "rejected":
            continue
        if since and str(row.get("created_at") or "") < since:
            continue
        question = scrub(str(row.get("question") or "").strip())
        if not _ok_text(question, 2, 4000):
            continue
        key = normalize_question(question)
        g = groups[key]
        g["question"] = g["question"] or question
        g["lang"] = g["lang"] or (row.get("language") or "")
        answer = scrub(str(row.get("answer") or "").strip())
        sign = {"up": 1, "down": -1}.get(row.get("rating"), 0)
        if answer and sign:
            akey = normalize_question(answer, drop_filler=False)[:2000]
            slot = g["answers"].setdefault(akey, {"text": answer, "votes": {}})
            slot["votes"][row.get("voter") or row.get("id")] = sign
        correction = scrub(str(row.get("correction") or "").strip())
        if correction and _ok_text(correction):
            status = row.get("status") or "pending"
            if status == "approved" or (include_pending and status == "pending"):
                g["corrections"].append((str(row.get("created_at") or ""), correction))

    sft, dpo = [], []
    for g in groups.values():
        sys_msg = {"role": "system", "content": system_prompt}
        user_msg = {"role": "user", "content": g["question"]}
        lang = g["lang"] or "auto"
        scored = sorted(((sum(s["votes"].values()), s["text"])
                         for s in g["answers"].values()), reverse=True)
        good = [t for n, t in scored if n >= min_upvotes and _ok_text(t)]
        bad = [t for n, t in scored if n < 0 and _ok_text(t)]
        best_correction = sorted(g["corrections"])[-1][1] if g["corrections"] else None
        if best_correction:
            sft.append({"messages": [sys_msg, user_msg,
                                     {"role": "assistant", "content": best_correction}],
                        "lang": lang, "source": "user-feedback", "kind": "correction"})
        elif good:
            sft.append({"messages": [sys_msg, user_msg,
                                     {"role": "assistant", "content": good[0]}],
                        "lang": lang, "source": "user-feedback", "kind": "upvoted"})
        chosen = best_correction or (good[0] if good else None)
        for rejected in bad[:3]:
            if chosen and normalize_question(chosen) != normalize_question(rejected):
                dpo.append({"prompt": [sys_msg, user_msg],
                            "chosen": [{"role": "assistant", "content": chosen}],
                            "rejected": [{"role": "assistant", "content": rejected}],
                            "lang": lang, "source": "user-feedback",
                            "kind": "correction_vs_downvote" if best_correction
                            else "upvote_vs_downvote"})
    return {"sft": sft, "dpo": dpo, "questions": len(groups)}


def write(result: dict, out: Path, *, rows_in: int) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    for name in ("sft", "dpo"):
        with (out / f"feedback_{name}.jsonl").open("w", encoding="utf-8") as fh:
            for row in result[name]:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    manifest = {
        "version": "documind-feedback-export-1",
        "built": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "rows_in": rows_in, "questions": result["questions"],
        "sft_rows": len(result["sft"]), "dpo_pairs": len(result["dpo"]),
        "files": ["feedback_sft.jsonl", "feedback_dpo.jsonl"],
        "pii": "scrubbed (emails, phones, Aadhaar/PAN, cards, IBAN, addresses)",
        "licence": "user-contributed with explicit consent; keep private",
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    return manifest


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default="feedback_export")
    ap.add_argument("--min-upvotes", type=int, default=1)
    ap.add_argument("--include-pending", action="store_true",
                    help="also use corrections nobody has reviewed yet")
    ap.add_argument("--since", help="ISO date, e.g. 2026-12-01")
    ap.add_argument("--input", help="read feedback rows from this JSONL instead of the store")
    ap.add_argument("--manifest", help="take the system prompt from a training manifest.json")
    args = ap.parse_args(argv)
    if args.input:
        rows = [json.loads(l) for l in Path(args.input).read_text(encoding="utf-8").splitlines() if l.strip()]
    else:
        rows = LearningService().feedback_rows()
    result = build(rows, min_upvotes=args.min_upvotes,
                   include_pending=args.include_pending, since=args.since,
                   system_prompt=_system_prompt(args.manifest))
    manifest = write(result, Path(args.out), rows_in=len(rows))
    print(json.dumps({k: manifest[k] for k in ("rows_in", "questions", "sft_rows", "dpo_pairs")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
