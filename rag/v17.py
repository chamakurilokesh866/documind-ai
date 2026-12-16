"""v17 helpers: language directives, script checks, localized follow-ups.

* strip_language_directives removes "in English", "answer in Hindi",
  "telugu lo cheppu", "తెలుగులో" ... from an image prompt so a language
  request is never drawn as the picture subject.
* is_language_directive is True for messages that only ask to switch
  language ("In English", "hindi mein batao").
* history_language finds the language the user last switched to, so
  later turns keep it.
* target_script_share / script_strict_ok measure English leakage in
  Indic answers; enforce_language rewrites a leaky answer once through
  the configured server AI.
* localized_suggestions builds topic-aware follow-up chips in the
  reply language from the question and the answer.
"""
from __future__ import annotations

import re

from .languages import (
    _ALIAS_PATTERN, _FUSED_FORMS, _REQUEST_VERBS, language_name,
    mentioned_language,
)

_LOC = (r"(?:లో|में|मे|இல்|ದಲ್ಲಿ|ಯಲ್ಲಿ|യിൽ|ത്തിൽ|मध्ये|त|তে|য়|ায়|માં|ਵਿੱਚ|ରେ|میں)")
_TRANSLIT_LOC = r"(?:lo|lone|mein|mai|me|main|il|alli|madhe|vich|ma)"
_NB = r"(?<![A-Za-z])"

_STRIP_PATTERNS = [
    re.compile(
        r"(?:[,;:\-]\s*)?(?:\band\s+)?(?:\bplease\s+)?"
        r"(?:\b(?:" + _REQUEST_VERBS + r"|switch|change)\b[^.?!,\n]{0,25}?)?"
        r"\b(?:in|into|to)\s+(?:the\s+)?(?:simple\s+|easy\s+|plain\s+)?"
        + _NB + r"(?:" + _ALIAS_PATTERN + r")"
        r"(?:\s*" + _LOC + r")?"
        r"(?:\s+(?:language|please|only|now|script)\b)*",
        re.IGNORECASE),
    re.compile(
        _NB + r"(?:" + _ALIAS_PATTERN + r")\s+" + _TRANSLIT_LOC +
        r"\b(?:\s+(?:" + _REQUEST_VERBS + r")\b)?", re.IGNORECASE),
    re.compile(
        _NB + r"(?:" + _ALIAS_PATTERN + r")\s*" + _LOC +
        r"(?:\s+(?:" + _REQUEST_VERBS + r")\b)?", re.IGNORECASE),
    re.compile(r"\b(?:" + "|".join(
        re.escape(f) for f in sorted(_FUSED_FORMS, key=len, reverse=True))
        + r")\b(?:\s+(?:" + _REQUEST_VERBS + r")\b)?", re.IGNORECASE),
    re.compile(r"\blanguage\s*[:=]\s*(?:" + _ALIAS_PATTERN + r")\b",
               re.IGNORECASE),
    re.compile(_NB + r"(?:" + _ALIAS_PATTERN + r")\s+language\b",
               re.IGNORECASE),
]
_FILLER = {
    "please", "pls", "plz", "now", "ok", "okay", "the", "it", "this",
    "that", "answer", "reply", "respond", "only", "from", "on", "onwards",
    "language", "switch", "change", "to", "in", "and", "me", "give",
    "write", "speak", "talk", "say", "tell", "can", "you", "could",
    "would", "kindly", "same", "again", "then", "just", "all", "chat",
    "continue", "use", "always", "hereafter", "ab", "se", "ika", "nundi",
    "cheppu", "cheppandi", "batao", "bolo", "matladu", "matladandi",
    "do", "be", "lo", "mein", "yes", "with", "your", "answers", "replies",
}


def strip_language_directives(text: str) -> str:
    """text without any language-switch phrase (image prompts)."""
    out = text or ""
    for pattern in _STRIP_PATTERNS:
        out = pattern.sub(" ", out)
    out = re.sub(r"\s+", " ", out)
    out = re.sub(r"\s+([,.!?।])", r"\1", out)
    return out.strip(" ,;:-.!?।…")


_ONLY_LANG = re.compile(
    r"(?:" + "|".join(re.escape(f) for f in sorted(
        _FUSED_FORMS, key=len, reverse=True)) + r"|" + _ALIAS_PATTERN +
    r")(?:\s*" + _LOC + r")?", re.IGNORECASE)


def is_language_directive(text: str) -> bool:
    """True when text only asks to change the reply language."""
    raw = (text or "").strip()
    if not raw or len(raw) > 80 or not mentioned_language(raw):
        return False
    rest = _ONLY_LANG.sub(" ", raw.lower())
    words = [w for w in re.findall(r"[^\s,.!?।]+", rest)
             if w not in _FILLER]
    return not words


