"""Shared quality filter for teacher/student answers (stdlib only).
Used inside the Kaggle teacher notebook and by merge_teacher.py."""
import re, unicodedata

SCRIPT_RANGES = {
    "Deva": (0x0900, 0x097F), "Beng": (0x0980, 0x09FF), "Guru": (0x0A00, 0x0A7F),
    "Gujr": (0x0A80, 0x0AFF), "Orya": (0x0B00, 0x0B7F), "Taml": (0x0B80, 0x0BFF),
    "Telu": (0x0C00, 0x0C7F), "Knda": (0x0C80, 0x0CFF), "Mlym": (0x0D00, 0x0D7F),
    "Arab": (0x0600, 0x06FF),
}
LANG_SCRIPT = {"hi": "Deva", "mr": "Deva", "ne": "Deva", "bn": "Beng", "as": "Beng", "pa": "Guru",
               "gu": "Gujr", "or": "Orya", "ta": "Taml", "te": "Telu", "kn": "Knda", "ml": "Mlym",
               "ur": "Arab", "en": "Latn", "de": "Latn"}
LANG_NAME = {"hi": "Hindi", "mr": "Marathi", "bn": "Bengali", "as": "Assamese", "pa": "Punjabi",
             "gu": "Gujarati", "or": "Odia", "ta": "Tamil", "te": "Telugu", "kn": "Kannada",
             "ml": "Malayalam", "ur": "Urdu", "en": "English", "de": "German"}

def expected_script(lang):
    if lang.endswith("-Latn"):
        return "Latn"
    return LANG_SCRIPT.get(lang.split("-")[0], "Latn")

def script_counts(text):
    c = {"Latn": 0, "CJK": 0, "other": 0}
    for ch in text:
        if not ch.isalpha():
            continue
        o = ord(ch)
        if o < 0x250:
            c["Latn"] += 1; continue
        if 0x3040 <= o <= 0x9FFF or 0xAC00 <= o <= 0xD7AF:
            c["CJK"] += 1; continue
        for s, (a, b) in SCRIPT_RANGES.items():
            if a <= o <= b:
                c[s] = c.get(s, 0) + 1; break
        else:
            if 0xFB50 <= o <= 0xFEFF:
                c["Arab"] = c.get("Arab", 0) + 1
            else:
                c["other"] += 1
    return c

EN_STOP = set("the a an is are was were of to and in on for with that this it be as by or from at not you your can will".split())
DE_STOP = set("der die das und ist nicht ein eine zu mit von den dem für auf ich sie es sind wird".split())

REFUSAL = re.compile(r"(i(?:'m| am) sorry,? but i (?:can(?:'|no)t|am unable)|i can(?:'|no)t (?:help|assist) with|as an ai(?: language)? model|i(?:'m| am) not able to (?:help|provide))", re.I)
LEAK = re.compile(r"(<think>|</think>|\[INST\]|\[/INST\]|\[SYSTEM_PROMPT\]|<\|im_start\|>|<\|im_end\|>|</s>|\bQwen\b|Alibaba|\bSarvam\b|OpenAI|ChatGPT|Mistral AI|knowledge cutoff|as of my last (?:update|training))", re.I)

def repetition_ratio(text):
    w = text.split()
    if len(w) < 30:
        return 1.0
    grams = [tuple(w[i:i + 4]) for i in range(len(w) - 3)]
    return len(set(grams)) / max(1, len(grams))

def check(answer, lang, expect_abstain=False, finish_reason="stop", min_chars=12, max_chars=4500):
    """Return (ok, reason)."""
    a = (answer or "").strip()
    if finish_reason not in (None, "stop"):
        return False, "truncated"
    if len(a) < min_chars:
        return False, "too_short"
    if len(a) > max_chars:
        return False, "too_long"
    if LEAK.search(a):
        return False, "leak_marker"
    if not expect_abstain and REFUSAL.search(a):
        return False, "refusal"
    if repetition_ratio(a) < 0.55:
        return False, "repetitive"
    c = script_counts(a)
    letters = sum(c.values()) or 1
    if c["CJK"] / letters > 0.002:
        return False, "cjk_leak"
    exp = expected_script(lang)
    share = c.get(exp, 0) / letters
    if exp == "Latn":
        if share < 0.93:
            return False, "wrong_script"
        words = re.findall(r"[a-zA-Zäöüß']+", a.lower())
        n = max(1, len(words))
        en = sum(w in EN_STOP for w in words) / n
        de = sum(w in DE_STOP for w in words) / n
        base = lang.split("-")[0]
        if lang == "en" and de > en and de > 0.08:
            return False, "wrong_language"
        if lang == "de" and en > de and en > 0.08:
            return False, "wrong_language"
        if lang.endswith("-Latn") and base not in ("en", "de") and en > 0.30:
            return False, "english_not_romanized"
    else:
        if share < 0.60:
            return False, "wrong_script"
        others = sum(v for k, v in c.items() if k not in (exp, "Latn"))
        if others / letters > 0.03:
            return False, "mixed_indic_script"
    return True, "ok"

def norm_text(s):
    s = unicodedata.normalize("NFKC", s or "").lower()
    s = re.sub(r"[^\w\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()
