"""Learning service: consent-gated feedback + conversation logging.

Privacy rules (enforced here, not in the browser):
* Nothing textual is stored unless the request says consent=true (the UI
  only sends that after the user accepted the notice) and privacy mode is
  off. Without consent a thumbs-down still evicts the cached answer for
  this server process, but no question/answer text is kept.
* Every stored string is PII-scrubbed (rag/learning/pii.py) first.
* Voters are stored as a salted hash, never as the raw user/session id.

Env:
  LEARNING_ENABLED           1 (default) / 0
  LEARNING_REFRESH_SECONDS   learned-index refresh for Supabase (default 120)
  LEARNING_SALT              optional salt for voter hashes
"""
from __future__ import annotations

import hashlib
import os
import threading
import time
import uuid
from datetime import datetime, timezone

from ..perf.cache import normalize_question
from .learned import LearnedIndex
from .pii import scrub
from .store import backend_from_env

REASONS = {"helpful", "accurate", "wrong", "too_long", "too_short",
           "not_helpful", "image_irrelevant", "unclear", "wrong_script",
           "other", "outdated", "wrong_language"}
MAX_TEXT = 8000
MAX_CORRECTION = 4000


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _salt() -> str:
    return os.environ.get("LEARNING_SALT", "documind-learning-v1")


def voter_hash(*parts) -> str | None:
    raw = "|".join(str(p) for p in parts if p not in (None, ""))
    if not raw:
        return None
    return hashlib.sha256((_salt() + "|" + raw).encode()).hexdigest()[:24]


def enabled() -> bool:
    return os.environ.get("LEARNING_ENABLED", "1").strip() != "0"


