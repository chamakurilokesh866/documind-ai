"""Learned answers: the online (no retraining) half of the learning loop.

Built from consented feedback rows:

* An answer that users upvoted (net votes >= LEARNING_MIN_UPVOTES, default 1)
  or a correction that was approved becomes a *learned answer* for that
  question. When a new question is close enough to it (token overlap
  >= LEARNING_MATCH_THRESHOLD, default 0.6) the learned answer is injected
  at the top of the retrieval results as the source "learned-answers", so
  the normal grounded-answer path (LLM or extractive, with a citation)
  uses it.
* Chunks cited by downvoted answers are demoted (score x 0.6 per net
  downvote, floor x 0.3) for similar questions, and a learned answer that
  later collects more downvotes than upvotes is dropped.
* Corrections are user-written text, so they stay "pending" until approved
  (scripts/review_feedback.py) unless LEARNING_AUTO_APPROVE_CORRECTIONS=1.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field, replace

from ..ingest import Chunk
from ..retrieval import SearchResult
from ..text import tokenize
from ..perf.cache import normalize_question

LEARNED_SOURCE = "learned-answers"


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, "").strip() or default)
    except ValueError:
        return default


def min_upvotes() -> int:
    return max(1, int(_env_float("LEARNING_MIN_UPVOTES", 1)))


def match_threshold() -> float:
    return max(0.3, min(1.0, _env_float("LEARNING_MATCH_THRESHOLD", 0.6)))


def auto_approve_corrections() -> bool:
    return os.environ.get("LEARNING_AUTO_APPROVE_CORRECTIONS", "0").strip() == "1"


def _tokens(text: str) -> set[str]:
    return set(tokenize(text or ""))


def jaccard(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


@dataclass
class _Group:
    question: str
    qnorm: str
    qtokens: set
    language: str = ""
    # answer_norm -> {"text", "votes": {voter: +1/-1}, "sources": set}
    answers: dict = field(default_factory=dict)
    corrections: list = field(default_factory=list)  # (created_at, text, status)
    down_chunks: dict = field(default_factory=dict)  # chunk_id -> net downs


@dataclass
class LearnedEntry:
    question: str
    answer: str
    qtokens: set
    tokens: set
    kind: str  # "upvoted" | "correction"
    votes: int
    language: str = ""

    def chunk(self, n: int) -> Chunk:
        return Chunk(
            chunk_id=f"{LEARNED_SOURCE}::{n}", source=LEARNED_SOURCE,
            title="Learned answers (verified by users)",
            heading=self.question[:160], text=self.answer, index=n,
            metadata={"kind": "learned", "learned_kind": self.kind,
                      "votes": self.votes})


class LearnedIndex:
    def __init__(self, rows: list[dict]):
        self.groups: dict[str, _Group] = {}
        self.entries: list[LearnedEntry] = []
        self._build(rows)

    # -- build --------------------------------------------------------------
    def _build(self, rows: list[dict]) -> None:
        approve_all = auto_approve_corrections()
        for row in rows:
            if not row.get("consent") or row.get("status") == "rejected":
                continue
            question = str(row.get("question") or "").strip()
            answer = str(row.get("answer") or "").strip()
            if not question:
                continue
            qnorm = row.get("question_norm") or normalize_question(question)
            group = self.groups.get(qnorm)
            if group is None:
                group = self.groups[qnorm] = _Group(
                    question=question, qnorm=qnorm, qtokens=_tokens(question),
                    language=str(row.get("language") or ""))
            voter = row.get("voter") or row.get("id")
            rating = row.get("rating")
            sign = 1 if rating == "up" else -1 if rating == "down" else 0
            if answer and sign:
                anorm = normalize_question(answer, drop_filler=False)[:2000]
                slot = group.answers.setdefault(
                    anorm, {"text": answer, "votes": {}, "sources": set()})
                slot["votes"][voter] = sign  # latest vote per voter wins
                for src in row.get("sources") or []:
                    cid = src.get("chunk_id") if isinstance(src, dict) else None
                    if cid:
                        slot["sources"].add(str(cid))
            correction = str(row.get("correction") or "").strip()
            if correction:
                status = row.get("status") or "pending"
                if status == "approved" or approve_all:
                    group.corrections.append(
                        (str(row.get("created_at") or ""), correction))
        for group in self.groups.values():
            best = None
            for slot in group.answers.values():
                net = sum(slot["votes"].values())
                if net < 0:
                    for cid in slot["sources"]:
                        group.down_chunks[cid] = group.down_chunks.get(cid, 0) - net
                if net >= min_upvotes() and (best is None or net > best[0]):
                    best = (net, slot["text"])
            if group.corrections:
                group.corrections.sort()
                text = group.corrections[-1][1]
                self.entries.append(LearnedEntry(
                    group.question, text, group.qtokens,
                    group.qtokens | _tokens(text), "correction",
                    best[0] if best else 0, group.language))
            elif best is not None:
                self.entries.append(LearnedEntry(
                    group.question, best[1], group.qtokens,
                    group.qtokens | _tokens(best[1]), "upvoted", best[0],
                    group.language))

    # -- query --------------------------------------------------------------
    def stats(self) -> dict:
        return {"questions": len(self.groups),
                "learned_answers": len(self.entries),
                "demoted_chunks": sum(len(g.down_chunks)
                                      for g in self.groups.values())}

    def has_demotions(self) -> bool:
        return any(g.down_chunks for g in self.groups.values())

    def best_match(self, query: str) -> tuple[LearnedEntry, float, int] | None:
        qtok = _tokens(query)
        best = None
        for n, entry in enumerate(self.entries):
            sim = jaccard(qtok, entry.qtokens)
            if sim >= match_threshold() and (best is None or sim > best[1]):
                best = (entry, sim, n)
        return best

    def apply(self, query: str, results: list[SearchResult],
              top_k: int) -> list[SearchResult]:
        """Demote downvoted chunks, then put a matching learned answer first."""
        if not self.groups:
            return results
        qtok = _tokens(query)
        penalties: dict[str, float] = {}
        for group in self.groups.values():
            if not group.down_chunks or jaccard(qtok, group.qtokens) < 0.5:
                continue
            for cid, downs in group.down_chunks.items():
                factor = max(0.3, 0.6 ** downs)
                penalties[cid] = min(penalties.get(cid, 1.0), factor)
        out = list(results)
        if penalties:
            out = [replace(r, score=r.score * penalties[r.chunk.chunk_id])
                   if r.chunk.chunk_id in penalties else r for r in out]
            out.sort(key=lambda r: r.score, reverse=True)
        match = self.best_match(query)
        if match is not None:
            entry, sim, n = match
            top = max([r.score for r in out] or [1.0])
            matched = tuple(sorted(qtok & entry.tokens))
            learned = SearchResult(
                chunk=entry.chunk(n), score=top * 1.25 + 1e-6,
                bm25_score=10.0 * sim, tfidf_score=sim, bm25_rank=1,
                tfidf_rank=1, matched_terms=matched)
            out = [learned] + [r for r in out
                               if r.chunk.source != LEARNED_SOURCE]
        return out[:top_k]
