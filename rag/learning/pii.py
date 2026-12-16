"""PII scrubbing for anything we keep for learning.

Removes (replaces with a typed placeholder):
  emails, phone numbers (Indian +91 / 10-digit mobiles, landlines, German
  and other international numbers), Aadhaar numbers (12 digits, Verhoeff
  checked when unspaced, or the 4-4-4 grouping), Aadhaar VIDs (16 digits),
  PAN (ABCDE1234F), card numbers (Luhn), IBANs, Indian IFSC codes,
  passport numbers, UPI IDs, IP addresses, and street addresses
  (house/flat/door numbers, "<name> Road/Street/Nagar/Marg/Colony 12",
  German "Musterstr. 42", PIN codes / PLZ next to address words).

Deliberately conservative: it is fine to over-scrub a number; it is not fine
to keep someone's Aadhaar in a training file.
"""
from __future__ import annotations

import re

_V_D = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9), (1, 2, 3, 4, 0, 6, 7, 8, 9, 5),
    (2, 3, 4, 0, 1, 7, 8, 9, 5, 6), (3, 4, 0, 1, 2, 8, 9, 5, 6, 7),
    (4, 0, 1, 2, 3, 9, 5, 6, 7, 8), (5, 9, 8, 7, 6, 0, 4, 3, 2, 1),
    (6, 5, 9, 8, 7, 1, 0, 4, 3, 2), (7, 6, 5, 9, 8, 2, 1, 0, 4, 3),
    (8, 7, 6, 5, 9, 3, 2, 1, 0, 4), (9, 8, 7, 6, 5, 4, 3, 2, 1, 0))
_V_P = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9), (1, 5, 7, 6, 2, 8, 3, 0, 9, 4),
    (5, 8, 0, 3, 7, 9, 6, 1, 4, 2), (8, 9, 1, 6, 0, 4, 3, 5, 2, 7),
    (9, 4, 5, 3, 1, 2, 6, 8, 7, 0), (4, 2, 8, 6, 5, 7, 3, 9, 0, 1),
    (2, 7, 9, 3, 8, 0, 6, 4, 1, 5), (7, 0, 4, 6, 9, 1, 3, 2, 5, 8))


def verhoeff_ok(digits: str) -> bool:
    c = 0
    for i, ch in enumerate(reversed(digits)):
        c = _V_D[c][_V_P[i % 8][int(ch)]]
    return c == 0


def luhn_ok(digits: str) -> bool:
    total, alt = 0, False
    for ch in reversed(digits):
        d = int(ch)
        if alt:
            d *= 2
            if d > 9:
                d -= 9
        total += d
        alt = not alt
    return total % 10 == 0


_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_UPI = re.compile(r"\b[A-Za-z0-9.\-_]{2,}@(?:ok)?(?:upi|ybl|paytm|axl|ibl|sbi|"
                  r"icici|hdfcbank|apl|okaxis|okhdfcbank|okicici|oksbi)\b", re.I)
_PAN = re.compile(r"\b[A-Z]{3}[ABCFGHLJPT][A-Z][0-9]{4}[A-Z]\b", re.I)
_IFSC = re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b")
_IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?:\s?[A-Z0-9]{4}){3,7}(?:\s?[A-Z0-9]{1,4})?\b")
_PASSPORT_IN = re.compile(r"\b[A-PR-WY][1-9]\d\s?\d{4}[1-9]\b")
_AADHAAR_GROUPED = re.compile(r"\b[2-9]\d{3}[\s\-]\d{4}[\s\-]\d{4}\b")
_VID_GROUPED = re.compile(r"\b\d{4}[\s\-]\d{4}[\s\-]\d{4}[\s\-]\d{4}\b")
_LONG_DIGITS = re.compile(r"(?<![\w.])\d{12,19}(?![\w.])")
_CARD_GROUPED = re.compile(r"\b\d{4}(?:[\s\-]\d{4}){2}[\s\-]\d{1,7}\b")
_PHONE = re.compile(
    r"(?<![\w])(?:"
    r"(?:\+|00)\d{1,3}[\s\-.]?(?:\(?\d{1,5}\)?[\s\-.]?){1,4}\d{2,6}"  # +91 98480 12345, +49 30 1234567
    r"|0?[6-9]\d{4}[\s\-]?\d{5}"                               # 98480 12345 / 098480-12345
    r"|0\d{2,4}[\s\-/]?\d{6,8}"                                  # 040-23456789, 030/1234567
    r"|\(\d{2,5}\)\s?\d{3,8}(?:[\s\-]\d{2,6})?"
    r")(?![\w])")
