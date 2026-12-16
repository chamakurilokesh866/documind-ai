"""Document templates: layout style, LLM structure guidance and a
deterministic fallback skeleton (used when no LLM is reachable)."""

from __future__ import annotations

import re

from .doc import Doc, today

# style keys used by the renderers:
#   cover    - full title page (band) before the content
#   toc      - add a table of contents when the document is long
#   header   - "band" | "resume" | "letter" | "invoice" | "heading"
#   slides   - PPTX makes sense as a primary format
TEMPLATES: dict[str, dict] = {
    "report": {
        "label": "Report", "cover": True, "toc": True, "header": "band",
        "guide": "Executive summary, Introduction, 3-5 topic sections with "
                 "paragraphs, bullets and at least one table, "
                 "Recommendations (numbered), Conclusion, References.",
    },
    "proposal": {
        "label": "Project proposal", "cover": True, "toc": True,
        "header": "band",
        "guide": "Executive summary, Problem statement, Objectives, Proposed "
                 "solution, Scope and deliverables, Timeline (table: phase, "
                 "duration, output), Budget (table, Indian rupees ₹), Team, "
                 "Risks and mitigation (table), Conclusion.",
    },
    "assignment": {
        "label": "Assignment", "cover": True, "toc": True, "header": "band",
        "guide": "Cover details (student name, roll number, course, "
                 "submitted to, date) as a kv block, Introduction, 3-5 body "
                 "sections, Conclusion, References.",
    },
    "notes": {
        "label": "Study notes", "cover": False, "toc": True,
        "header": "heading",
        "guide": "Overview, Key concepts (bullets), Definitions (table: term, "
                 "meaning), Important points, Examples, Summary, Practice "
                 "questions (numbered).",
    },
    "resume": {
        "label": "Resume / CV", "cover": False, "toc": False,
        "header": "resume",
        "guide": "title = full name, subtitle = role | email | phone | city. "
                 "Sections: Profile summary, Skills (bullets), Experience "
                 "(level-2 heading per job with bullets of achievements), "
                 "Education, Projects, Certifications, Languages. "
                 "Use placeholders like [Your Name] for unknown facts.",
    },
    "cover_letter": {
        "label": "Cover letter", "cover": False, "toc": False,
        "header": "letter",
        "guide": "Paragraph blocks only: sender details, date, recipient, "
                 "'Subject: ...', 'Dear Hiring Manager,', 3-4 short "
                 "paragraphs (why this role, relevant experience, value, "
                 "close), 'Sincerely,' and the name.",
    },
    "letter_formal": {
        "label": "Formal letter", "cover": False, "toc": False,
        "header": "letter",
        "guide": "Paragraph blocks only: sender address, date, recipient "
                 "address, 'Subject: ...', salutation, 2-4 body paragraphs, "
                 "'Yours sincerely,' and the name.",
    },
    "letter_gov": {
        "label": "Letter (Indian government style)", "cover": False,
        "toc": False, "header": "letter",
        "guide": "Indian official application format, paragraph blocks "
                 "only: 'To,' + designation/office/address lines, 'Date:', "
                 "'Subject: ...', optional 'Ref: ...', 'Respected Sir/Madam,',"
                 " 2-3 body paragraphs ending with a clear request, "
                 "'Thanking you,', 'Yours faithfully,', signature, name, "
                 "address, mobile; then 'Enclosures:' as a numbered list.",
    },
    "invoice": {
        "label": "Invoice", "cover": False, "toc": False, "header": "invoice",
        "guide": "title 'Tax Invoice'. kv block (Invoice No, Invoice Date, "
                 "Due Date, Seller GSTIN, Bill To, Place of supply); items "
                 "table (#, Description, HSN/SAC, Qty, Rate (₹), Amount (₹));"
                 " totals table (Subtotal, CGST 9%, SGST 9%, Total); amount "
                 "in words; bank/UPI details kv; terms (bullets).",
    },
    "meeting_minutes": {
        "label": "Meeting minutes", "cover": False, "toc": False,
        "header": "heading",
        "guide": "kv block (Date, Time, Venue/Link, Chairperson, Minutes by),"
                 " Attendees (bullets), Agenda (numbered), Discussion (level-2"
                 " heading per agenda item with paragraphs), Decisions "
                 "(bullets), Action items (table: action, owner, due date, "
                 "status), Next meeting.",
    },
}