_ONE_OFF = re.compile(
    r"translat|transliterat|\bspell\b|how (?:do|to) (?:you )?(?:say|write)"
    r"|meaning|\bscript\b|అనువ|अनुवाद", re.IGNORECASE)


def language_switch(text: str) -> str | None:
    """Language the user asked to switch to (persists), else None."""
    raw = (text or "").strip()
    code = mentioned_language(raw)
    if not code or _ONE_OFF.search(raw):
        return None
    return code


def history_language(history, max_turns: int = 12) -> str | None:
    """Latest explicit language switch among recent user turns."""
    turns = [t for t in (history or []) if isinstance(t, dict)]
    for turn in reversed(turns[-max_turns:]):
        if turn.get("role") != "user":
            continue
        code = language_switch(str(turn.get("content") or ""))
        if code:
            return code
    return None


_SCRIPT_RANGES = {
    "Devanagari": (0x0900, 0x097F), "Bengali": (0x0980, 0x09FF),
    "Gurmukhi": (0x0A00, 0x0A7F), "Gujarati": (0x0A80, 0x0AFF),
    "Odia": (0x0B00, 0x0B7F), "Tamil": (0x0B80, 0x0BFF),
    "Telugu": (0x0C00, 0x0C7F), "Kannada": (0x0C80, 0x0CFF),
    "Malayalam": (0x0D00, 0x0D7F), "Arabic": (0x0600, 0x06FF),
}
_CODE_SCRIPT = {
    "hi": "Devanagari", "mr": "Devanagari", "sa": "Devanagari",
    "bn": "Bengali", "as": "Bengali", "pa": "Gurmukhi",
    "gu": "Gujarati", "or": "Odia", "ta": "Tamil", "te": "Telugu",
    "kn": "Kannada", "ml": "Malayalam", "ur": "Arabic",
}


def _clean_for_script(text: str) -> str:
    text = re.sub(r"```.*?```", " ", text or "", flags=re.S)
    text = re.sub(r"`[^`\n]*`", " ", text)
    text = re.sub(r"https?://\S+", " ", text)
    text = re.sub(r"\[\d{1,2}\]", " ", text)
    text = re.sub(r"\n\nSources:.*$", " ", text, flags=re.S)
    return text


def target_script_share(text: str, code: str) -> float | None:
    """Share of target-script letters among target+Latin letters."""
    script = _CODE_SCRIPT.get(code)
    if not script:
        return None
    lo, hi = _SCRIPT_RANGES[script]
    body = _clean_for_script(text)
    target = sum(1 for ch in body if lo <= ord(ch) <= hi)
    latin = sum(1 for ch in body if ("a" <= ch <= "z") or ("A" <= ch <= "Z"))
    if target + latin < 60:
        return None
    return target / (target + latin)


def script_strict_ok(text: str, code: str, threshold: float = 0.6) -> bool:
    share = target_script_share(text, code)
    return share is None or share >= threshold


def strict_instruction(code: str) -> str:
    name = language_name(code)
    return (f"Write the whole answer in {name} ({_CODE_SCRIPT.get(code, name)} "
            f"script). Do not write English sentences or English headings. "
            f"Keep only unavoidable technical terms, names, numbers, code "
            f"and URLs in English.")


def enforce_language(config, text: str, code: str, *, timeout: float = 25.0) -> str:
    """Rewrite text into code once when it leaks English."""
    if not text or config is None or script_strict_ok(text, code):
        return text
    try:
        from .answer import call_ai
        fixed = call_ai(config, [
            {"role": "system", "content": (
                "You rewrite answers into another language. "
                + strict_instruction(code) +
                " Keep the meaning, markdown formatting, citation markers "
                "like [1], code blocks and links exactly. Output only the "
                "rewritten answer.")},
            {"role": "user", "content": text[:6000]},
        ], timeout=timeout)
    except Exception:
        return text
    fixed = (fixed or "").strip()
    if not fixed:
        return text
    old = target_script_share(text, code) or 0.0
    new = target_script_share(fixed, code)
    if new is not None and new > old:
        return fixed
    return text


