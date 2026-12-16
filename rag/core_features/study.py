"""Exam and study mode (v16): MCQs with an answer key and
explanations, plus flashcards, from an uploaded document, pasted text
or a topic.

The LLM fallback chain (own model -> NVIDIA -> OpenAI-compatible)
writes the questions as JSON. When no provider answers, or the JSON
is unusable, a deterministic generator builds cloze-style MCQs from
the source sentences, so the feature always works offline.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter

MAX_MATERIAL_CHARS = 7000
MIN_COUNT, MAX_COUNT, DEFAULT_COUNT = 3, 15, 8

_STOP = set("""
a an and are as at be been being but by can could did do does for from had
has have he her his how i if in into is it its may might more most must my
no not of on or our out over shall she should so some such than that the
their them then there these they this those through to under up upon was we
were what when where which while who whom why will with would you your also
about after again against all am any because before below between both
down during each few further here just only other own same too very
using used use one two three first second new many much well even into
der die das und ist ein eine nicht mit von zu den dem des im auf für
""".split())

_SENT_SPLIT = re.compile(r"(?<=[.!?\u0964\u0965])\s+|\n+")
_WORD = re.compile(r"[^\W\d_][\w\u0900-\u0DFF'-]{3,}", re.UNICODE)


def clamp_count(value) -> int:
    try:
        n = int(value)
    except (TypeError, ValueError):
        return DEFAULT_COUNT
    return max(MIN_COUNT, min(MAX_COUNT, n))


def _clean_line(line: str) -> str:
    line = re.sub(r"^\s*(#+|[-*>]|\d+[.)])\s*", "", line)
    line = re.sub(r"\[(\d+)\]|\*\*|__|\x60", "", line)
    return re.sub(r"\s+", " ", line).strip()


def sentences(text: str) -> list[str]:
    out = []
    for raw in _SENT_SPLIT.split(text or ""):
        s = _clean_line(raw)
        words = s.split()
        if 6 <= len(words) <= 45 and not s.lower().startswith(("source url:", "title:")):
            out.append(s)
    return out


def _keywords(text: str) -> Counter:
    return Counter(w.lower() for w in _WORD.findall(text or "")
                   if w.lower() not in _STOP)


def _stable_shuffle(options: list[str], seed: str) -> list[str]:
    return sorted(options, key=lambda o: hashlib.sha256(
        (seed + "|" + o).encode("utf-8")).hexdigest())


def deterministic_set(title: str, text: str, count: int) -> dict:
    """Cloze MCQs + flashcards straight from the source sentences."""
    freq = _keywords(text)
    vocab = [w for w, _ in freq.most_common(80)]
    picked = []
    seen_answers = set()
    for sentence in sentences(text):
        words = [w for w in _WORD.findall(sentence) if w.lower() in freq
                 and w.lower() not in _STOP and w.lower() not in seen_answers]
        if not words:
            continue
        # Prefer informative words: frequent in the document, but long.
        answer = max(words, key=lambda w: (min(freq[w.lower()], 4), len(w)))
        seen_answers.add(answer.lower())
        picked.append((sentence, answer))
        if len(picked) >= count:
            break
    mcqs, cards = [], []
    for i, (sentence, answer) in enumerate(picked):
        cloze = re.sub(r"(?<!\w)" + re.escape(answer) + r"(?!\w)", "_____",
                       sentence, count=1)
        pool = [w for w in vocab if w != answer.lower()
                and abs(len(w) - len(answer)) <= 6]
        distractors = []
        for w in pool:
            if w not in distractors and w not in sentence.lower():
                distractors.append(w)
            if len(distractors) == 3:
                break
        for w in vocab:
            if len(distractors) == 3:
                break
            if w != answer.lower() and w not in distractors:
                distractors.append(w)
        if len(distractors) < 3:
            continue
        display = lambda w: w if not answer[:1].isupper() else w[:1].upper() + w[1:]
        options = _stable_shuffle([answer] + [display(d) for d in distractors],
                                  sentence)
        mcqs.append({
            "question": f"Fill in the blank: {cloze}",
            "options": options,
            "answer_index": options.index(answer),
            "explanation": f"The source says: \u201c{sentence}\u201d",
        })
        cards.append({"front": cloze, "back": f"{answer} \u2014 {sentence}"})
    return {"title": title or "Study set", "mcqs": mcqs, "flashcards": cards,
            "method": "extractive"}


def _json_block(text: str):
    text = (text or "").strip()
    text = re.sub(r"^\x60{3}(?:json)?\s*|\s*\x60{3}$", "", text, flags=re.I)
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        return json.loads(text[start:end + 1])
    except ValueError:
        return None


def validate_set(data, count: int) -> tuple[list[dict], list[dict]]:
    mcqs, cards = [], []
    if not isinstance(data, dict):
        return mcqs, cards
    for item in data.get("mcqs") or data.get("questions") or []:
        if not isinstance(item, dict):
            continue
        q = str(item.get("question") or "").strip()
        options = item.get("options")
        if not q or not isinstance(options, list) or len(options) != 4:
            continue
        options = [re.sub(r"^\s*[A-Da-d][).:]\s+", "", str(o)).strip()[:300]
                   for o in options]
        if any(not o for o in options) or len(set(o.lower() for o in options)) != 4:
            continue
        idx = item.get("answer_index", item.get("answer"))
        if isinstance(idx, str):
            s = idx.strip()
            if len(s) == 1 and s.upper() in "ABCD":
                idx = "ABCD".index(s.upper())
            elif s.isdigit():
                idx = int(s)
            else:
                idx = next((i for i, o in enumerate(options)
                            if o.lower() == s.lower()), None)
        if not isinstance(idx, int) or isinstance(idx, bool) or not 0 <= idx <= 3:
            continue
        mcqs.append({"question": q[:600], "options": options,
                     "answer_index": idx,
                     "explanation": str(item.get("explanation") or "").strip()[:800]})
        if len(mcqs) >= count:
            break
    for item in data.get("flashcards") or []:
        if isinstance(item, dict):
            front = str(item.get("front") or "").strip()
            back = str(item.get("back") or "").strip()
            if front and back:
                cards.append({"front": front[:400], "back": back[:800]})
        if len(cards) >= count:
            break
    return mcqs, cards


LANG_NAMES = {"en": "English", "hi": "Hindi", "te": "Telugu", "ta": "Tamil",
              "kn": "Kannada", "ml": "Malayalam", "bn": "Bengali",
              "mr": "Marathi", "gu": "Gujarati", "pa": "Punjabi",
              "or": "Odia", "ur": "Urdu", "de": "German"}


def study_messages(title: str, material: str, count: int, language: str) -> list[dict]:
    lang = LANG_NAMES.get(language or "", "the same language as the material")
    schema = ('{"mcqs":[{"question":"...","options":["...","...","...","..."],'
              '"answer_index":0,"explanation":"..."}],'
              '"flashcards":[{"front":"...","back":"..."}]}')
    return [
        {"role": "system", "content": (
            "You are an expert Indian exam setter (school, university, UPSC/SSC "
            "style). Write clear multiple-choice questions that test "
            "understanding, each with exactly 4 distinct options, one correct "
            "answer, and a one or two sentence explanation that cites the "
            "material. Use ONLY facts in the material. Reply with JSON only, "
            "no markdown, matching: " + schema)},
        {"role": "user", "content": (
            f"Write {count} MCQs and {count} flashcards in {lang} about "
            f"\u201c{title}\u201d.\n\nMATERIAL:\n{material[:MAX_MATERIAL_CHARS]}")},
    ]


def generate(title: str, material: str, count: int, language: str = "",
             *, llm=None) -> dict:
    """llm(messages) -> str, or None for offline. Never raises."""
    count = clamp_count(count)
    fallback = deterministic_set(title, material, count)
    if llm is not None:
        try:
            reply = llm(study_messages(title, material, count, language))
        except Exception:
            reply = None
        mcqs, cards = validate_set(_json_block(reply or ""), count)
        if len(mcqs) >= min(2, count):
            return {"title": title or "Study set", "mcqs": mcqs,
                    "flashcards": cards or fallback["flashcards"],
                    "method": "ai"}
    return fallback
