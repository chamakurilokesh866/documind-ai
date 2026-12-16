"""Instant answers that never need retrieval or an LLM.

Greetings / thanks / help are already answered by the router's chat intents
(rag.answer.chat_answer). This fast path adds the other cheap, very common
small-talk and "simple answer" questions so they skip the model entirely:

* pure arithmetic: "what is 12*7", "15% of 2400", "(3+4)^2"
* today's date / current time (India Standard Time first, India-first app)
* who are you / who made you (English, Hindi, Telugu, Tamil, romanized)
* ok / bye / good night

Disable with PERF_FAST_PATH=0.
"""
from __future__ import annotations

import ast
import math
import operator
import os
import re
from datetime import datetime, timedelta, timezone

from .cache import normalize_question

IST = timezone(timedelta(hours=5, minutes=30), "IST")

IDENTITY = (
    "I'm Documind, an AI assistant built by Lokesh Chamakuri for Indian "
    "users. I can answer questions in English and Indian languages, read "
    "your documents with sources, help with code, and write emails, "
    "messages and documents."
)
_IDENTITY_LOCAL = {
    "hi": "मैं Documind हूँ — Lokesh Chamakuri का बनाया AI सहायक। मैं हिंदी, "
          "अंग्रेज़ी और दूसरी भारतीय भाषाओं में सवालों के जवाब देता हूँ और "
          "आपके दस्तावेज़ पढ़कर स्रोत के साथ बताता हूँ।",
    "te": "నేను Documind — Lokesh Chamakuri తయారు చేసిన AI సహాయకుడిని. "
          "తెలుగు, ఇంగ్లీష్ మరియు ఇతర భారతీయ భాషలలో ప్రశ్నలకు సమాధానాలు "
          "ఇస్తాను, మీ డాక్యుమెంట్లను చదివి మూలాలతో చెబుతాను.",
    "ta": "நான் Documind — Lokesh Chamakuri உருவாக்கிய AI உதவியாளர். "
          "தமிழ், ஆங்கிலம் மற்றும் பிற இந்திய மொழிகளில் பதில் தருவேன்.",
}
_IDENTITY_PATTERNS = (
    ("en", re.compile(r"^(who|what) (are|r) (you|u)$|^what is your name$|"
                      r"^your name$|^who (made|built|created|developed) (you|u)$|"
                      r"^introduce yourself$|^who is your (creator|developer|owner)$")),
    ("hi", re.compile(r"^(tum|aap|ap) (kaun|kon) (ho|hain|hai)$|"
                      r"^(तुम|आप) कौन (हो|हैं)$|^तुम्हारा नाम क्या है$|"
                      r"^आपका नाम क्या है$|^(tumhara|aapka) naam (kya|kia) (hai|h)$|"
                      r"^tumhe kisne banaya$|^तुम्हें किसने बनाया$")),
    ("te", re.compile(r"^(nuvvu|meeru|nuvu) (evaru|evaru\?)$|^నువ్వు ఎవరు$|"
                      r"^మీరు ఎవరు$|^నీ పేరు ఏమిటి$|^nee peru (enti|emiti)$|"
                      r"^ninnu evaru (tayaru|create) chesaru$")),
    ("ta", re.compile(r"^நீ யார்$|^நீங்கள் யார்$|^nee yaar$|^neenga yaaru$")),
)
_BYE = re.compile(r"^(ok|okay|okk|k|kk|cool|fine|great|nice|bye|bye bye|"
                  r"good night|gn|see you|see ya|tata|alvida|"
                  r"accha|acha|theek hai|thik hai|sare|sari|ok thanks)$")
_DATE = re.compile(r"^(what is |whats |what s )?(today s |todays |the )?"
                   r"(date|day)( today| is it today| is it)?$|^today s date$|"
                   r"^aaj (ki tareekh|kya din hai|ki date)( kya hai)?$|"
                   r"^आज (की तारीख|क्या दिन है)( क्या है)?$|^ఈ రోజు తేదీ (ఏమిటి|ఎంత)$")
_TIME = re.compile(r"^(what is |whats |what s )?(the )?(current )?time( now| is it| is it now)?$|"
                   r"^what time is it( now| in india)?$|"
                   r"^time (now|in india)$|^abhi (kitne baje hain|time kya hai)$|"
                   r"^अभी कितने बजे हैं$|^ippudu time entha$")

