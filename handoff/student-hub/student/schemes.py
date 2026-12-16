"""Rule-based scholarship / government scheme matcher with explanations."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from .profile import STATES, clean_profile, income_upper

DATA = Path(__file__).resolve().parent / "data" / "schemes.json"


@lru_cache(maxsize=1)
def load_schemes() -> tuple:
    return tuple(json.loads(DATA.read_text(encoding="utf-8"))["schemes"])


def _match_one(s: dict, p: dict) -> dict:
    reasons: list[str] = []
    missing: list[str] = []
    ok = True
    # State
    if s.get("state"):
        if not p.get("state"):
            missing.append("state")
        elif p["state"] != s["state"]:
            ok = False
            reasons.append(f"Only for {STATES.get(s['state'], s['state'])} students")
        else:
            reasons.append(f"You live in {STATES[s['state']]}")
    # Category
    cats = s.get("categories") or ["any"]
    if "any" not in cats:
        if not p.get("category"):
            missing.append("category")
        elif p["category"] not in cats:
            ok = False
            reasons.append("For " + ", ".join(cats) + " students")
        else:
            reasons.append(f"Open to {p['category']} students")
    # Gender
    if s.get("gender") == "female":
        if not p.get("gender"):
            missing.append("gender")
        elif p["gender"] != "female":
            ok = False
            reasons.append("Only for girl students")
        else:
            reasons.append("For girl students")
    # Disability
    if s.get("disability"):
        if "disability" not in p:
            missing.append("disability")
        elif not p["disability"]:
            ok = False
            reasons.append("Only for students with a disability")
        else:
            reasons.append("For students with a disability")
    # Level
    levels = s.get("levels") or []
    if levels:
        if not p.get("level"):
            missing.append("class / degree")
        elif p["level"] not in levels:
            ok = False
            reasons.append("Not for your class / course level")
        else:
            reasons.append("Matches your class / course")
    # Income
    limit = s.get("income_max_lakh")
    if limit is not None:
        upper = income_upper(p)
        if not p.get("income_band"):
            missing.append("family income")
        elif upper is None or upper > limit:
            ok = False
            reasons.append(f"Family income limit is Rs {limit:g} lakh")
        else:
            reasons.append(f"Your family income is within Rs {limit:g} lakh")
    elif s.get("income_rule") is None and not s.get("verified"):
        reasons.append("Income limit: check the portal")
    status = "not_eligible" if not ok else ("check" if missing or not s.get("verified") else "eligible")
    return {
        "id": s["id"], "name": s["name"], "status": status, "reasons": reasons,
        "missing": missing, "portal": s["portal"], "source": s["source"],
        "verified": bool(s.get("verified")), "last_verified": s.get("last_verified"),
        "amount": s.get("amount") or "check portal", "deadline": s.get("deadline") or "check portal",
        "summary": s.get("summary", ""), "level": s.get("level"), "state": s.get("state"),
    }


_ORDER = {"eligible": 0, "check": 1, "not_eligible": 2}


def match_schemes(profile, include_ineligible: bool = False) -> list[dict]:
    p = clean_profile(profile)
    rows = [_match_one(s, p) for s in load_schemes()]
    if not include_ineligible:
        rows = [r for r in rows if r["status"] != "not_eligible"]
    rows.sort(key=lambda r: (_ORDER[r["status"]], r["level"] != "state", r["name"]))
    return rows


def find_scheme(text: str):
    t = (text or "").lower()
    for s in load_schemes():
        words = [w for w in s["name"].lower().replace("(", " ").split() if len(w) > 4]
        if s["id"].replace("_", " ") in t or (words and sum(w in t for w in words) >= 2):
            return s
    return None
