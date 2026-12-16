#!/usr/bin/env python3
"""Review user corrections before Documind learns them.

  python scripts/review_feedback.py list              # pending corrections
  python scripts/review_feedback.py approve <id> ...  # becomes a learned answer + SFT row
  python scripts/review_feedback.py reject  <id> ...  # never used

Works on the same store as the app (Supabase when SUPABASE_URL and
SUPABASE_SERVICE_ROLE_KEY are set, else data/learning/*.jsonl).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rag.learning.service import LearningService  # noqa: E402


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] not in ("list", "approve", "reject"):
        print(__doc__)
        return 2
    service = LearningService()
    if argv[0] == "list":
        pending = [r for r in service.feedback_rows()
                   if r.get("correction") and (r.get("status") or "pending") == "pending"]
        for r in pending:
            print(f"{r['id']}  [{r.get('language') or '?'}]  Q: {str(r.get('question'))[:100]}")
            print(f"    model : {str(r.get('answer'))[:160]}")
            print(f"    user  : {str(r.get('correction'))[:160]}")
        print(f"{len(pending)} pending correction(s)")
        return 0
    status = "approved" if argv[0] == "approve" else "rejected"
    for row_id in argv[1:]:
        service.review(row_id, status)
        print(f"{row_id}: {status}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
