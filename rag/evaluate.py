"""Retrieval evaluation: Recall@k, MRR and abstention correctness."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .answer import answer_question
from .retrieval import HybridRetriever


@dataclass
class EvalRow:
    question: str
    language: str
    expected_source: str | None
    retrieved_sources: list[str]
    rank: int | None  # 1-based rank of first expected source, None if absent
    abstained: bool
    confidence: float


@dataclass
class EvalReport:
    rows: list[EvalRow]

    @property
    def answerable(self) -> list[EvalRow]:
        return [r for r in self.rows if r.expected_source]

    @property
    def out_of_corpus(self) -> list[EvalRow]:
        return [r for r in self.rows if not r.expected_source]

    def recall_at(self, k: int) -> float:
        rows = self.answerable
        if not rows:
            return 0.0
        hits = sum(1 for r in rows if r.rank is not None and r.rank <= k)
        return hits / len(rows)

    @property
    def mrr(self) -> float:
        rows = self.answerable
        if not rows:
            return 0.0
        return sum(1.0 / r.rank if r.rank else 0.0 for r in rows) / len(rows)

    @property
    def abstention_accuracy(self) -> float:
        rows = self.out_of_corpus
        if not rows:
            return 1.0
        return sum(1 for r in rows if r.abstained) / len(rows)

    @property
    def false_abstentions(self) -> int:
        return sum(1 for r in self.answerable if r.abstained)

    def to_dict(self) -> dict:
        return {
            "questions": len(self.rows),
            "answerable": len(self.answerable),
            "out_of_corpus": len(self.out_of_corpus),
            "recall_at_1": round(self.recall_at(1), 4),
            "recall_at_3": round(self.recall_at(3), 4),
            "mrr": round(self.mrr, 4),
            "abstention_accuracy": round(self.abstention_accuracy, 4),
            "false_abstentions": self.false_abstentions,
        }

    def format_table(self) -> str:
        lines = [
            f"{'#':>3}  {'Lang':<4} {'Expected source':<28} {'Rank':<5} "
            f"{'Conf':<6} Question",
            "-" * 110,
        ]
        for i, row in enumerate(self.rows, start=1):
            rank = str(row.rank) if row.rank else ("abstain" if row.abstained else "-")
            expected = row.expected_source or "(out of corpus)"
            question = row.question
            if len(question) > 52:
                question = question[:49] + "..."
            lines.append(
                f"{i:>3}  {row.language:<4} {expected:<28} {rank:<5} "
                f"{row.confidence:<6.2f} {question}"
            )
        metrics = self.to_dict()
        lines += [
            "-" * 110,
            f"Recall@1: {metrics['recall_at_1']:.3f}   "
            f"Recall@3: {metrics['recall_at_3']:.3f}   "
            f"MRR: {metrics['mrr']:.3f}   "
            f"Abstention accuracy: {metrics['abstention_accuracy']:.3f} "
            f"({len(self.out_of_corpus)} out-of-corpus)   "
            f"False abstentions: {self.false_abstentions}",
        ]
        return "\n".join(lines)


def load_questions(path: str | Path) -> list[dict]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(payload, dict):
        return list(payload.get("questions", []))
    return list(payload)


def run_evaluation(
    retriever: HybridRetriever, questions: list[dict], *, top_k: int = 5
) -> EvalReport:
    rows: list[EvalRow] = []
    for item in questions:
        question = str(item["question"])
        expected = item.get("expected_source") or None
        source_filter = item.get("source_filter") or None
        results = retriever.search(question, top_k=top_k, source=source_filter)
        sources = [r.chunk.source for r in results]
        rank = None
        if expected:
            for position, source in enumerate(sources, start=1):
                if source == expected:
                    rank = position
                    break
        # Abstention is judged through the real answering path (extractive,
        # no LLM) so the metric reflects shipped behaviour.
        answer = answer_question(
            retriever, question, top_k=top_k, use_llm=False, source=source_filter
        )
        rows.append(
            EvalRow(
                question=question,
                language=str(item.get("language", "en")),
                expected_source=expected,
                retrieved_sources=sources,
                rank=rank,
                abstained=answer.abstained,
                confidence=answer.confidence,
            )
        )
    return EvalReport(rows=rows)
