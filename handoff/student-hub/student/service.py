"""Student Hub request handlers (pure functions of the JSON payload)."""

from __future__ import annotations

import os
import threading
from datetime import date

from . import catalog, intent, predictor, schemes
from .profile import CATEGORIES, GENDERS, INCOME_BANDS, LEVELS, STATES, clean_profile

PRIVACY = ("Your profile stays in this browser only (localStorage). It is sent with a request "
           "just to compute matches and is never stored on our server. Delete it any time.")
SCHEME_DISCLAIMER = ("Eligibility shown is a guide from official sources. Amounts and deadlines "
                     "change every year: always confirm on the official portal before applying.")


def _env_int(name: str, default: int) -> int:
    try:
        return max(0, int(os.environ.get(name, default)))
    except ValueError:
        return default


def plan_config() -> dict:
    """Monetisation hooks (config only, no payments wired)."""
    return {
        "pro": os.environ.get("DOCUMIND_STUDENT_PRO", "").strip() == "1",
        "limits": {"predictor_per_day": _env_int("DOCUMIND_STUDENT_FREE_PREDICTIONS", 5),
                   "plans_per_day": _env_int("DOCUMIND_STUDENT_FREE_PLANS", 3)},
        "sponsored_enabled": os.environ.get("DOCUMIND_STUDENT_SPONSORED", "").strip() == "1",
        "upgrade_url": os.environ.get("DOCUMIND_STUDENT_UPGRADE_URL", "") or None,
    }


class Usage:
    """In-memory daily counters per user/client id (resets each day)."""

    def __init__(self):
        self._lock = threading.Lock()
        self._day = date.today()
        self._counts: dict = {}

    def take(self, who: str, feature: str, limit: int) -> bool:
        with self._lock:
            if date.today() != self._day:
                self._day, self._counts = date.today(), {}
            key = (who, feature)
            n = self._counts.get(key, 0)
            if n >= limit:
                return False
            self._counts[key] = n + 1
            return True


USAGE = Usage()


def _who(payload: dict, user) -> str:
    uid = getattr(user, "id", None) or (user.get("id") if isinstance(user, dict) else None)
    if uid:
        return f"u:{uid}"
    cid = payload.get("client_id")
    return f"c:{str(cid)[:64]}" if isinstance(cid, str) and cid else "anon"


def _limited(payload, user, feature: str, key: str):
    cfg = plan_config()
    if cfg["pro"]:
        return None
    if USAGE.take(_who(payload, user), feature, cfg["limits"][key]):
        return None
    return 429, {"error": "Free daily limit reached. Try again tomorrow or upgrade to Pro.",
                 "code": "student_limit", "upgrade": True, "limits": cfg["limits"]}


def meta() -> dict:
    cfg = plan_config()
    return {
        "levels": list(LEVELS), "categories": list(CATEGORIES), "genders": list(GENDERS),
        "income_bands": list(INCOME_BANDS), "states": STATES,
        "exams": catalog.EXAMS, "links": catalog.LINKS, "privacy": PRIVACY,
        "scheme_count": len(schemes.load_schemes()), "cutoff_rows": len(predictor.load_rows()),
        "predictor_disclaimer": predictor.DISCLAIMER, "scheme_disclaimer": SCHEME_DISCLAIMER,
        "plan": cfg,
        "sponsored": [] if not cfg["sponsored_enabled"] else [
            {"label": "Sponsored", "title": "Your ad here", "url": None}],
    }


def match(payload, user=None):
    if not isinstance(payload, dict):
        return 400, {"error": "JSON object required."}
    rows = schemes.match_schemes(payload.get("profile"), bool(payload.get("all")))
    return 200, {"results": rows, "disclaimer": SCHEME_DISCLAIMER,
                 "profile": clean_profile(payload.get("profile"))}


def predict(payload, user=None):
    if not isinstance(payload, dict):
        return 400, {"error": "JSON object required."}
    blocked = _limited(payload, user, "predict", "predictor_per_day")
    if blocked:
        return blocked
    prof = clean_profile(payload.get("profile"))
    out = predictor.predict(payload.get("rank"), payload.get("category") or prof.get("category", "GEN"),
                            payload.get("gender") or prof.get("gender", "any"), payload.get("exam") or None)
    return (400 if out.get("error") else 200), out


def plan(payload, user=None):
    if not isinstance(payload, dict):
        return 400, {"error": "JSON object required."}
    blocked = _limited(payload, user, "plan", "plans_per_day")
    if blocked:
        return blocked
    out = catalog.study_plan(payload.get("exam_date"), payload.get("hours_per_day", 4),
                             payload.get("today"), payload.get("subjects"))
    return (400 if out.get("error") else 200), out


def ask(payload, user=None):
    """Chat hook: detect a student intent and answer with a card (no LLM)."""
    if not isinstance(payload, dict) or not isinstance(payload.get("text"), str):
        return 400, {"error": "Field 'text' is required."}
    text = payload["text"]
    it = intent.detect(text)
    if not it:
        return 200, {"intent": None}
    kind = it["kind"]
    card: dict = {"kind": kind, "lang": it["lang"]}
    if kind == "schemes":
        found = schemes.find_scheme(text)
        card["results"] = ([schemes._match_one(found, clean_profile(payload.get("profile")))]
                           if found else schemes.match_schemes(payload.get("profile")))
        card["disclaimer"] = SCHEME_DISCLAIMER
        card["needs_profile"] = not clean_profile(payload.get("profile"))
    elif kind == "college":
        card["rank"] = it.get("rank")
        if it.get("rank"):
            status, res = predict({**payload, "rank": it["rank"]}, user)
            card["prediction"] = res
        card["disclaimer"] = predictor.DISCLAIMER
    elif kind == "plan":
        card["exam"] = catalog.find_exam(text)
        card["exams"] = catalog.EXAMS
    else:
        card.update(catalog.LINKS[kind])
    return 200, {"intent": it, "card": card}
