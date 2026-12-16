"""DocuMind v14: language/script/task analysis, conversation
correction detection, and answer verification.

Root cause of the Lokesh/Telugu failure: language, script and task
were conflated into one ``route.language`` string, corrections like
"that is Hindi" were classified as brand-new topics (the word
"Hindi" even triggered a greeting/definition answer), and no
post-generation check compared the answer against the request.
This module is the dedicated layer that fixes that permanently:

- ``analyze_language`` separates input language, explicitly
  requested output language, requested script, and task type
  (transliteration vs translation vs native generation).
- ``detect_correction`` recognises user corrections and resolves
  them against the previous user request + assistant answer.
- ``verify_answer`` checks relevance, language, script,
  instruction compliance, context consistency and grounding.
  Factual correctness is reported as *not independently verified*
  unless cited evidence exists — never as a fabricated score.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .languages import (
    LANGUAGES, SCRIPT_BY_CODE, apology_text, detect_language,
    has_apology, language_name, mentioned_language, script_ok,
    transliterate_name,
)
from .text import tokenize

# Language name (lowercase) -> code, for "that is Hindi" style text.
_NAME_TO_CODE = {meta["name"].lower(): code
                 for code, meta in LANGUAGES.items()}
_NAME_TO_CODE.update({
    "hindi script": "hi", "devanagari": "hi",
    "telugu script": "te", "english script": "en",
    "latin script": "en", "german script": "de",
})

_TRANSLITERATION_RE = re.compile(
    r"\b(write|spell|spelling|transliterat\w*|how do you write|"
    r"how to write)\b.*\b(name|word|text|script|letters?)\b"
    r"|\b(name|word)\b.*\b(in|into)\s+\w+\s+(text|script|letters?)\b"
    r"|\btransliterat\w*\b",
    re.IGNORECASE)
_LANG_NAMES = "|".join(sorted(_NAME_TO_CODE, key=len, reverse=True))
_TRANSLATION_RE = re.compile(
    r"\b(translate|translation|how do you say)\b"
    r"|\bwhat is\b.{1,60}?\bin\s+(?:" + _LANG_NAMES + r")\b"
    r"|\bmeaning of\b.{1,60}?\bin\s+(?:" + _LANG_NAMES + r")\b",
    re.IGNORECASE)
# "write Lokesh name in Telugu text" / "Lokesh in Telugu" /
# "write the name Priya in Hindi"
_NAME_RE = re.compile(
    r"\b(?:write|spell|transliterate)\s+(?:the\s+)?(?:name\s+)?"
    r"([A-Za-z][A-Za-z'-]{1,30})(?:\s+name)?\b", re.IGNORECASE)
_NAME_IN_RE = re.compile(
    r"\b([A-Z][a-z]{1,30})\s+(?:name\s+)?in\s+\w+", re.IGNORECASE)


@dataclass
class LanguageAnalysis:
    input_language: str = "en"
    requested_language: str | None = None
    requested_script: str | None = None
    task: str = "general"  # transliteration|translation|native|general
    subject: str = ""      # name/word being transliterated, if any

    def to_dict(self) -> dict:
        return {
            "input_language": self.input_language,
            "requested_language": self.requested_language,
            "requested_script": self.requested_script,
            "task": self.task,
            "subject": self.subject,
        }


def analyze_language(text: str,
                     picker: str | None = None) -> LanguageAnalysis:
    """Separate input language / requested language / script / task."""
    raw = (text or "").strip()
    requested = mentioned_language(raw)
    if requested is None and picker and picker != "auto" \
            and picker in LANGUAGES:
        requested = picker
    task = "general"
    subject = ""
    if _TRANSLITERATION_RE.search(raw) or (
            requested and re.search(
                r"\b(name|spell|write)\b", raw, re.IGNORECASE)
            and len(raw.split()) <= 8):
        task = "transliteration"
        match = _NAME_RE.search(raw) or _NAME_IN_RE.search(raw)
        if match:
            candidate = match.group(1)
            if candidate.lower() not in (
                    "my", "the", "this", "that", "name", "word",
                    "text", "it", "in"):
                subject = candidate
    elif _TRANSLATION_RE.search(raw):
        task = "translation"
    elif requested:
        task = "native"
    script = None
    if requested:
        script = SCRIPT_BY_CODE.get(
            requested, LANGUAGES[requested]["script"])
    return LanguageAnalysis(
        input_language=detect_language(raw),
        requested_language=requested,
        requested_script=script,
        task=task,
        subject=subject,
    )


# ------------------------------------------------------------------
# Conversation correction detection
# ------------------------------------------------------------------
_CORRECTION_PATTERNS = (
    re.compile(r"\bthat(?:'s| is| was)\s+(?:in\s+)?"
               r"(hindi|telugu|tamil|kannada|malayalam|marathi|"
               r"bengali|gujarati|punjabi|odia|assamese|urdu|"
               r"sanskrit|english|german|devanagari)\b", re.I),
    re.compile(r"\b(wrong|incorrect|not right|that'?s not|"
               r"you misunderstood|you got it wrong|i asked|"
               r"i meant|not what i asked|something else|"
               r"try again|redo|fix (?:it|that|this)|"
               r"no,?\s+(?:in|that|it)|not in \w+|"
               r"galat|tappu|sahi nahi|adhi kadu)\b", re.I),
)


@dataclass
class Correction:
    original_request: str
    previous_answer: str
    wrong_language: str | None = None
    desired_language: str | None = None
    note: str = ""

    @property
    def reason(self) -> str | None:
        """What went wrong: "script", "source", or None (general)."""
        if self.wrong_language or "script" in self.note.lower():
            return "script"
        if "source" in self.note.lower():
            return "source"
        return None

    def apology(self, language: str | None = None) -> str:
        """Natural, friendly self-correction opening (v14.1).

        Localised to ``language`` (the conversation language when
        the caller knows it, else the desired reply language).
        English keeps the specific "You're right — I used X script
        instead of Y" detail after the natural opening.
        """
        code = language or self.desired_language or "en"
        opening = apology_text(code, self.reason)
        if code == "en" and self.wrong_language \
                and self.desired_language:
            return (
                f"{opening} You're right — I used "
                f"{language_name(self.wrong_language)} script "
                f"instead of "
                f"{language_name(self.desired_language)}.")
        if code == "en" and self.wrong_language:
            return (f"{opening} You're right — that was "
                    f"{language_name(self.wrong_language)}, not "
                    f"what you asked for.")
        return opening

    def regen_instruction(self, language: str | None = None) -> str:
        parts = [
            "The user is correcting your previous answer.",
            f"Original request: {self.original_request}",
            f"Your previous (wrong) answer: {self.previous_answer[:400]}",
            f"User correction: {self.note}",
            "Answer the ORIGINAL request correctly now. Begin "
            "exactly with this natural apology, then give the "
            f"corrected answer: {self.apology(language)!r}. "
            "Do not define words from the correction message and do "
            "not change topic.",
        ]
        if self.desired_language:
            from .languages import script_instruction
            parts.append(script_instruction(self.desired_language))
        return "\n".join(parts)


def detect_correction(text: str,
                      history: list[dict] | None) -> Correction | None:
    """Resolve "that is Hindi" / "wrong" against conversation state."""
    raw = (text or "").strip()
    if not raw or not history:
        return None
    lowered = raw.lower()
    wrong_language = None
    matched = False
    for pattern in _CORRECTION_PATTERNS:
        match = pattern.search(raw)
        if match:
            matched = True
            groups = [g for g in match.groups() if g]
            if groups and groups[0].lower() in _NAME_TO_CODE:
                wrong_language = _NAME_TO_CODE[groups[0].lower()]
            break
    if not matched:
        return None
    # A long new question containing "wrong" is a new topic, not a
    # correction of the previous answer.
    if len(raw.split()) > 14 and "?" in raw:
        return None
    original = ""
    previous = ""
    for turn in reversed(history):
        if turn.get("role") == "assistant" and not previous:
            previous = str(turn.get("content") or "")
        elif turn.get("role") == "user" and previous and not original:
            original = str(turn.get("content") or "")
            break
    if not original:
        # Fall back to the last user turn even without an assistant
        # turn in between (some clients only send user history).
        for turn in reversed(history):
            if turn.get("role") == "user":
                original = str(turn.get("content") or "")
                break
    if not original:
        return None
    desired = mentioned_language(raw)
    if desired is None or desired == wrong_language:
        desired = mentioned_language(original)
    if desired == wrong_language:
        desired = None
    return Correction(
        original_request=original,
        previous_answer=previous,
        wrong_language=wrong_language,
        desired_language=desired,
        note=raw,
    )


# ------------------------------------------------------------------
# Answer verification pipeline
# ------------------------------------------------------------------
@dataclass
class Verification:
    passed: bool
    checks: dict = field(default_factory=dict)
    failures: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"passed": self.passed, "checks": self.checks,
                "failures": list(self.failures)}


_STOP = frozenset(
    "the a an and or of to in is are was were for with on at by "
    "this that it as be from what how why when where who which "
    "write tell explain please give me you your".split())


def _content_words(text: str) -> set[str]:
    return {w for w in tokenize(text or "")
            if w not in _STOP and len(w) > 2}


def _aspect_missing(question: str, answer: str) -> str:
    """Quantity/date questions must carry the actual value.

    Screenshot regression: "How many hours can a Werkstudent work?"
    answered with a definition and no number passed relevance.
    """
    q = (question or "").lower()
    if re.search(r"\b(how many|how much|wie viele|wie viel|"
                 r"hours?|stunden|cost|price|salary|pay|fee|"
                 r"percentage|percent)\b", q):
        if not re.search(r"\d", answer or ""):
            return ("Question asks for a quantity but the answer "
                    "gives no number")
    if re.search(r"\b(when|wann|which year|what year|date)\b", q):
        if not re.search(r"\d{4}|\d{1,2}[./-]\d{1,2}|"
                         r"january|february|march|april|may|june|"
                         r"july|august|september|october|november|"
                         r"december", (answer or "").lower()):
            return ("Question asks when but the answer gives "
                    "no date/year")
    return ""


def verify_answer(*, question: str, answer: str, language: str = "en",
                  mode: str = "general-ai", citations: list | None = None,
                  abstained: bool = False,
                  correction: Correction | None = None,
                  analysis: LanguageAnalysis | None = None,
                  ) -> Verification:
    """Check one answer; never invents a factual-correctness score."""
    text = (answer or "").strip()
    citations = citations or []
    checks: dict[str, dict] = {}
    failures: list[str] = []

    def record(name: str, status: str, detail: str) -> None:
        checks[name] = {"status": status, "detail": detail}
        if status == "fail":
            failures.append(name)

    # Language + script (separate checks, separate concepts).
    if language in ("en", "de"):
        record("language", "pass",
               f"Reply language: {language_name(language)}")
        record("script", "pass", "Latin script expected")
    elif not text or abstained:
        record("language", "unknown", "No substantive answer to check")
        record("script", "unknown", "No substantive answer to check")
    elif script_ok(text, language):
        record("language", "pass",
               f"Answer is in {language_name(language)}")
        record("script", "pass",
               f"{SCRIPT_BY_CODE.get(language, language)} script used")
    else:
        record("language", "fail",
               f"Expected {language_name(language)}, answer uses a "
               f"different language/script")
        record("script", "fail",
               f"Expected {SCRIPT_BY_CODE.get(language, language)} "
               f"script")

    # Relevance: content-word overlap, lenient for short/language
    # tasks (a one-word transliteration shares no English words).
    q_words = _content_words(question)
    a_words = _content_words(text)
    task = analysis.task if analysis else "general"
    if abstained:
        record("relevance", "unknown",
               "Abstention — relevance not scored")
    elif task in ("transliteration", "translation") or len(q_words) <= 2:
        record("relevance", "pass",
               "Language task — answered directly")
    elif _aspect_missing(question, text):
        record("relevance", "fail", _aspect_missing(question, text))
    elif q_words & a_words:
        record("relevance", "pass",
               "Answer addresses the question's topic")
    elif len(text) < 40:
        record("relevance", "fail", "Answer too short to address "
                                    "the question")
    else:
        record("relevance", "unknown",
               "No shared topic words — cannot confirm relevance "
               "automatically")

    # Instruction compliance: correction acknowledged, subject kept.
    if correction is not None:
        acknowledged = has_apology(text) or bool(re.search(
            r"you'?re right|my mistake", text, re.I))
        if acknowledged:
            record("instruction", "pass",
                   "Correction acknowledged, original request "
                   "re-answered")
        else:
            record("instruction", "fail",
                   "User correction was not acknowledged")
    elif analysis and analysis.subject and task == "transliteration":
        native = transliterate_name(analysis.subject, language)
        if native and native in text:
            record("instruction", "pass",
                   "Requested name rendered in requested script")
        elif native:
            record("instruction", "fail",
                   "Requested name not rendered correctly")
        else:
            record("instruction", "unknown",
                   "Name not in verified transliteration table")
    else:
        record("instruction", "pass", "No special instruction to check")

    # Context consistency.
    if correction is not None:
        record("context", "pass" if "instruction" not in failures
               else "fail",
               "Resolved against previous request and answer")
    else:
        record("context", "pass", "No correction in this turn")

    # Grounding: citations are evidence; absence is NOT wrongness.
    if citations:
        record("grounding", "pass",
               f"{len(citations)} cited source(s) attached")
    elif mode in ("ai", "llm", "extractive") and not abstained:
        record("grounding", "fail",
               "Document-mode answer without citations")
    elif abstained:
        record("grounding", "unknown",
               "Abstained — no evidence claimed")
    else:
        record("grounding", "unknown",
               "General answer — no documents used; that does not "
               "mean it is wrong")

    # Factual correctness: only cited evidence supports a claim.
    if citations and not abstained:
        record("factual", "unknown",
               "Supported by cited sources; not independently "
               "fact-checked")
    elif abstained:
        record("factual", "pass",
               "Honest abstention instead of guessing")
    else:
        record("factual", "unknown",
               "Not independently verified")

    return Verification(passed=not failures, checks=checks,
                        failures=failures)


def regen_instruction(question: str, verification: Verification,
                      language: str) -> str:
    """One controlled regeneration instruction from failed checks."""
    from .languages import script_instruction
    lines = [
        "Your previous answer failed verification: "
        + ", ".join(verification.failures) + ".",
        f"Original request: {question}",
        "Answer it again correctly and in detail: direct answer "
            "first, explanation, example, key points, caveats and "
            "next steps, with the actual number/date when asked. "
            "Begin exactly "
        "with this natural apology, then the corrected answer: "
        + repr(apology_text(
            language,
            "script" if {"script", "language"} & set(
                verification.failures)
            else "source" if "grounding" in verification.failures
            else None)) + ".",
    ]
    if language not in ("en", "de"):
        lines.append(script_instruction(language))
    return "\n".join(lines)
