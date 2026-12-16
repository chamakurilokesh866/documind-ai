"""College predictor from official published cutoffs (closing ranks).

Data rows live in data/cutoffs.json and are only ever added by
scripts/import_cutoffs.py from official downloads (JoSAA ORCR, MCC, state
counselling). This module never invents or extrapolates a cutoff: it
compares the user's rank with the published closing rank and labels the
result safe / moderate / reach. It is an estimate, not a guarantee.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data" / "cutoffs.json"
DISCLAIMER = ("Estimate, not a guarantee. Based only on last year's official closing ranks; "
              "cutoffs change every year and round. Always confirm on the official counselling site.")
SEAT_FOR_CATEGORY = {"GEN": "OPEN", "EWS": "EWS", "OBC": "OBC-NCL", "EBC": "OBC-NCL",
                     "DNT": "OBC-NCL", "SC": "SC", "ST": "ST", "Minority": "OPEN"}
REQUIRED = ("exam", "year", "round", "institute", "program", "quota", "seat_type",
            "gender", "opening_rank", "closing_rank", "source")


@lru_cache(maxsize=1)
def load_rows() -> tuple:
    try:
        return tuple(json.loads(DATA.read_text(encoding="utf-8")).get("rows", []))
    except (OSError, ValueError):
        return ()


def band(rank: int, closing: int) -> str | None:
    """Lower rank is better. Margins are relative to the closing rank."""
    if rank <= closing * 0.8:
        return "safe"
    if rank <= closing:
        return "moderate"
    if rank <= closing * 1.15:
        return "reach"
    return None


def predict(rank, category: str = "GEN", gender: str = "any", exam: str | None = None,
            rows=None, limit: int = 30) -> dict:
    try:
        rank = int(rank)
    except (TypeError, ValueError):
        return {"error": "Enter your rank as a number.", "results": [], "disclaimer": DISCLAIMER}
    if rank <= 0:
        return {"error": "Rank must be 1 or more.", "results": [], "disclaimer": DISCLAIMER}
    data = load_rows() if rows is None else rows
    seat = SEAT_FOR_CATEGORY.get(category or "GEN", "OPEN")
    out = []
    for r in data:
        if exam and r.get("exam", "").lower() != exam.lower():
            continue
        if r.get("seat_type") != seat:
            continue
        g = (r.get("gender") or "").lower()
        if "female" in g and gender != "female":
            continue  # female-only supernumerary seats
        b = band(rank, int(r["closing_rank"]))
        if b:
            out.append({**r, "band": b})
    out.sort(key=lambda x: int(x["closing_rank"]))
    exams = sorted({r.get("exam", "") for r in data})
    return {"rank": rank, "seat_type": seat, "results": out[:limit], "total": len(out),
            "data_rows": len(data), "exams": exams, "disclaimer": DISCLAIMER,
            "note": None if data else ("No official cutoff data is loaded yet. Add it with "
                                        "scripts/import_cutoffs.py (see docs/student-hub.md).")}