_LOCAL_TEMPLATES = {
    "te": ("{t} గురించి మరింత వివరంగా చెప్పండి", "{t} కి ఒక సులభమైన ఉదాహరణ ఇవ్వండి",
           "{t} ముఖ్యాంశాలను క్లుప్తంగా చెప్పండి", "{t} అంటే ఏమిటి?"),
    "hi": ("{t} के बारे में और विस्तार से बताइए", "{t} का एक आसान उदाहरण दीजिए",
           "{t} के मुख्य बिंदु संक्षेप में बताइए", "{t} क्या है?"),
    "ta": ("{t} பற்றி மேலும் விரிவாகச் சொல்லுங்கள்", "{t} க்கு ஒரு எளிய உதாரணம் தாருங்கள்",
           "{t} முக்கிய அம்சங்களைச் சுருக்கமாகச் சொல்லுங்கள்", "{t} என்றால் என்ன?"),
    "kn": ("{t} ಬಗ್ಗೆ ಇನ್ನಷ್ಟು ವಿವರವಾಗಿ ಹೇಳಿ", "{t} ಗೆ ಒಂದು ಸರಳ ಉದಾಹರಣೆ ಕೊಡಿ",
           "{t} ಮುಖ್ಯ ಅಂಶಗಳನ್ನು ಸಂಕ್ಷಿಪ್ತವಾಗಿ ಹೇಳಿ", "{t} ಎಂದರೇನು?"),
    "ml": ("{t} കുറിച്ച് കൂടുതൽ വിശദമായി പറയൂ", "{t} ന് ഒരു ലളിതമായ ഉദാഹരണം തരൂ",
           "{t} പ്രധാന കാര്യങ്ങൾ ചുരുക്കി പറയൂ", "{t} എന്നാൽ എന്താണ്?"),
    "mr": ("{t} बद्दल अधिक सविस्तर सांगा", "{t} चे एक सोपे उदाहरण द्या",
           "{t} चे मुख्य मुद्दे थोडक्यात सांगा", "{t} म्हणजे काय?"),
    "bn": ("{t} সম্পর্কে আরও বিস্তারিত বলুন", "{t}-এর একটি সহজ উদাহরণ দিন",
           "{t}-এর মূল বিষয়গুলো সংক্ষেপে বলুন", "{t} কী?"),
    "gu": ("{t} વિશે વધુ વિગતે કહો", "{t} નું એક સરળ ઉદાહરણ આપો",
           "{t} ના મુખ્ય મુદ્દા ટૂંકમાં કહો", "{t} શું છે?"),
    "pa": ("{t} ਬਾਰੇ ਹੋਰ ਵਿਸਥਾਰ ਨਾਲ ਦੱਸੋ", "{t} ਦੀ ਇੱਕ ਆਸਾਨ ਉਦਾਹਰਣ ਦਿਓ",
           "{t} ਦੇ ਮੁੱਖ ਨੁਕਤੇ ਸੰਖੇਪ ਵਿੱਚ ਦੱਸੋ", "{t} ਕੀ ਹੈ?"),
}
_Q_WORDS = re.compile(
    r"(గురించి|అంటే|ఏమిటి|ఎలా|ఎందుకు|చెప్పండి|చెప్పు|వివరించండి|సరళంగా|సులభంగా|"
    r"के|बारे|में|क्या|कैसे|क्यों|बताइए|बताओ|है|हैं|का|की|पற்றி|பற்றி|என்ன|எப்படி|"
    r"சொல்லுங்கள்|ಬಗ್ಗೆ|ಏನು|ಹೇಗೆ|ಹೇಳಿ|കുറിച്ച്|എന്ത്|എങ്ങനെ|बद्दल|काय|कसे|सांगा|"
    r"সম্পর্কে|কী|কেন|কীভাবে|বলুন|વિશે|શું|કેવી|રીતે|ਬਾਰੇ|ਕੀ|ਕਿਵੇਂ|ਦੱਸੋ|"
    r"simple|simply|explain|what|is|are|how|why|the|a|an|of|in|about|tell|me|please)",
    re.IGNORECASE)


def _answer_terms(answer: str) -> list[str]:
    terms = re.findall(r"\*\*([^*\n]{3,40})\*\*", answer or "")
    terms += re.findall(r"(?m)^#{1,4}\s+(.{3,40})$", answer or "")
    out: list[str] = []
    for term in terms:
        term = term.strip(" :.-")
        if term and term not in out:
            out.append(term)
    return out


def question_topic(question: str) -> str:
    text = strip_language_directives(question)
    text = re.sub(r"[?!.।,:;\"'“”]", " ", text)
    words = [w for w in text.split() if not _Q_WORDS.fullmatch(w)]
    return " ".join(words[:5]).strip()


def localized_suggestions(question: str, answer: str, language: str) -> list[str] | None:
    """Topic-aware follow-ups in an Indian language (None if unknown)."""
    templates = _LOCAL_TEMPLATES.get(language)
    if not templates:
        return None
    topic = question_topic(question)
    if not topic or len(topic) > 60:
        return None
    out = [templates[0].format(t=topic), templates[1].format(t=topic),
           templates[2].format(t=topic)]
    for term in _answer_terms(answer):
        if term.lower() != topic.lower():
            out.append(templates[3].format(t=term))
            break
    return out[:4]