TEMPLATE_ORDER = ("report", "resume", "cover_letter", "letter_formal",
                  "letter_gov", "invoice", "meeting_minutes", "proposal",
                  "assignment", "notes")

FORMATS = {
    "pdf": ("application/pdf", "pdf", "PDF"),
    "docx": ("application/vnd.openxmlformats-officedocument."
             "wordprocessingml.document", "docx", "Word"),
    "pptx": ("application/vnd.openxmlformats-officedocument."
             "presentationml.presentation", "pptx", "PowerPoint"),
    "xlsx": ("application/vnd.openxmlformats-officedocument."
             "spreadsheetml.sheet", "xlsx", "Excel"),
    "csv": ("text/csv; charset=utf-8", "csv", "CSV"),
    "md": ("text/markdown; charset=utf-8", "md", "Markdown"),
    "html": ("text/html; charset=utf-8", "html", "HTML"),
}
FORMAT_ORDER = ("pdf", "docx", "pptx", "xlsx", "csv", "md", "html")


def template_style(name: str) -> dict:
    return TEMPLATES.get(name) or TEMPLATES["report"]


def public_templates() -> list[dict]:
    return [{"id": k, "label": TEMPLATES[k]["label"]} for k in TEMPLATE_ORDER]


# -- deterministic fallback ---------------------------------------------

def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?।॥])\s+|\n+", text or "")
    return [p.strip() for p in parts if 30 <= len(p.strip()) <= 400]


def key_points(text: str, topic: str = "", limit: int = 6) -> list[str]:
    words = {w for w in re.findall(r"\w{4,}", topic.lower())}
    scored = []
    for i, s in enumerate(_sentences(text)[:400]):
        overlap = len(words & set(re.findall(r"\w{4,}", s.lower())))
        scored.append((overlap * 3 - i * 0.01 + min(len(s), 200) / 200, i, s))
    best = sorted(scored, reverse=True)[:limit]
    return [s for _sc, _i, s in sorted(best, key=lambda x: x[1])]


def _topic_title(topic: str) -> str:
    t = re.sub(r"\s+", " ", topic or "").strip(" .?!")
    t = re.sub(r"^(please\s+)?(make|create|generate|prepare|write|draft|build|"
               r"give me|design)\s+(me\s+)?(an?|the)?\s*", "", t, flags=re.I)
    t = re.sub(r"\b(in|as)\s+(an?\s+)?(pdf|docx?|word|pptx?|powerpoint|slides?|"
               r"excel|xlsx|csv|markdown|html)\b.*$", "", t, flags=re.I).strip()
    t = re.sub(r"^(pdf|word|docx|pptx|ppt|excel)\s+", "", t, flags=re.I)
    return (t[:1].upper() + t[1:])[:120] if t else "Untitled document"


def _about(topic: str) -> str:
    m = re.search(r"\b(?:on|about|for|regarding)\s+(.+)$", topic or "", re.I)
    subject = m.group(1) if m else _topic_title(topic)
    subject = re.sub(r"\b(in|as)\s+(an?\s+)?(pdf|docx?|word|pptx?|powerpoint|"
                     r"slides?|excel|xlsx|csv)\b.*$", "", subject, flags=re.I)
    return subject.strip(" .?!") or "the topic"