_ARITH_WORDS = (
    (re.compile(r"\b(plus|add)\b"), "+"), (re.compile(r"\b(minus|subtract)\b"), "-"),
    (re.compile(r"\b(times|multiplied by|into)\b"), "*"),
    (re.compile(r"\b(divided by|by)\b"), "/"),
    (re.compile(r"\bto the power of\b"), "**"),
)
_ARITH_PREFIX = re.compile(
    r"^\s*(what\s+is|what's|whats|calculate|compute|solve|evaluate|=)?\s*", re.I)
_ARITH_ALLOWED = re.compile(r"^[0-9\s.+\-*/%()^x×÷,]+$")
_PERCENT_OF = re.compile(r"^([0-9.,]+)\s*(%|percent)\s*of\s*([0-9.,]+)$")
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
        ast.Div: operator.truediv, ast.Mod: operator.mod, ast.Pow: operator.pow,
        ast.FloorDiv: operator.floordiv}


def enabled() -> bool:
    return os.environ.get("PERF_FAST_PATH", "1").strip() != "0"


def _eval(node):
    if isinstance(node, ast.Expression):
        return _eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) \
            and not isinstance(node.value, bool):
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        value = _eval(node.operand)
        return value if isinstance(node.op, ast.UAdd) else -value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        left, right = _eval(node.left), _eval(node.right)
        if isinstance(node.op, ast.Pow) and (abs(right) > 64 or abs(left) > 1e6):
            raise ValueError("too large")
        return _OPS[type(node.op)](left, right)
    raise ValueError("unsupported")


def _format_number(value) -> str:
    if isinstance(value, float):
        if math.isinf(value) or math.isnan(value):
            raise ValueError("not finite")
        if value.is_integer() and abs(value) < 1e15:
            return f"{int(value):,}"
        return f"{value:,.6f}".rstrip("0").rstrip(".")
    return f"{value:,}"


def arithmetic(question: str) -> str | None:
    q = question.strip().rstrip("?.! ").strip()
    low = q.lower()
    m = _PERCENT_OF.match(_ARITH_PREFIX.sub("", low).strip())
    if m:
        try:
            pct, base = float(m.group(1).replace(",", "")), float(m.group(3).replace(",", ""))
        except ValueError:
            return None
        return f"{m.group(1)}% of {m.group(3)} = **{_format_number(pct * base / 100)}**"
    expr = _ARITH_PREFIX.sub("", low).strip()
    for pattern, symbol in _ARITH_WORDS:
        expr = pattern.sub(symbol, expr)
    if not expr or not _ARITH_ALLOWED.match(expr):
        return None
    if not re.search(r"\d\s*[-+*/%^x×÷]\s*[-+(]?\s*\d", expr):
        return None  # a bare number, a year, a phone number ... not a sum
    if re.fullmatch(r"[0-9\s-]+", expr):
        return None  # "2026-12-16", "98480-12345": dates/phones, not maths
    expr_py = (expr.replace("×", "*").replace("÷", "/").replace("^", "**")
               .replace(",", ""))
    expr_py = re.sub(r"(?<=\d)\s*x\s*(?=\d)", "*", expr_py)
    if "x" in expr_py or len(expr_py) > 120:
        return None
    try:
        value = _eval(ast.parse(expr_py, mode="eval"))
        shown = _format_number(value)
    except (SyntaxError, ValueError, ZeroDivisionError, OverflowError, TypeError):
        return None
    pretty = expr.replace("**", "^").replace("*", "×").replace("/", "÷")
    return f"{pretty} = **{shown}**"


def fast_answer(question: str, *, now: datetime | None = None) -> str | None:
    """An instant answer for small talk / simple maths, else None."""
    if not enabled() or not question or len(question) > 160:
        return None
    math_answer = arithmetic(question)
    if math_answer:
        return math_answer
    norm = normalize_question(question, drop_filler=False)
    norm_short = normalize_question(question)
    for lang, pattern in _IDENTITY_PATTERNS:
        if pattern.match(norm) or pattern.match(norm_short):
            return _IDENTITY_LOCAL.get(lang, IDENTITY)
    now = now or datetime.now(IST)
    if _DATE.match(norm):
        return f"Today is **{now.strftime('%A, %d %B %Y')}** (India Standard Time)."
    if _TIME.match(norm):
        return (f"It's **{now.strftime('%I:%M %p').lstrip('0')}** India "
                f"Standard Time (IST), {now.strftime('%A, %d %B %Y')}.")
    if _BYE.match(norm):
        if norm.startswith(("bye", "good night", "gn", "see", "tata", "alvida")):
            return "Bye! Come back anytime — I'm here whenever you need help. 👋"
        return "👍 Anything else I can help you with?"
    return None
