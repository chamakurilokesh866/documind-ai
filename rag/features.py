"""DocuMind v7 unique features: pure, deterministic helpers.

Truth Score, Document X-Ray, CV-to-Job Match, tri-lingual
detection (EN/DE/Telugu), Exam Mode cards, Agent Team poster copy
and WhatsApp webhook parsing. Everything here is extractive /
heuristic and honest about it — AI enhancement happens in
rag/web.py only when a server AI provider is configured, and
these helpers are the always-available fallback.
"""

from __future__ import annotations

import re
from collections import Counter

# ------------------------------------------------------------------
# 4. Tri-lingual EN / DE / Telugu
# ------------------------------------------------------------------
_TELUGU_SCRIPT = re.compile(r"[\u0c00-\u0c7f]")
_TELUGU_TRANSLIT = frozenset({
    "nenu", "meeru", "ela", "undi", "unnaru", "cheppu", "cheppandi",
    "dhanyavadalu", "namaste", "bagunnara", "emi", "enduku", "ekkada",
    "eppudu", "avunu", "kadu", "ledu", "chala", "konchem", "ippudu",
    "repu", "ninna", "ivvala", "naaku", "neeku", "maaku", "vaallu",
    "istunnaru", "chestunnaru", "vastunnaru", "telugu", "sare",
})
_GERMAN_WORDS = frozenset({
    "und", "die", "der", "das", "ist", "ich", "nicht", "wie", "was",
    "warum", "wann", "wo", "wer", "kann", "mit", "für", "von", "zu",
    "den", "ein", "eine", "hallo", "danke", "bitte", "guten",
})


def detect_language(text: str) -> str:
    """'te' (Telugu script or transliteration), 'de', else 'en'."""
    raw = text or ""
    if _TELUGU_SCRIPT.search(raw):
        return "te"
    words = re.findall(r"[a-zäöüß]+", raw.lower())
    if not words:
        return "en"
    te_hits = sum(w in _TELUGU_TRANSLIT for w in words)
    if te_hits >= 2 or (te_hits == 1 and len(words) <= 4):
        return "te"
    if any(c in raw for c in "äöüßÄÖÜ") or \
            sum(w in _GERMAN_WORDS for w in words) >= 2:
        return "de"
    return "en"


# ------------------------------------------------------------------
# 1. Truth Score
# ------------------------------------------------------------------
_NEGATION_PAIRS = [
    (r"\bis\b", r"\bis not\b"), (r"\bcan\b", r"\bcannot\b|\bcan'?t\b"),
    (r"\ballowed\b", r"\bnot allowed\b"),
    (r"\brequired\b", r"\bnot required\b"),
    (r"\balways\b", r"\bnever\b"), (r"\bfree\b", r"\bnot free\b"),
]


def truth_score(*, mode: str, confidence: float, citations: list,
                abstained: bool, answer: str = "",
                sources_used: list | None = None) -> dict:
    """Heuristic trust breakdown for one answer (not a fact check).

    Grounded document answers with citations score highest;
    abstention is scored as honest (not as failure); general AI /
    chat answers are labelled ungrounded. Contradictions are a
    simple negation-pair heuristic over the answer text.
    """
    citations = citations or []
    sources = sorted({
        str(c.get("source") or c.get("title") or "")
        for c in citations if isinstance(c, dict)
    } - {""})
    if sources_used:
        sources = sorted(set(sources) | set(sources_used))
    contradictions = []
    lowered = (answer or "").lower()
    for positive, negative in _NEGATION_PAIRS:
        if re.search(positive, lowered) and re.search(negative, lowered):
            contradictions.append(
                f"Contains both '{positive}' and its negation — "
                "check the cited sources.")
    sentences = [s for s in re.split(r"[.!?]+", answer or "")
                 if len(s.strip()) > 12]
    if abstained:
        score, grounded = 90, 0
        verdict = "Honest abstention — no source, no guess"
    elif mode in ("ai", "llm", "extractive") and citations:
        grounded = min(100, round(
            55 + 45 * max(0.0, min(1.0, confidence))))
        score = grounded
        verdict = "Grounded in cited documents"
    elif mode in ("ai", "llm", "extractive"):
        grounded, score = 40, 45
        verdict = "Document mode but no citations attached"
    elif mode == "image":
        grounded, score = 0, 70
        verdict = "Generated image — visual, not a factual claim"
    else:
        grounded, score = 0, 50
        verdict = "General AI / chat — not grounded in documents"
    if contradictions:
        score = max(0, score - 15 * len(contradictions))
    return {
        "score": int(score),
        "grounded_pct": int(grounded),
        "sources": sources,
        "source_count": len(sources),
        "citation_count": len(citations),
        "claims": len(sentences),
        "contradictions": contradictions,
        "abstained": bool(abstained),
        "verdict": verdict,
        "method": "heuristic: mode + confidence + citations + "
                  "negation check; not an external fact check",
    }


