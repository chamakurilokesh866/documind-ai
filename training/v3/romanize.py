#!/usr/bin/env python3
"""Casual (chat-style) romanizer for Indic scripts, built on indic-transliteration (MIT).

Pipeline: native-script word -> ISO 15919 (indic_transliteration.sanscript) -> syllable units ->
language rules (Hindi schwa deletion, Bengali o-vowel, Tamil voicing, Malayalam chillu/nj) ->
plain ASCII the way people actually type on WhatsApp ("meeru ela unnaru", "aap kaise hain").
"""
import re, unicodedata
from indic_transliteration import sanscript
from indic_transliteration.sanscript import transliterate

SCRIPTS = {  # lang -> (sanscript scheme, unicode block)
    "hi": (sanscript.DEVANAGARI, (0x0900, 0x097F)), "mr": (sanscript.DEVANAGARI, (0x0900, 0x097F)),
    "te": (sanscript.TELUGU, (0x0C00, 0x0C7F)), "ta": (sanscript.TAMIL, (0x0B80, 0x0BFF)),
    "kn": (sanscript.KANNADA, (0x0C80, 0x0CFF)), "ml": (sanscript.MALAYALAM, (0x0D00, 0x0D7F)),
    "bn": (sanscript.BENGALI, (0x0980, 0x09FF)), "gu": (sanscript.GUJARATI, (0x0A80, 0x0AFF)),
}
LATN_TAG = {"hi": "hi-Latn", "te": "te-Latn", "ta": "ta-Latn", "kn": "kn-Latn", "ml": "ml-Latn",
            "mr": "mr-Latn", "bn": "bn-Latn", "gu": "gu-Latn"}
NAME = {"hi-Latn": "Hinglish", "te-Latn": "Tenglish", "ta-Latn": "Tanglish", "kn-Latn": "Kanglish",
        "ml-Latn": "Manglish", "mr-Latn": "romanized Marathi", "bn-Latn": "romanized Bengali",
        "gu-Latn": "romanized Gujarati"}
DRAVIDIAN = {"te", "ta", "kn", "ml"}
SCHWA_FINAL = {"hi", "mr", "gu", "bn"}
ML_CHILLU = {"\u0D7A": "\u0D23\u0D4D", "\u0D7B": "\u0D28\u0D4D", "\u0D7C": "\u0D30\u0D4D",
             "\u0D7D": "\u0D32\u0D4D", "\u0D7E": "\u0D33\u0D4D", "\u0D7F": "\u0D15\u0D4D"}
VOWELS = ["r\u0325\u0304", "r\u0325", "l\u0325", "ai", "au", "\u0101", "\u012b", "\u016b", "\u0113", "\u014d",
          "a", "i", "u", "e", "o"]
CODAS = ["m\u0310", "\u1e41", "\u1e25"]
ASP = set("kgcjtdpb\u1e6d\u1e0d\u1e5b")
TOK = re.compile("|".join(map(re.escape, CODAS + VOWELS)) + r"|[^\W\d_]h?|.", re.S)

def _units(w):
    units, cl = [], []
    for t in TOK.findall(w):
        if t in VOWELS:
            units.append({"C": cl, "V": t, "K": []}); cl = []
        elif t in CODAS:
            (units[-1]["K"] if units else cl).append(t)
        else:
            if len(t) == 2 and t[1] == "h" and t[0] not in ASP:  # "sh" etc. are 2 consonants
                cl += [t[0], "h"]
            else:
                cl.append(t)
    if cl:
        units.append({"C": cl, "V": None, "K": []})
    return units

def _schwa(units, lang):
    n = len(units)
    if lang in SCHWA_FINAL and n > 1:
        u = units[-1]
        if u["V"] == "a" and len(u["C"]) == 1 and not u["K"]:
            u["V"] = ""
    if lang in ("hi", "mr", "gu", "bn"):
        i = n - 2
        while i >= 1:
            u, nx, pv = units[i], units[i + 1], units[i - 1]
            if (u["V"] == "a" and len(u["C"]) == 1 and not u["K"] and len(nx["C"]) == 1 and nx["V"]
                    and pv["V"] and not pv["K"]):
                u["V"] = ""; i -= 2
            else:
                i -= 1
    if lang == "bn":
        for u in units:
            if u["V"] == "a" and u["C"]:
                u["V"] = "o"
    return units

CONS = {"c": "ch", "ch": "chh", "\u1e6d": "t", "\u1e6dh": "th", "\u1e0d": "d", "\u1e0dh": "dh", "\u1e47": "n",
        "\u1e45": "n", "\u00f1": "n", "\u015b": "sh", "\u1e63": "sh", "\u1e37": "l", "\u1e3b": "zh", "\u1e5f": "r",
        "\u1e49": "n", "\u1e5b": "r", "\u1e5bh": "rh", "\u1e8f": "y", "\u1e33": "k", "\u0121": "g", "\u1e35": "k"}