class LearningService:
    def __init__(self, backend=None):
        self.backend = backend or backend_from_env()
        self._index: LearnedIndex | None = None
        self._index_version = None
        self._index_at = 0.0
        self._lock = threading.Lock()
        self._refreshing = False

    # -- validation ---------------------------------------------------------
    @staticmethod
    def _validate(payload) -> tuple[dict | None, tuple[int, dict] | None]:
        if not isinstance(payload, dict):
            return None, (400, {"error": "Request body must be a JSON object."})
        rating = str(payload.get("rating") or "").lower()
        rating = {"like": "up", "dislike": "down", "up": "up",
                  "down": "down"}.get(rating)
        if rating is None:
            return None, (400, {"error": "Field 'rating' must be like or dislike."})
        reason = str(payload.get("reason") or "").lower()
        if reason and reason not in REASONS:
            return None, (400, {"error": "Unknown feedback reason."})
        question = str(payload.get("question") or "").strip()
        answer = str(payload.get("answer") or "").strip()
        if not question or not answer:
            return None, (400, {"error": "Fields 'question' and 'answer' are required."})
        correction = payload.get("correction")
        if correction is not None and not isinstance(correction, str):
            return None, (400, {"error": "Field 'correction' must be a string."})
        correction = (correction or "").strip()
        if len(correction) > MAX_CORRECTION:
            return None, (400, {"error": f"Correction is too long (max {MAX_CORRECTION} characters)."})
        sources = []
        for src in (payload.get("sources") or [])[:10] \
                if isinstance(payload.get("sources"), list) else []:
            if isinstance(src, dict):
                sources.append({
                    "source": str(src.get("source") or "")[:200],
                    "chunk_id": str(src.get("chunk_id") or "")[:200]})
        return {
            "rating": rating, "reason": reason,
            "question": question[:MAX_TEXT], "answer": answer[:MAX_TEXT],
            "correction": correction,
            "consent": payload.get("consent") is True
            and payload.get("privacy_mode") is not True,
            "language": str(payload.get("language") or "")[:12],
            "mode": str(payload.get("mode") or "")[:40],
            "agent": str(payload.get("agent") or "")[:60],
            "session_id": str(payload.get("session_id") or "")[:64],
            "sources": sources,
        }, None

    # -- writes -------------------------------------------------------------
    def record_feedback(self, payload, user_id=None, *, legacy=None
                        ) -> tuple[int, dict]:
        clean, error = self._validate(payload)
        if error:
            return error
        qnorm = normalize_question(clean["question"])
        if not enabled() or not clean["consent"]:
            return 200, {"ok": True, "stored": "rating_only",
                         "learning": "off" if not enabled() else "no_consent",
                         "question_norm": qnorm}
        question = scrub(clean["question"])
        answer = scrub(clean["answer"])
        correction = scrub(clean["correction"]) if clean["correction"] else ""
        row = {
            "id": str(uuid.uuid4()), "created_at": _now_iso(),
            "voter": voter_hash(user_id or "", clean["session_id"]),
            "rating": clean["rating"], "reason": clean["reason"] or None,
            "question": question, "question_norm": normalize_question(question),
            "answer": answer, "correction": correction or None,
            "language": clean["language"] or None, "mode": clean["mode"] or None,
            "agent": clean["agent"] or None, "sources": clean["sources"],
            "consent": True,
            "status": "pending" if correction else "auto",
        }
        self.backend.append("feedback", row)
        if legacy is not None:
            # v13 DPO/SFT export keeps working, on scrubbed text only.
            try:
                legacy({"rating": "like" if clean["rating"] == "up" else "dislike",
                        "reason": clean["reason"] if clean["reason"] in {
                            "helpful", "accurate", "wrong", "too_long",
                            "too_short", "not_helpful", "image_irrelevant",
                            "unclear", "wrong_script", "other"} else "",
                        "question": question, "answer": answer,
                        "agent": clean["agent"]}, user_id)
            except Exception:
                pass
        self.invalidate()
        return 200, {"ok": True, "stored": "feedback", "id": row["id"],
                     "status": row["status"],
                     "question_norm": row["question_norm"]}

    def log_turn(self, *, question: str, answer: str, consent: bool,
                 user_id=None, session_id=None, mode=None, intent=None,
                 language=None, agent=None, sources=None) -> bool:
        if not enabled() or not consent or not question or not answer:
            return False
        row = {
            "id": str(uuid.uuid4()), "created_at": _now_iso(),
            "voter": voter_hash(user_id or "", session_id or ""),
            "question": scrub(question[:MAX_TEXT]),
            "answer": scrub(answer[:MAX_TEXT]),
            "mode": (mode or None), "intent": (intent or None),
            "language": (language or None), "agent": (agent or None),
            "sources": [str(s)[:200] for s in (sources or [])][:10],
            "consent": True,
        }
        self.backend.append("conversations", row)
        return True

    def review(self, row_id: str, status: str) -> bool:
        if status not in ("approved", "rejected", "pending"):
            raise ValueError("status must be approved, rejected or pending")
        ok = self.backend.set_status(row_id, status, _now_iso())
        self.invalidate()
        return ok

    # -- reads --------------------------------------------------------------
    def feedback_rows(self) -> list[dict]:
        return self.backend.feedback_rows()

    def conversation_rows(self) -> list[dict]:
        return self.backend.read("conversations")

    def invalidate(self) -> None:
        with self._lock:
            self._index_version = None

    def _refresh_seconds(self) -> float:
        try:
            return max(5.0, float(os.environ.get(
                "LEARNING_REFRESH_SECONDS", "120")))
        except ValueError:
            return 120.0

    def _rebuild(self) -> None:
        try:
            index = LearnedIndex(self.backend.feedback_rows())
        except Exception:
            index = None
        with self._lock:
            self._index = index
            self._index_version = getattr(self.backend, "version", 0)
            self._index_at = time.monotonic()
            self._refreshing = False

    def learned_index(self) -> LearnedIndex | None:
        if not enabled():
            return None
        with self._lock:
            version = getattr(self.backend, "version", 0)
            fresh = (self._index_version == version and
                     (self.backend.name == "local" or
                      time.monotonic() - self._index_at < self._refresh_seconds()))
            if fresh:
                return self._index
            background = (self.backend.name != "local"
                          and self._index_at > 0)
            if background:
                if not self._refreshing:
                    self._refreshing = True
                    threading.Thread(target=self._rebuild, daemon=True).start()
                return self._index
        self._rebuild()
        return self._index

    def stats(self) -> dict:
        index = self.learned_index()
        return {"enabled": enabled(), "backend": self.backend.name,
                **(index.stats() if index else {"questions": 0,
                                                  "learned_answers": 0,
                                                  "demoted_chunks": 0})}


_SERVICE: LearningService | None = None
_SERVICE_LOCK = threading.Lock()


def get_service() -> LearningService:
    global _SERVICE
    with _SERVICE_LOCK:
        if _SERVICE is None:
            _SERVICE = LearningService()
        return _SERVICE


def reset_service(service: LearningService | None = None) -> None:
    """Tests / env changes: drop (or replace) the process-wide service."""
    global _SERVICE
    with _SERVICE_LOCK:
        _SERVICE = service
