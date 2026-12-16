"""Deterministic chat intent detection for the document studio.

"make a PDF report on UPI" -> document (report, pdf)
"draft an email to my manager asking for leave" -> draft (email)
"what is a PDF?" -> None (normal chat)

Works in English, Hinglish/Tenglish and the main Indian scripts with
no LLM call, so routing is instant and never depends on the model.
"""

from __future__ import annotations

import re

from ..languages import resolve_reply_language

_VERB = (r"(make|create|generate|prepare|write|draft|compose|build|design|produce|"
         r"give me|get me|need|want|export|convert|turn|format|type|"
         r"banao|bana do|banado|bana ke|likho|likh do|tayar|tayyar|"
         r"cheyyi|cheyyandi|cheyu|rayi|rayandi|raasi|raayi|"
         r"बनाओ|बनाइए|बनाएं|बना दो|लिखो|लिखिए|लिखें|तैयार|"
         r"తయారు|చేయండి|చెయ్యి|రాయండి|రాయి|వ్రాయండి|"
         r"தயார்|எழுது|எழுதுங்கள்|உருவாக்கு|"
         r"ತಯಾರಿಸಿ|ಬರೆಯಿರಿ|ಮಾಡಿ|തയ്യാറാക്കുക|എഴുതുക|"
         r"তৈরি|লিখুন|লেখো|બનાવો|લખો|ਬਣਾਓ|ਲਿਖੋ|ତିଆରି|ଲେଖ)")

_FORMATS = (
    ("pdf", r"\bpdf\b|पीडीएफ|పీడీఎఫ్|பிடிஎஃப்"),
    ("docx", r"\b(docx?|word( file| document| doc)?|ms word)\b"),
    ("pptx", r"\b(pptx?|power ?point|slides?|slide deck|deck|presentation)\b|प्रेजेंटेशन|ప్రెజెంటేషన్"),
    ("xlsx", r"\b(xlsx|excel|spreadsheet|sheet)\b|एक्सेल"),
    ("csv", r"\bcsv\b"),
    ("md", r"\b(markdown|\.md)\b"),
    ("html", r"\b(html|web ?page)\b"),
)

_TEMPLATES = (
    ("cover_letter", r"\bcover(ing)? letter\b"),
    ("resume", r"\b(resume|résumé|cv|curriculum vitae|bio-?data)\b|रिज्यूमे|बायोडाटा|రెజ్యూమ్|బయోడేటా"),
    ("invoice", r"\b(invoice|bill|receipt|quotation|estimate)\b|बिल|चालान|ఇన్వాయిస్|బిల్లు"),
    ("meeting_minutes", r"\b(minutes|mom|meeting notes|meeting summary)\b"),
    ("proposal", r"\b(proposal|project plan|pitch)\b|प्रस्ताव|ప్రతిపాదన"),
    ("assignment", r"\b(assignment|homework|term paper|project report)\b|असाइनमेंट"),
    ("notes", r"\b(notes|study notes|revision notes|cheat ?sheet|summary notes)\b|नोट्स|నోట్స్"),
    ("letter_gov", r"\b(leave letter|application letter|complaint letter|rti|collector|tahsildar|"
                   r"tehsildar|mro|mandal|panchayat|municipal|police station|bank manager|"
                   r"principal|headmaster|hod|government|govt|ministry|department|sp office|"
                   r"district|gram)\b|प्रार्थना पत्र|आवेदन|అర్జీ|దరఖాస్తు|விண்ணப்பம்"),
    ("letter_formal", r"\b(formal letter|letter|noc|recommendation letter|reference letter|"
                      r"resignation|experience letter|offer letter|request letter)\b|पत्र|లేఖ|ఉత్తరం|கடிதம்"),
    ("report", r"\b(report|analysis|whitepaper|white paper|case study|research paper|"
               r"documentation|document|doc|ebook|guide|handbook|brochure)\b|रिपोर्ट|నివేదిక|రిపోర్ట్|அறிக்கை"),
)

_DRAFTS = (
    ("linkedin", r"\blinked ?in\b"),
    ("whatsapp", r"\b(whats ?app|wa message)\b|వాట్సాప్|व्हाट्सएप"),
    ("sms", r"\b(sms|text message)\b"),
    ("email", r"\b(e-?mail|mail|reply to (this|the) (mail|email))\b|ईमेल|ई-मेल|मेल|ఈమెయిల్|మెయిల్|மின்னஞ்சல்|ಇಮೇಲ್|ഇമെയിൽ|ইমেল|ઈમેલ"),
    ("whatsapp", r"\b(message|msg|wish|greeting|invitation text|caption)\b|संदेश|మెసేజ్|సందేశం|செய்தி"),
)

_TONES = (("short", r"\b(short|brief|quick|concise|one[- ]line|small)\b"),
          ("friendly", r"\b(friendly|casual|informal|warm|fun|happy)\b"),
          ("formal", r"\b(formal|professional|polite|official|respectful)\b"))

_QUESTION = re.compile(
    r"^\s*(what|why|when|who|whom|whose|which|how (do|does|did|is|are|can|to|much|many)|"
    r"is|are|does|do|explain|define|meaning of|difference between|tell me about)\b", re.I)


def _first(patterns, text):
    for key, pat in patterns:
        if re.search(pat, text, re.I):
            return key
    return None


def detect_intent(text: str, picker_language: str | None = None) -> dict | None:
    """{"kind": "document"|"draft", ...} or None for normal chat."""
    if not isinstance(text, str):
        return None
    t = text.strip()
    if len(t) < 6 or len(t) > 4000:
        return None
    if _QUESTION.match(t):
        return None
    has_verb = re.search(_VERB, t, re.I) is not None
    fmt = _first(_FORMATS, t)
    template = _first(_TEMPLATES, t)
    draft_kind = _first(_DRAFTS, t)
    language = resolve_reply_language(t, picker_language)
    tone = _first(_TONES, t)
    if fmt and (has_verb or re.search(r"\b(as|in|into|to)\s+(an?\s+)?(pdf|docx?|word|pptx?|excel|xlsx|csv)\b", t, re.I)):
        return {"kind": "document", "format": fmt, "template": template or
                ("report" if fmt != "pptx" else "report"), "language": language,
                "prompt": t}
    if not has_verb:
        return None
    if draft_kind and template not in ("resume", "invoice", "cover_letter", "meeting_minutes",
                                       "proposal", "assignment", "notes", "report"):
        return {"kind": "draft", "draft_kind": draft_kind,
                "tone": tone or ("formal" if draft_kind in ("email", "letter") else "friendly"),
                "language": language, "prompt": t}
    if template in ("letter_gov", "letter_formal") and not fmt:
        return {"kind": "draft", "draft_kind": "letter", "tone": tone or "formal",
                "language": language, "prompt": t, "template": template}
    if template and template not in ("letter_gov", "letter_formal") or fmt:
        if template == "report" and not re.search(
                r"\b(report|document|doc|whitepaper|white paper|case study|research paper|"
                r"handbook|guide|ebook|brochure|documentation)\b|रिपोर्ट|నివేదిక|రిపోర్ట్|அறிக்கை",
                t, re.I):
            return None
        if template == "report" and re.search(r"\b(bug|error|issue)\s+report\b", t, re.I):
            return None
        return {"kind": "document", "format": fmt or "pdf", "template": template or "report",
                "language": language, "prompt": t}
    return None