# ------------------------------------------------------------------
# 2. Document X-Ray
# ------------------------------------------------------------------
_DATE_RE = re.compile(
    r"\b\d{1,2}[./-]\d{1,2}[./-]\d{2,4}\b"
    r"|\b\d{4}-\d{2}-\d{2}\b"
    r"|\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*"
    r"\s+\d{1,2},?\s+\d{4}\b", re.I)
_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
_MONEY_RE = re.compile(r"(?:€|\$|₹|EUR|USD|INR)\s?\d[\d,.]*")
_RISK_WORDS = ("deadline", "penalty", "fee", "fine", "expires",
               "expiry", "must", "required", "obligation", "liable",
               "termination", "notice period", "overdue", "warning")
_STOP = frozenset(
    "the a an and or of to in is are was were for with on at by "
    "this that it as be from der die das und ist ein eine mit für "
    "von zu den im am".split())


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", text or "")
    return [p.strip() for p in parts if len(p.strip()) > 25]


def _top_sentences(text: str, limit: int = 4) -> list[str]:
    sentences = _sentences(text)
    if len(sentences) <= limit:
        return sentences
    freq = Counter(
        w for w in re.findall(r"[a-zäöüß]{3,}", text.lower())
        if w not in _STOP)
    scored = sorted(
        sentences,
        key=lambda s: sum(freq[w] for w in
                          re.findall(r"[a-zäöüß]{3,}", s.lower())),
        reverse=True)
    chosen = scored[:limit]
    return [s for s in sentences if s in chosen]


def document_xray(title: str, text: str) -> dict:
    """Summary, risks/missing, dates/entities, answerable questions."""
    text = (text or "")[:200_000]
    lowered = text.lower()
    dates = sorted(set(_DATE_RE.findall(text)))[:20]
    entities = sorted(set(_EMAIL_RE.findall(text)))[:10]
    money = sorted(set(_MONEY_RE.findall(text)))[:10]
    proper = Counter(re.findall(
        r"\b[A-Z][a-z]{2,}(?:\s+[A-Z][a-z]{2,})?\b", text))
    entities += [name for name, n in proper.most_common(12)
                 if n >= 2 and name.lower() not in _STOP][:8]
    risks = [s for s in _sentences(text)
             if any(w in s.lower() for w in _RISK_WORDS)][:6]
    missing = []
    checks = {
        "a date": bool(dates),
        "contact details (email/phone)": bool(
            entities and _EMAIL_RE.search(text))
            or bool(re.search(r"\+?\d[\d\s/-]{7,}\d", text)),
        "a signature/name block": any(
            w in lowered for w in ("signature", "signed", "regards")),
        "amounts/prices": bool(money),
    }
    for label, present in checks.items():
        if not present:
            missing.append(f"No {label} found in the document.")
    headings = [ln.strip("# ").strip() for ln in text.splitlines()
                if ln.strip().startswith("#") and len(ln.strip()) > 3][:6]
    questions = [f"What does the document say about {h}?"
                 for h in headings]
    if dates:
        questions.append("What are the important dates and deadlines?")
    if risks:
        questions.append("What are the risks, fees or obligations?")
    if money:
        questions.append("What amounts or prices are mentioned?")
    questions.append(f"Summarise {title or 'this document'} in 5 bullets.")
    return {
        "title": title or "Document",
        "characters": len(text),
        "summary": _top_sentences(text),
        "dates": dates,
        "entities": entities,
        "amounts": money,
        "risks": risks,
        "missing": missing,
        "answerable_questions": questions[:8],
        "method": "extractive (frequency summary + pattern scan)",
    }


# ------------------------------------------------------------------
# 3. CV-to-Job Match
# ------------------------------------------------------------------
_SKILLS = [
    "python", "sql", "excel", "power bi", "tableau", "pandas",
    "numpy", "machine learning", "deep learning", "nlp", "rag",
    "llm", "tensorflow", "pytorch", "scikit-learn", "statistics",
    "data analysis", "data visualization", "javascript",
    "typescript", "react", "next.js", "node.js", "java", "c++",
    "git", "github", "docker", "kubernetes", "aws", "azure", "gcp",
    "postgresql", "mysql", "mongodb", "rest api", "fastapi",
    "flask", "django", "html", "css", "figma", "agile", "scrum",
    "a/b testing", "etl", "spark", "hadoop", "linux", "german",
    "english", "communication", "teamwork", "project management",
]


def _skills_in(text: str) -> list[str]:
    lowered = f" {(text or '').lower()} "
    return [s for s in _SKILLS
            if re.search(rf"(?<![a-z0-9]){re.escape(s)}(?![a-z0-9])",
                         lowered)]


