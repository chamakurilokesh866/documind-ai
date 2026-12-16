#!/usr/bin/env python3
"""Import official counselling cutoffs (CSV) into rag/student/data/cutoffs.json.

Usage:
  python scripts/import_cutoffs.py josaa_2025_r6.csv --exam "JoSAA" --year 2025 \
      --round 6 --source "https://josaa.admissions.nic.in/..." [--replace]

CSV columns (header names, case-insensitive; JoSAA ORCR export names work):
  Institute, Academic Program Name (or Program), Quota, Seat Type, Gender,
  Opening Rank, Closing Rank
Rows with non-numeric ranks (e.g. preparatory "P" ranks) are skipped.
Only import files you downloaded from the official site; --source is required.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "rag" / "student" / "data" / "cutoffs.json"
ALIASES = {
    "institute": ("institute", "college", "institute name"),
    "program": ("academic program name", "program", "course", "branch"),
    "quota": ("quota",),
    "seat_type": ("seat type", "category", "seat_type"),
    "gender": ("gender",),
    "opening_rank": ("opening rank", "opening_rank", "or"),
    "closing_rank": ("closing rank", "closing_rank", "cr"),
}


def _col(header: list[str], key: str):
    low = [h.strip().lower() for h in header]
    for a in ALIASES[key]:
        if a in low:
            return low.index(a)
    return None


def _rank(v: str):
    v = (v or "").strip().replace(",", "")
    return int(float(v)) if v.replace(".", "", 1).isdigit() else None


def parse_csv(path, exam: str, year: int, rnd: int, source: str) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.reader(fh)
        header = next(reader)
        idx = {k: _col(header, k) for k in ALIASES}
        missing = [k for k, v in idx.items() if v is None and k != "quota"]
        if missing:
            raise SystemExit(f"CSV is missing columns: {', '.join(missing)}")
        rows = []
        for rec in reader:
            if not rec or len(rec) < len(header):
                continue
            o, c = _rank(rec[idx["opening_rank"]]), _rank(rec[idx["closing_rank"]])
            if o is None or c is None:
                continue
            rows.append({"exam": exam, "year": year, "round": rnd,
                         "institute": rec[idx["institute"]].strip(),
                         "program": rec[idx["program"]].strip(),
                         "quota": rec[idx["quota"]].strip() if idx["quota"] is not None else "",
                         "seat_type": rec[idx["seat_type"]].strip(),
                         "gender": rec[idx["gender"]].strip(),
                         "opening_rank": o, "closing_rank": c, "source": source})
        return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("csv")
    ap.add_argument("--exam", required=True)
    ap.add_argument("--year", type=int, required=True)
    ap.add_argument("--round", type=int, required=True)
    ap.add_argument("--source", required=True, help="Official URL the CSV came from")
    ap.add_argument("--replace", action="store_true", help="Replace existing rows for this exam+year")
    ap.add_argument("--out", default=str(DATA))
    a = ap.parse_args(argv)
    if not a.source.startswith("https://"):
        raise SystemExit("--source must be the official https URL")
    new = parse_csv(a.csv, a.exam, a.year, a.round, a.source)
    out = Path(a.out)
    data = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {"rows": []}
    rows = data.get("rows", [])
    if a.replace:
        rows = [r for r in rows if not (r["exam"] == a.exam and r["year"] == a.year)]
    rows.extend(new)
    data["rows"] = rows
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Imported {len(new)} rows -> {out} (total {len(rows)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