def _render(units, lang):
    nv = sum(1 for u in units if u["V"])
    out = []
    for idx, u in enumerate(units):
        last = idx == len(units) - 1
        for c in u["C"]:
            out.append(CONS.get(c, c))
        v = u["V"] or ""
        final_v = last and not u["K"]
        if len(units) == 1 and v in ("\u012b", "\u016b") and not u["C"]: v = "ee" if v == "\u012b" else "oo"
        elif v == "\u0101": v = "a" if (final_v or len(units) > 2 or lang == "bn") else "aa"
        elif v == "\u012b": v = "i" if final_v or (last and u["K"] and lang not in DRAVIDIAN) else "ee"
        elif v == "\u016b": v = "u" if final_v else "oo"
        elif v in ("\u0113", "e"): v = "e"
        elif v in ("\u014d", "o"): v = "o"
        elif v.startswith("r\u0325"): v = "u" if lang in DRAVIDIAN else "i"
        elif v == "l\u0325": v = "lu"
        out.append(v)
        for k in u["K"]:
            if k == "\u1e25": out.append("" if last else "h")
            elif k == "m\u0310": out.append("n")
            elif lang == "gu" and last: out.append("")
            elif lang == "bn": out.append("ng")
            else:
                nxt = units[idx + 1]["C"][0] if idx + 1 < len(units) and units[idx + 1]["C"] else ""
                out.append("m" if (nxt in ("p", "b", "m", "ph", "bh") or (last and lang in DRAVIDIAN)) else "n")
    return "".join(out)

def _tamil(iso):
    V = "[a\u0101i\u012bu\u016be\u0113o\u014d]"
    s = iso.replace("\u1e5f\u1e5f", "TR").replace("\u1e49\u1e5f", "NDR").replace("\u00f1c", "NJ")
    s = s.replace("\u1e47\u1e6d", "ND").replace("nt", "NDH").replace("mp", "MB").replace("\u1e45k", "NG")
    s = re.sub("(?<=" + V + ")k(?=" + V + ")", "G", s)
    s = re.sub("(?<=" + V + ")c(?=" + V + ")", "S", s)
    s = re.sub("^c", "S", s)
    s = re.sub("(?<=" + V + ")\u1e6d(?=" + V + ")", "D", s)
    s = re.sub("(?<=" + V + ")t(?=" + V + ")", "DH", s)
    s = s.replace("cc", "CH")
    return s

TAMIL_BACK = [("TH", "th"), ("TR", "tr"), ("NDR", "ndr"), ("NJ", "nj"), ("NDH", "ndh"), ("ND", "nd"), ("MB", "mb"), ("NG", "ng"),
              ("G", "g"), ("S", "s"), ("DH", "dh"), ("D", "d"), ("CH", "ch")]

def romanize_word(w, lang):
    scheme = SCRIPTS[lang][0]
    ml_u = lang == "ml" and w.endswith("\u0d4d")
    if lang == "ml":
        w = "".join(ML_CHILLU.get(ch, ch) for ch in w)
    iso = unicodedata.normalize("NFC", transliterate(w, scheme, sanscript.ISO))
    iso = iso.replace(":", "")
    if lang == "ta":
        iso = _tamil(iso)
    if lang == "ml":
        iso = re.sub("^\u00f1", "nj", iso).replace("\u1e5f\u1e5f", "tt").replace("\u1e45\u1e45", "NG")
        iso = iso.replace("\u1e47\u1e6d", "ND")
        iso = re.sub("(?<![tT])t(?![th])", "TH", iso)
    if lang == "hi":
        iso = iso.replace("j\u00f1", "gy")
    if lang in ("te", "kn"):
        iso = iso.replace("j\u00f1", "gn")
    if lang == "bn":
        iso = re.sub("^y", "j", iso)
    iso = iso.replace("k\u1e63", "KSH")
    # protect placeholders from the unit parser by lowering after
    units = _schwa(_units(iso), lang)
    s = _render(units, lang)
    for a, b in [("KSH", "ksh")] + TAMIL_BACK:
        s = s.replace(a.lower() if False else a, b)
    if lang == "hi":
        s = re.sub("chh$", "ch", s)
    if lang == "bn":
        s = s.replace("chh", "ch")
    if ml_u:
        s += "u"
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return s

DIGITS = {}
for base in (0x0966, 0x09E6, 0x0AE6, 0x0BE6, 0x0C66, 0x0CE6, 0x0D66):
    for d in range(10):
        DIGITS[chr(base + d)] = str(d)
PUNCT = {"\u0964": ".", "\u0965": ".", "\u2019": "'", "\u2018": "'", "\u201c": '"', "\u201d": '"',
         "\u2013": "-", "\u2014": " - ", "\u2026": "...", "\u200c": "", "\u200d": "", "\u00a0": " "}

HI_FIX = {"men": "mein", "karen": "karein", "hain": "hain", "nahin": "nahi", "yah": "yeh", "vah": "woh",
          "kyon": "kyun", "ek": "ek"}