_IP = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
_ADDRESS_WORDS = (
    r"road|rd|street|st|marg|nagar|colony|layout|lane|gali|galli|cross|main|"
    r"sector|block|phase|apartments?|apts?|residency|enclave|society|chowk|"
    r"bazaar|bazar|vihar|puram|pet|peta|halli|guda|wadi|"
    r"str|stra(?:ss|ß)e|weg|allee|platz|gasse|ring|damm|ufer|chaussee"
)
_HOUSE = re.compile(
    r"\b(?:h\.?\s?no|house\s?(?:no|number)|flat\s?(?:no)?|door\s?no|d\.?\s?no|"
    r"plot\s?(?:no)?|apt|apartment|room\s?no|wohnung)\.?\s*[:#\-]?\s*"
    r"[0-9][0-9A-Za-z/\-]*(?:\s*,\s*[^,\n]{0,40}){0,3}", re.I)
_STREET = re.compile(
    r"\b[\w\u0900-\u0DFF.'\-]+(?:\s[\w\u0900-\u0DFF.'\-]+){0,2}\s?"
    r"(?:" + _ADDRESS_WORDS + r")\.?\s*(?:no\.?\s*)?\d{1,5}[a-zA-Z]?\b", re.I)
_STREET_NUM_FIRST = re.compile(
    r"\b\d{1,5}[a-zA-Z]?,?\s+[\w\u0900-\u0DFF.'\-]+(?:\s[\w\u0900-\u0DFF.'\-]+){0,2}\s"
    r"(?:" + _ADDRESS_WORDS + r")\b\.?", re.I)
_GLUED_STREET = re.compile(r"\b[A-ZÄÖÜ][a-zäöüß]+(?:str\.|straße|strasse|weg|allee|platz)\s*\d{1,4}[a-z]?\b")
_PIN = re.compile(r"(?:\b(?:pin(?:code)?|pin code|plz|postal code|zip)\s*[:\-]?\s*\d{5,6}\b)"
                  r"|(?:(?<=[,\s])\d{6}(?=\s*(?:,|$|\n|\.|india)))"
                  r"|(?:\b\d{5}(?=\s(?:Berlin|München|Munich|Hamburg|Köln|Frankfurt)))", re.I)


def _digits(text: str) -> str:
    return re.sub(r"\D", "", text)


def scrub(text, *, keep_length: int = 20000) -> str:
    """Return text with personal data replaced by [EMAIL], [PHONE], ..."""
    if text is None:
        return ""
    t = str(text)[:keep_length]
    t = _EMAIL.sub("[EMAIL]", t)
    t = _UPI.sub("[UPI_ID]", t)
    t = _IBAN.sub("[IBAN]", t)
    t = _PAN.sub("[PAN]", t)
    t = _IFSC.sub("[IFSC]", t)

    def _grouped_aadhaar(m):
        return "[AADHAAR]"
    t = _CARD_GROUPED.sub(lambda m: "[CARD]" if luhn_ok(_digits(m.group())) else m.group(), t)
    t = _VID_GROUPED.sub("[ID_NUMBER]", t)
    t = _AADHAAR_GROUPED.sub(_grouped_aadhaar, t)

    def _long(m):
        d = m.group()
        if len(d) == 12 and d[0] in "23456789" and verhoeff_ok(d):
            return "[AADHAAR]"
        if 13 <= len(d) <= 19 and luhn_ok(d):
            return "[CARD]"
        if len(d) == 12:
            return "[AADHAAR]"  # unverifiable 12-digit id: over-scrub
        return "[ID_NUMBER]"
    t = _LONG_DIGITS.sub(_long, t)
    t = _PASSPORT_IN.sub("[PASSPORT]", t)
    t = _IP.sub("[IP]", t)
    t = _PHONE.sub("[PHONE]", t)
    t = _HOUSE.sub("[ADDRESS]", t)
    t = _GLUED_STREET.sub("[ADDRESS]", t)
    t = _STREET.sub("[ADDRESS]", t)
    t = _STREET_NUM_FIRST.sub("[ADDRESS]", t)
    t = _PIN.sub("[PINCODE]", t)
    t = re.sub(r"(?:\[ADDRESS\][\s,]*){2,}", "[ADDRESS] ", t)
    return t


def scrub_obj(obj):
    """Recursively scrub strings inside dicts/lists (keys untouched)."""
    if isinstance(obj, str):
        return scrub(obj)
    if isinstance(obj, list):
        return [scrub_obj(x) for x in obj]
    if isinstance(obj, dict):
        return {k: scrub_obj(v) for k, v in obj.items()}
    return obj


def contains_pii(text: str) -> bool:
    return scrub(text) != str(text or "")
