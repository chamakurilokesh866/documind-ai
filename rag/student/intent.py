"""Deterministic Student Hub chat intents (no LLM needed).

English, Hindi, Telugu (+ a few other scripts) and romanized
Hinglish/Tenglish. Returns None for normal chat.
"""

from __future__ import annotations

import re

_PATTERNS = (
    ("schemes", r"scholarship|scholar ship|fellowship|stipend|fee reimbursement|govt scheme|government scheme|"
                r"sarkari yojana|yojana|vidya deevena|epass|e-pass|"
                r"छात्रवृत्ति|स्कॉलरशिप|योजना|ఉపకార ?వేతన|స్కాలర్‌?షిప్|స్కాలర్ షిప్|ఫీజు రీయింబర్స్‌?మెంట్|పథకం|"
                r"உதவித்தொகை|ವಿದ್ಯಾರ್ಥಿವೇತನ|സ്കോളർഷിപ്പ്|বৃত্তি|શિષ્યવૃત્તિ|ਵਜ਼ੀਫ਼ਾ|"
                r"stipendium"),
    ("college", r"college predict|which college|what college|colleges? (for|with|at)|predict.*(college|rank)|"
                r"(rank|ranku|ర్యాంక్|रैंक)\s*[:\-]?\s*\d|\d[\d,]*\s*(rank|ranku|ర్యాంక్|रैंक)|josaa|counsel?ling|"
                r"कौन सा कॉलेज|कॉलेज मिलेगा|ఏ కాలేజీ|కాలేజ్ వస్తుంది|కాలేజీ వస్తుందా|college vastunda|konsa college|college milega"),
    ("plan", r"study plan|study schedule|time ?table|preparation plan|prep plan|how to prepare|revision plan|"
             r"padhai plan|पढ़ाई (का )?प्लान|अध्ययन योजना|तैयारी|స్టడీ ప్లాన్|ప్రిపరేషన్|చదువు ప్లాన్|ఎలా ప్రిపేర్|"
             r"lernplan"),
    ("abroad", r"study abroad|abroad|student visa|study visa|visa checklist|\bvisa\b|masters? in (germany|usa|uk|canada|australia|ireland)|"
               r"\bms in\b|blocked account|विदेश|वीज़ा|वीजा|విదేశ|వీసా|studienvisum|auslandsstudium"),
    ("internship", r"internship|intern\b|job portal|jobs? for (students|freshers)|fresher jobs?|naukri|udyogam|"
                   r"इंटर्नशिप|नौकरी|ఇంటర్న్‌?షిప్|ఉద్యోగ|praktikum|werkstudent"),
    ("career", r"career (roadmap|path|plan|guidance)|roadmap|which course|what course|free courses?|"
               r"करियर|कैरियर|కెరీర్|కోర్సు ఏది|karriere"),
)
_COMPILED = [(k, re.compile(p, re.I)) for k, p in _PATTERNS]
_NUM = re.compile(r"(\d[\d,]{0,8})")


def _script(text: str) -> str:
    for ch in text:
        o = ord(ch)
        if 0x0C00 <= o <= 0x0C7F:
            return "te"
        if 0x0900 <= o <= 0x097F:
            return "hi"
        if 0x0B80 <= o <= 0x0BFF:
            return "ta"
        if 0x0C80 <= o <= 0x0CFF:
            return "kn"
    return "en"


def detect(text: str):
    if not isinstance(text, str) or not text.strip() or len(text) > 600:
        return None
    t = text.strip()
    for kind, rx in _COMPILED:
        if rx.search(t):
            out = {"kind": kind, "lang": _script(t)}
            if kind == "college":
                nums = [int(n.replace(",", "")) for n in _NUM.findall(t)]
                nums = [n for n in nums if 0 < n < 5_000_000 and not (1990 <= n <= 2100)]
                if nums:
                    out["rank"] = nums[0]
            return out
    return None
