"""Student profile: validated and normalised; never stored on the server.

The browser keeps the profile in localStorage (with a consent note and a
delete button) and sends it with each Student Hub request. Nothing is
persisted server-side unless a future opt-in sync uses the optional
Supabase table in supabase/migrations/20261216_student_hub.sql.
"""

from __future__ import annotations

LEVELS = ("class9", "class10", "class11", "class12", "diploma", "ug", "pg", "phd")
CATEGORIES = ("GEN", "EWS", "OBC", "EBC", "DNT", "SC", "ST", "Minority")
GENDERS = ("female", "male", "other")
INCOME_BANDS = {  # band id -> upper bound in lakh rupees per year
    "lt1": 1.0, "1to2_5": 2.5, "2_5to5": 5.0, "5to8": 8.0, "gt8": None,
}
STATES = {
    "AP": "Andhra Pradesh", "TS": "Telangana", "KA": "Karnataka", "TN": "Tamil Nadu",
    "KL": "Kerala", "MH": "Maharashtra", "GJ": "Gujarat", "RJ": "Rajasthan",
    "UP": "Uttar Pradesh", "BR": "Bihar", "WB": "West Bengal", "OD": "Odisha",
    "MP": "Madhya Pradesh", "PB": "Punjab", "HR": "Haryana", "DL": "Delhi",
    "AS": "Assam", "JH": "Jharkhand", "CG": "Chhattisgarh", "UK": "Uttarakhand",
    "HP": "Himachal Pradesh", "JK": "Jammu and Kashmir", "GA": "Goa", "OT": "Other / UT",
}


def clean_profile(raw) -> dict:
    """Keep only known fields with allowed values (unknown -> dropped)."""
    if not isinstance(raw, dict):
        return {}
    out: dict = {}
    def pick(key, allowed):
        v = raw.get(key)
        if isinstance(v, str) and v in allowed:
            out[key] = v
    pick("level", LEVELS)
    pick("category", CATEGORIES)
    pick("gender", GENDERS)
    pick("income_band", tuple(INCOME_BANDS))
    pick("state", tuple(STATES))
    if isinstance(raw.get("disability"), bool):
        out["disability"] = raw["disability"]
    for key in ("exams", "interests"):
        v = raw.get(key)
        if isinstance(v, list):
            out[key] = [str(x)[:40] for x in v if isinstance(x, (str, int))][:10]
    return out


def income_upper(profile: dict):
    """Upper bound of the income band in lakh (None = unknown or > 8 lakh)."""
    band = profile.get("income_band")
    return INCOME_BANDS.get(band) if band else None