def romanize(text, lang):
    lo, hi = SCRIPTS[lang][1]
    text = "".join(PUNCT.get(ch, ch) for ch in text)
    rx = re.compile("[\u0900-\u0D7F\u0D7A-\u0D7F]+")
    def rep(m):
        w = m.group(0)
        if not any(lo <= ord(ch) <= hi for ch in w):
            return w
        w = "".join(DIGITS.get(ch, ch) for ch in w)
        parts = re.split(r"([0-9]+)", w)
        return "".join(p if p.isdigit() or not p else romanize_word(p, lang) for p in parts)
    s = rx.sub(rep, text)
    if lang == "hi":
        s = re.sub(r"\b[a-z]+\b", lambda m: HI_FIX.get(m.group(0), m.group(0)), s)
    s = "".join(DIGITS.get(ch, PUNCT.get(ch, ch)) for ch in s)
    s = re.sub(r"[ \t]+", " ", s)
    # capitalise sentence starts
    s = re.sub(r"(^|[.!?]\s+|\n\s*)([a-z])", lambda m: m.group(1) + m.group(2).upper(), s)
    return s.strip()

def is_clean_ascii(s):
    return all(ord(ch) < 128 or unicodedata.category(ch)[0] in "PSZ" for ch in s)

if __name__ == "__main__":
    tests = {"te": "\u0c2e\u0c40\u0c30\u0c41 \u0c0e\u0c32\u0c3e \u0c09\u0c28\u0c4d\u0c28\u0c3e\u0c30\u0c41? \u0c28\u0c47\u0c28\u0c41 \u0c2c\u0c3e\u0c17\u0c41\u0c28\u0c4d\u0c28\u0c3e\u0c28\u0c41",
             "hi": "\u0906\u092a \u0915\u0948\u0938\u0947 \u0939\u0948\u0902? \u092e\u0948\u0902 \u0920\u0940\u0915 \u0939\u0942\u0901, \u0915\u093e\u092e \u0915\u0930 \u0930\u0939\u093e \u0939\u0942\u0901\u0964 \u092d\u093e\u0930\u0924 \u0915\u0940 \u0930\u093e\u091c\u0927\u093e\u0928\u0940 \u0928\u0939\u0940\u0902 \u0938\u092e\u091d\u0924\u093e \u0915\u092e\u0930\u093e \u0915\u0941\u091b",
             "ta": "\u0ba8\u0bc0\u0b99\u0bcd\u0b95\u0bb3\u0bcd \u0b8e\u0baa\u0bcd\u0baa\u0b9f\u0bbf \u0b87\u0bb0\u0bc1\u0b95\u0bcd\u0b95\u0bbf\u0bb1\u0bc0\u0bb0\u0bcd\u0b95\u0bb3\u0bcd? \u0b9a\u0bbe\u0baa\u0bcd\u0baa\u0bbe\u0b9f\u0bc1 \u0b95\u0bbe\u0bb1\u0bcd\u0bb1\u0bc1 \u0b92\u0ba9\u0bcd\u0bb1\u0bc1 \u0bb5\u0ba8\u0bcd\u0ba4\u0bc1 \u0bb0\u0ba3\u0bcd\u0b9f\u0bc1",
             "bn": "\u0986\u09ae\u09bf \u09ad\u09be\u09b2\u09cb \u0986\u099b\u09bf\u0964 \u0995\u09c7\u09ae\u09a8 \u0986\u099b\u09cb? \u0995\u09a5\u09be \u099c\u09b2 \u09af\u09a6\u09bf",
             "gu": "\u0ab9\u0ac1\u0a82 \u0aae\u0a9c\u0abe\u0aae\u0abe\u0a82 \u0a9b\u0ac1\u0a82. \u0aa4\u0aae\u0ac7 \u0a95\u0ac7\u0aae \u0a9b\u0acb?",
             "kn": "\u0ca8\u0cbe\u0ca8\u0cc1 \u0c9a\u0cc6\u0ca8\u0ccd\u0ca8\u0cbe\u0c97\u0cbf\u0ca6\u0ccd\u0ca6\u0cc7\u0ca8\u0cc6. \u0ca8\u0cc0\u0cb5\u0cc1 \u0cb9\u0cc7\u0c97\u0cbf\u0ca6\u0ccd\u0ca6\u0cc0\u0cb0\u0cbf?",
             "ml": "\u0d1e\u0d3e\u0d7b \u0d38\u0d41\u0d16\u0d2e\u0d3e\u0d2f\u0d3f\u0d30\u0d3f\u0d15\u0d4d\u0d15\u0d41\u0d28\u0d4d\u0d28\u0d41. \u0d28\u0d3f\u0d19\u0d4d\u0d19\u0d7e\u0d15\u0d4d\u0d15\u0d4d \u0d0e\u0d28\u0d4d\u0d24\u0d3e\u0d23\u0d4d \u0d35\u0d47\u0d23\u0d4d\u0d1f\u0d24\u0d4d?",
             "mr": "\u092e\u0940 \u092c\u0930\u093e \u0906\u0939\u0947. \u0924\u0941\u092e\u091a\u0947 \u0928\u093e\u0935 \u0915\u093e\u092f \u0906\u0939\u0947?"}
    for l, t in tests.items():
        print(l, "|", romanize(t, l))