def fallback_doc(template: str, topic: str, *, language: str = "en",
                 source_text: str = "", title: str = "") -> Doc:
    """A complete, well-structured skeleton without any LLM."""
    template = template if template in TEMPLATES else "report"
    about = _about(topic)
    points = key_points(source_text, topic) if source_text else []
    B: list[dict] = []
    H = lambda text, level=1: B.append({"type": "heading", "level": level, "text": text})
    P = lambda text: B.append({"type": "paragraph", "text": text})
    L = lambda items, kind="bullets": B.append({"type": kind, "items": list(items)})
    T = lambda cols, rows: B.append({"type": "table", "columns": cols, "rows": rows})
    KV = lambda pairs: B.append({"type": "kv", "pairs": pairs})
    date = today()
    subtitle = ""
    doc_title = title or _topic_title(topic)

    if template in ("report", "proposal", "assignment", "notes"):
        if template == "assignment":
            KV([["Student name", "[Your Name]"], ["Roll number", "[Roll No.]"],
                ["Course", "[Course / Subject]"], ["Submitted to", "[Faculty name]"],
                ["Date", date]])
        H("Executive summary" if template != "notes" else "Overview")
        P(f"This document covers **{about}**. It sets out the background, the "
          f"key points, an analysis and clear next steps, so it can be read "
          f"in a few minutes and used straight away.")
        if points:
            H("Key points from your document")
            L(points)
        if template == "proposal":
            H("Problem statement")
            P(f"Describe the problem that {about} solves, who is affected and "
              f"why it matters now.")
            H("Objectives")
            L(["Objective 1: [measurable goal]", "Objective 2: [measurable goal]",
               "Objective 3: [measurable goal]"], "numbered")
            H("Proposed solution")
            P("Explain the approach, the main components and why this approach "
              "is the most practical option.")
            H("Timeline")
            T(["Phase", "Duration", "Output"],
              [["1. Discovery", "2 weeks", "Requirements document"],
               ["2. Build", "6 weeks", "Working version"],
               ["3. Pilot", "3 weeks", "Pilot report"],
               ["4. Launch", "1 week", "Go-live and handover"]])
            H("Budget")
            T(["Item", "Cost (₹)"],
              [["Team and development", "[amount]"], ["Infrastructure", "[amount]"],
               ["Training and support", "[amount]"], ["Total", "[total]"]])
            H("Risks and mitigation")
            T(["Risk", "Impact", "Mitigation"],
              [["Delays", "Medium", "Weekly reviews and a clear scope"],
               ["Budget overrun", "High", "Phase-wise approvals"]])
        elif template == "notes":
            H("Key concepts")
            L([f"Core idea of {about}", "Important terms and definitions",
               "How it is used in practice", "Common mistakes to avoid"])
            H("Definitions")
            T(["Term", "Meaning"], [["[Term 1]", "[Simple meaning]"],
                                    ["[Term 2]", "[Simple meaning]"]])
            H("Summary")
            P(f"Revise the key concepts of {about} and practise the questions below.")
            H("Practice questions")
            L([f"What is {about}?", f"Explain two uses of {about}.",
               f"Write short notes on the advantages of {about}."], "numbered")
        else:
            H("Introduction")
            P(f"This {TEMPLATES[template]['label'].lower()} explains {about} "
              f"in simple terms: what it is, why it matters and what to do next.")
            H("Background")
            P(f"Summarise the history and context of {about}, including the "
              f"situation in India where relevant.")
            H("Key findings")
            L(points[:4] or [f"Finding 1 about {about}", f"Finding 2 about {about}",
                             f"Finding 3 about {about}"])
            H("Analysis")
            T(["Aspect", "Observation", "Impact"],
              [["Benefits", "[observation]", "[impact]"],
               ["Challenges", "[observation]", "[impact]"],
               ["Opportunities", "[observation]", "[impact]"]])
            H("Recommendations")
            L(["Start with a small, measurable first step.",
               "Review progress every month.",
               "Share results with all stakeholders."], "numbered")
            H("Conclusion")
            P(f"{about[:1].upper() + about[1:]} offers clear value when the "
              f"recommendations above are followed step by step.")
            if template == "assignment":
                H("References")
                L(["[Author, Title, Publisher, Year]", "[Website name, URL, date accessed]"],
                  "numbered")
    elif template == "resume":
        doc_title = title or "[Your Name]"
        subtitle = "[Target role] | [email@example.com] | [+91 98765 43210] | [City]"
        H("Profile summary")
        P(f"Motivated professional focused on {about}. Quick learner with strong "
          f"communication skills, comfortable working in teams and with customers.")
        H("Skills")
        L(["[Skill 1]", "[Skill 2]", "[Skill 3]", "Communication and teamwork",
           "MS Office / Google Workspace"])
        H("Experience")
        H("[Job title] — [Company], [City]", 2)
        P("[Month Year] – [Month Year]")
        L(["Achievement with a number (e.g. handled 50+ customers per day)",
           "Responsibility that matches the target role"])
        H("Education")
        H("[Degree] — [University], [Year]", 2)
        H("Projects")
        L(["[Project name]: one line on what you built and the result"])
        H("Languages")
        L(["English (fluent)", "Hindi", "[Mother tongue]"])
        if points:
            H("Highlights from your document")
            L(points)
    elif template in ("cover_letter", "letter_formal"):
        role = about
        P("[Your Name]\n[Address]\n[Email] | [Phone]")
        P(date)
        P("[Recipient Name]\n[Designation]\n[Organisation]\n[Address]")
        if template == "cover_letter":
            P(f"**Subject: Application for {role}**")
            P("Dear Hiring Manager,")
            P(f"I am writing to apply for {role}. My background and my interest "
              f"in this work make me a strong fit for your team.")
            P("In my previous roles I worked closely with customers and colleagues, "
              "delivered results on time and learned new tools quickly. "
              + (points[0] if points else ""))
            P("I would welcome the chance to discuss how I can contribute. "
              "Thank you for your time and consideration.")
            P("Sincerely,\n[Your Name]")
        else:
            P(f"**Subject: {role[:1].upper() + role[1:]}**")
            P("Dear Sir/Madam,")
            P(f"I am writing to you regarding {about}. " + (points[0] if points else
              "Please find the details below."))
            P("I kindly request you to look into this matter and take the "
              "necessary action at the earliest.")
            P("Yours sincerely,\n[Your Name]")
    elif template == "letter_gov":
        P("To,\nThe [Designation],\n[Office / Department],\n[City] – [PIN]")
        P(f"Date: {date}")
        P(f"**Subject: Application regarding {about}**")
        P("Respected Sir/Madam,")
        P(f"I, [Your Name], resident of [Address], respectfully submit this "
          f"application regarding {about}. " + (points[0] if points else ""))
        P("I humbly request you to kindly consider my application and do the "
          "needful at the earliest. I shall be highly obliged.")
        P("Thanking you,\nYours faithfully,\n\n(Signature)\n[Your Name]\n"
          "[Address]\nMobile: [+91 XXXXX XXXXX]")
        P("**Enclosures:**")
        L(["Copy of Aadhaar card", "[Supporting document]"], "numbered")
    elif template == "invoice":
        doc_title = title or "Tax Invoice"
        subtitle = "[Your Business Name] · GSTIN: [GSTIN] · [Address]"
        KV([["Invoice No.", "INV-[0001]"], ["Invoice date", date],
            ["Due date", "[Due date]"], ["Bill to", "[Customer name, address]"],
            ["Place of supply", "[State]"]])
        T(["#", "Description", "HSN/SAC", "Qty", "Rate (₹)", "Amount (₹)"],
          [["1", f"{about[:60]}", "[HSN]", "1", "1,000.00", "1,000.00"],
           ["2", "[Item / service]", "[HSN]", "2", "500.00", "1,000.00"]])
        T(["Summary", "Amount (₹)"],
          [["Subtotal", "2,000.00"], ["CGST @ 9%", "180.00"],
           ["SGST @ 9%", "180.00"], ["**Total**", "**2,360.00**"]])
        P("**Amount in words:** Rupees Two Thousand Three Hundred Sixty Only")
        KV([["Bank", "[Bank name]"], ["Account no.", "[Account]"],
            ["IFSC", "[IFSC]"], ["UPI", "[upi-id@bank]"]])
        H("Terms")
        L(["Payment due within 15 days.", "Goods once sold will not be taken back."])
    elif template == "meeting_minutes":
        doc_title = title or f"Minutes of meeting — {about}"
        KV([["Date", date], ["Time", "[Start] – [End]"], ["Venue / link", "[Venue]"],
            ["Chairperson", "[Name]"], ["Minutes by", "[Name]"]])
        H("Attendees")
        L(["[Name, role]", "[Name, role]", "[Name, role]"])
        H("Agenda")
        L([f"Discussion on {about}", "Updates from each team", "Any other business"],
          "numbered")
        H("Discussion")
        P(points[0] if points else f"The team discussed {about}, the current status "
          f"and the open questions.")
        H("Decisions")
        L(["[Decision 1]", "[Decision 2]"])
        H("Action items")
        T(["Action", "Owner", "Due date", "Status"],
          [["[Action 1]", "[Name]", "[Date]", "Open"],
           ["[Action 2]", "[Name]", "[Date]", "Open"]])
        H("Next meeting")
        P("[Date, time and venue]")
    return Doc(title=doc_title, template=template, language=language,
               subtitle=subtitle, date=date, blocks=B, source="template")
