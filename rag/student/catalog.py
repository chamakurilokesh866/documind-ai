"""Exam catalogue, study planner and link cards (official links only).

No exam dates are hardcoded: the user enters the date (from the official
notice), and reminders are stored only in the browser.
"""

from __future__ import annotations

from datetime import date, timedelta

EXAMS = [
    {"id": "jee", "name": "JEE Main / Advanced", "url": "https://jeemain.nta.nic.in/", "by": "NTA"},
    {"id": "neet", "name": "NEET-UG", "url": "https://neet.nta.nic.in/", "by": "NTA"},
    {"id": "cuet", "name": "CUET-UG", "url": "https://cuet.nta.nic.in/", "by": "NTA"},
    {"id": "upsc", "name": "UPSC Civil Services", "url": "https://upsc.gov.in/", "by": "UPSC"},
    {"id": "ssc", "name": "SSC (CGL, CHSL, MTS, GD)", "url": "https://ssc.gov.in/", "by": "SSC"},
    {"id": "banking", "name": "Banking (IBPS PO/Clerk, SBI)", "url": "https://www.ibps.in/", "by": "IBPS"},
    {"id": "tspsc", "name": "Telangana PSC (Groups)", "url": "https://www.tspsc.gov.in/", "by": "TSPSC"},
    {"id": "appsc", "name": "Andhra Pradesh PSC (Groups)", "url": "https://psc.ap.gov.in/", "by": "APPSC"},
    {"id": "cbse", "name": "CBSE Class 10 / 12 boards", "url": "https://www.cbse.gov.in/", "by": "CBSE"},
    {"id": "gate", "name": "GATE", "url": "https://gate2026.iitg.ac.in/", "by": "IIT (organising)"},
]
EXAM_ALIASES = {"jee": ("jee", "iit", "जेईई", "జేఈఈ"), "neet": ("neet", "नीट", "నీట్"),
                "upsc": ("upsc", "ias", "civil services", "यूपीएससी", "యూపీఎస్సీ"),
                "ssc": ("ssc", "cgl", "chsl"), "banking": ("bank", "ibps", "sbi po"),
                "cuet": ("cuet",), "tspsc": ("tspsc", "tgpsc", "group 1", "group 2"),
                "appsc": ("appsc",), "cbse": ("cbse", "board exam", "बोर्ड"), "gate": ("gate",)}

LINKS = {
    "internship": {
        "title": "Internships & jobs (official and trusted portals)",
        "items": [
            {"name": "AICTE Internship Portal", "url": "https://internship.aicte-india.org/"},
            {"name": "PM Internship Scheme", "url": "https://pminternship.mca.gov.in/"},
            {"name": "National Career Service (NCS)", "url": "https://www.ncs.gov.in/"},
            {"name": "Internshala", "url": "https://internshala.com/"},
            {"name": "LinkedIn Jobs", "url": "https://www.linkedin.com/jobs/"},
        ],
        "tips": ["Never pay a fee to get an internship or job offer.",
                 "Make your resume and cover letter in Studio (buttons below)."],
        "studio": [{"label": "Resume", "template": "resume"}, {"label": "Cover letter", "template": "cover_letter"}],
    },
    "abroad": {
        "title": "Study abroad checklist",
        "items": [
            {"name": "DAAD (study in Germany)", "url": "https://www.daad.de/en/"},
            {"name": "German Missions in India (student visa)", "url": "https://india.diplo.de/"},
            {"name": "UK student visa (gov.uk)", "url": "https://www.gov.uk/student-visa"},
            {"name": "US student visa (travel.state.gov)", "url": "https://travel.state.gov/content/travel/en/us-visas/study.html"},
            {"name": "Canada study permit", "url": "https://www.canada.ca/en/immigration-refugees-citizenship/services/study-canada.html"},
            {"name": "MEA passport services", "url": "https://www.passportindia.gov.in/"},
        ],
        "tips": ["Shortlist courses and check entry requirements on the university site.",
                 "Plan language / aptitude tests (IELTS/TOEFL, GRE/GMAT, German as required).",
                 "Prepare SOP, LORs, transcripts, passport and proof of funds (e.g. blocked account for Germany).",
                 "Book the visa appointment early from the official embassy site only.",
                 "Use the cost calculator with figures from the university and embassy pages."],
        "studio": [{"label": "SOP draft", "template": "letter_formal", "prompt": "Statement of purpose for a master's application"},
                   {"label": "LOR draft", "template": "letter_formal", "prompt": "Letter of recommendation from my professor"}],
    },
    "career": {
        "title": "Career roadmap (free courses first)",
        "items": [
            {"name": "SWAYAM (free govt courses)", "url": "https://swayam.gov.in/"},
            {"name": "NPTEL", "url": "https://nptel.ac.in/"},
            {"name": "Skill India Digital Hub", "url": "https://www.skillindiadigital.gov.in/"},
        ],
        "tips": ["1. Pick one goal role and list its top 5 skills.",
                 "2. Learn fundamentals free on SWAYAM / NPTEL (certificates optional).",
                 "3. Build 2-3 small projects and put them on GitHub or a portfolio.",
                 "4. Do one internship (AICTE / PM Internship Scheme).",
                 "5. Resume + applications every week; practise interviews."],
        "studio": [{"label": "Resume", "template": "resume"}],
    },
}


def find_exam(text: str):
    t = (text or "").lower()
    for eid, words in EXAM_ALIASES.items():
        if any(w in t for w in words):
            return next(e for e in EXAMS if e["id"] == eid)
    return None


def study_plan(exam_date: str, hours_per_day: float = 4, today: str | None = None,
               subjects=None) -> dict:
    """Phase plan to the exam date: learn 60%, revise 25%, mocks 15%."""
    try:
        end = date.fromisoformat(exam_date)
        start = date.fromisoformat(today) if today else date.today()
    except (TypeError, ValueError):
        return {"error": "Enter the exam date as YYYY-MM-DD (from the official notice)."}
    days = (end - start).days
    if days < 1:
        return {"error": "The exam date must be in the future."}
    try:
        hours = max(0.5, min(16.0, float(hours_per_day)))
    except (TypeError, ValueError):
        hours = 4.0
    subs = [str(s)[:40] for s in (subjects or []) if str(s).strip()][:12] or ["Subject 1", "Subject 2", "Subject 3"]
    learn = max(1, round(days * 0.6)) if days >= 5 else max(0, days - 2)
    mocks = max(1, round(days * 0.15)) if days >= 3 else 0
    revise = max(0, days - learn - mocks)
    phases = [("Learn", learn), ("Revise", revise), ("Mock tests", mocks)]
    plan, cur = [], start
    for name, n in phases:
        for i in range(n):
            day = cur + timedelta(days=i)
            subj = subs[(day - start).days % len(subs)]
            task = {"Learn": f"Study {subj}: new topics + notes",
                    "Revise": f"Revise {subj}: flashcards + previous papers",
                    "Mock tests": "Full mock test, then analyse mistakes"}[name]
            plan.append({"date": day.isoformat(), "phase": name, "task": task, "hours": hours})
        cur += timedelta(days=n)
    return {"days": days, "hours_per_day": hours, "phases": [{"name": n, "days": d} for n, d in phases],
            "plan": plan, "total_hours": round(days * hours, 1)}