def cv_job_match(cv_text: str, job_text: str) -> dict:
    """Match %, present/missing skills, rewrites, interview prep."""
    job_skills = _skills_in(job_text)
    cv_skills = _skills_in(cv_text)
    present = [s for s in job_skills if s in cv_skills]
    missing = [s for s in job_skills if s not in cv_skills]
    match_pct = round(100 * len(present) / len(job_skills)) \
        if job_skills else 0
    rewrites = []
    for line in (cv_text or "").splitlines():
        clean = line.strip(" -•\t")
        if len(clean) < 25:
            continue
        hit = [s for s in present if s in clean.lower()]
        if hit:
            rewrites.append({
                "original": clean[:220],
                "rewrite": (f"Delivered {hit[0]} work: "
                            f"{clean[0].lower()}{clean[1:]}"
                            " — add a metric (%, time, users) "
                            "to quantify impact.")[:320],
            })
        if len(rewrites) >= 4:
            break
    prep = [f"Tell me about your experience with {s}."
            for s in present[:4]]
    prep += [f"This role needs {s} — how would you get up to "
             f"speed in your first month?" for s in missing[:4]]
    prep.append("Why this company, and why Berlin?")
    return {
        "match_pct": match_pct,
        "job_skills": job_skills,
        "present_skills": present,
        "missing_skills": missing,
        "cv_skills": cv_skills,
        "bullet_rewrites": rewrites,
        "interview_prep": prep,
        "method": "skill-lexicon match (extractive fallback; "
                  "AI rewrite used when server AI is configured)",
    }


# ------------------------------------------------------------------
# 7. Exam Mode
# ------------------------------------------------------------------
def exam_cards(title: str, text: str, limit: int = 12) -> dict:
    """Flashcards (cloze) + multiple-choice quiz from a document."""
    sentences = _top_sentences(text, limit=limit)
    freq = Counter(
        w for w in re.findall(r"[a-zäöüß]{4,}", (text or "").lower())
        if w not in _STOP)
    keywords = [w for w, _ in freq.most_common(40)]
    cards, quiz = [], []
    for i, sentence in enumerate(sentences):
        words = [w for w in re.findall(r"[A-Za-zäöüß]{4,}", sentence)
                 if w.lower() in keywords]
        if not words:
            continue
        answer = max(words, key=lambda w: freq[w.lower()])
        cloze = re.sub(rf"\b{re.escape(answer)}\b", "_____",
                       sentence, count=1, flags=re.I)
        cards.append({"front": cloze, "back": answer,
                      "source_sentence": sentence})
        distractors = [k for k in keywords
                       if k != answer.lower()][:3]
        if len(distractors) == 3:
            options = distractors + [answer.lower()]
            # Deterministic shuffle by index so tests are stable.
            options = options[i % 4:] + options[:i % 4] \
                if i % 4 else options
            quiz.append({"question": cloze, "options": options,
                         "answer": answer.lower()})
        if len(cards) >= limit:
            break
    return {"title": title or "Exam", "flashcards": cards,
            "quiz": quiz,
            "method": "cloze deletion over key terms (extractive)"}


# ------------------------------------------------------------------
# 5. Agent Team poster copy (Documind writes, VisionMind draws)
# ------------------------------------------------------------------
def poster_copy(topic: str, text: str = "") -> dict:
    topic = (topic or "DocuMind AI").strip()[:120]
    points = _top_sentences(text, limit=3) if text else []
    if not points:
        points = [
            f"Discover {topic} — clear, honest, useful.",
            "Built in Berlin by Lokesh Chamakuri.",
            "Try it today and see the difference.",
        ]
    return {
        "headline": topic.upper(),
        "subheadline": points[0][:140],
        "bullets": [p[:120] for p in points[1:3]] or points[:2],
        "image_prompt": (
            f"Professional poster background for '{topic}', "
            "dark modern design, purple accent, clean composition, "
            "no text, high quality"),
        "pipeline": ["Documind-1B wrote the copy",
                     "VisionMind-1B generated the image"],
    }


# ------------------------------------------------------------------
# 8. WhatsApp webhook parsing (stub — setup documented in README)
# ------------------------------------------------------------------
def parse_whatsapp_payload(payload: dict) -> list[dict]:
    """Extract {from, text} messages from a Meta webhook payload."""
    messages = []
    if not isinstance(payload, dict):
        return messages
    for entry in payload.get("entry") or []:
        for change in (entry or {}).get("changes") or []:
            value = (change or {}).get("value") or {}
            for msg in value.get("messages") or []:
                text = ((msg.get("text") or {}).get("body") or "")
                if text:
                    messages.append({
                        "from": str(msg.get("from") or ""),
                        "text": text[:2000],
                        "id": str(msg.get("id") or ""),
                    })
    return messages
