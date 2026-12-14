"""Grounded answering: extractive by default, optional LLM generation.

The default path never calls a network API. It composes an answer only
from sentences in the retrieved chunks, attaches inline citations, and
abstains when retrieval confidence is too low. If an OpenAI-compatible
API key is configured, generation is delegated to that endpoint with a
strictly grounded prompt; any failure falls back to the extractive path.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from .ingest import split_sentences
from .retrieval import HybridRetriever, SearchResult
from .text import SYNONYM_GROUPS, expand_query, is_fuzzy_match, normalize, tokenize

ABSTAIN_MESSAGE = (
    "I don't have that in the documents I can search, so I won't guess. "
    "Try asking about Werkstudent rules, applications and CVs, Berlin admin "
    "(Anmeldung, tax ID, health insurance), interviews, or the products "
    "Roledost, IQ Earners and Helloooo."
)

# Below this confidence the system abstains instead of answering.
CONFIDENCE_THRESHOLD = 0.32


@dataclass
class Citation:
    number: int
    source: str
    heading: str
    chunk_id: str
    dataset: str = ""
    row_id: int | None = None


@dataclass
class Answer:
    question: str
    text: str
    confidence: float
    abstained: bool
    citations: list[Citation] = field(default_factory=list)
    results: list[SearchResult] = field(default_factory=list)
    mode: str = "extractive"

    def to_dict(self) -> dict:
        return {
            "question": self.question,
            "answer": self.text,
            "confidence": round(self.confidence, 4),
            "abstained": self.abstained,
            "mode": self.mode,
            "citations": [
                {
                    "number": c.number,
                    "source": c.source,
                    "heading": c.heading,
                    "chunk_id": c.chunk_id,
                    "dataset": c.dataset,
                    "row_id": c.row_id,
                }
                for c in self.citations
            ],
            "retrieved": [
                {
                    "source": r.chunk.source,
                    "heading": r.chunk.heading,
                    "score": round(r.score, 6),
                    "bm25_score": round(r.bm25_score, 4),
                    "tfidf_score": round(r.tfidf_score, 4),
                    "matched_terms": list(r.matched_terms),
                    "phrase_boost": r.phrase_boost,
                    "fuzzy_terms": list(r.fuzzy_terms),
                    "text": r.chunk.text,
                }
                for r in self.results
            ],
        }


def confidence_score(question: str, results: list[SearchResult]) -> float:
    """Confidence in [0, 1] from query-term coverage and retrieval strength.

    Coverage uses the *original* question terms (before synonym expansion)
    matched against the top chunks, so an out-of-corpus question scores
    near zero even if a stray common word matches somewhere.
    """
    if not results:
        return 0.0
    original_terms = set(tokenize(question))
    if not original_terms:
        return 0.0
    expanded = set(expand_query(question))
    top = results[:3]
    matched_original: set[str] = set()
    matched_expanded: set[str] = set()
    for result in top:
        matched = set(result.matched_terms)
        matched_original |= original_terms & matched
        matched_expanded |= expanded & matched
    coverage = len(matched_original) / len(original_terms)
    # Effective coverage: an original term counts as covered when it or
    # any of its EN/DE synonyms matched, so a German question answered
    # from an English document is still a grounded match.
    groups = {
        normalize(term): {token for synonym in group for token in tokenize(synonym)}
        for group in SYNONYM_GROUPS
        for term in group
    }
    def _covered(term: str) -> bool:
        if term in matched_expanded or groups.get(term, set()) & matched_expanded:
            return True
        # A typo'd term counts as covered when a matched term is its
        # fuzzy correction (e.g. "anmeldng" -> "anmeldung"), mirroring
        # the retriever's fuzzy expansion.
        return any(is_fuzzy_match(term, matched) for matched in matched_expanded)

    covered = sum(1 for term in original_terms if _covered(term))
    effective_coverage = covered / len(original_terms)
    strength = min(results[0].tfidf_score * 2.0, 1.0)
    return round(
        0.60 * effective_coverage + 0.25 * coverage + 0.15 * strength, 4
    )


def _select_sentences(
    question: str, results: list[SearchResult], *, max_sentences: int = 4
) -> list[tuple[str, SearchResult]]:
    """Pick grounded sentences, rejecting clearly off-topic ones.

    A sentence is eligible when it overlaps the (expanded) query and,
    unless it comes from the top-ranked chunk, its query-term density
    is at least 0.30. That density gate is what stops long, list-like
    sentences from lower-ranked chunks (which mention many query words
    in passing) from entering an answer they do not belong in.
    """
    query_terms = set(expand_query(question))
    # Include terms the retriever actually matched, which carries fuzzy
    # typo corrections (werkstudnet -> werkstudent) into selection.
    for result in results:
        query_terms.update(result.matched_terms)
    original_terms = set(tokenize(question))
    scored: list[tuple[float, int, str, SearchResult]] = []
    fallback: list[tuple[float, int, str, SearchResult]] = []
    for rank, result in enumerate(results[:3]):
        for sentence in split_sentences(result.chunk.text):
            # FAQ records store "Question: ... Answer: ..."; the question
            # half is a prompt, never evidence, so it cannot be quoted
            # back as the answer.
            if sentence.lower().startswith(("question:", "frage:")):
                continue
            sentence_terms = set(tokenize(sentence))
            overlap_terms = query_terms & sentence_terms
            if not overlap_terms:
                continue
            density = len(overlap_terms) / max(len(sentence_terms), 1)
            # Original question terms weigh double; synonym-only hits
            # still count, but less.
            weighted = sum(
                2.0 if term in original_terms else 1.0 for term in overlap_terms
            )
            score = weighted + 2.0 * density - 0.8 * rank
            entry = (score, rank, sentence, result)
            fallback.append(entry)
            if len(overlap_terms) >= 2 and (rank == 0 or density >= 0.30):
                scored.append(entry)
    pool = scored or fallback
    pool.sort(key=lambda item: -item[0])
    chosen: list[tuple[str, SearchResult]] = []
    seen: set[str] = set()
    covered: set[str] = set()
    for _score, rank, sentence, result in pool:
        key = sentence.lower()
        if key in seen:
            continue
        # Greedy coverage: after the first sentence, only keep sentences
        # that cover query terms not already covered. This stops
        # off-topic filler from lower-ranked chunks entering the answer.
        sentence_terms = query_terms & set(tokenize(sentence))
        new_terms = sentence_terms - covered
        if chosen and not new_terms:
            continue
        if chosen and rank > 0 and len(new_terms) < 2:
            # A lower-ranked chunk must add real new information, not
            # repeat the top chunk with one extra keyword.
            continue
        seen.add(key)
        covered |= sentence_terms
        chosen.append((sentence, result))
        if len(chosen) >= max_sentences:
            break
    return chosen


def format_citations(citations: list[Citation]) -> str:
    lines = ["Sources:"]
    for citation in citations:
        label = citation.source
        if citation.heading:
            label += f" — {citation.heading}"
        if citation.row_id is not None:
            label += f" (row {citation.row_id})"
        lines.append(f"[{citation.number}] {label}")
    return "\n".join(lines)


def extractive_answer(
    question: str, results: list[SearchResult], confidence: float
) -> Answer:
    sentences = _select_sentences(question, results)
    if not sentences:
        return Answer(
            question=question,
            text=ABSTAIN_MESSAGE,
            confidence=confidence,
            abstained=True,
            results=results,
        )
    citations: list[Citation] = []
    by_chunk: dict[str, int] = {}
    parts: list[str] = []
    for sentence, result in sentences:
        chunk = result.chunk
        if chunk.chunk_id not in by_chunk:
            number = len(citations) + 1
            by_chunk[chunk.chunk_id] = number
            citations.append(
                Citation(
                    number=number,
                    source=chunk.source,
                    heading=chunk.heading,
                    chunk_id=chunk.chunk_id,
                    dataset=str(chunk.metadata.get("dataset", "")),
                    row_id=chunk.metadata.get("row_id"),
                )
            )
        cleaned = sentence
        for prefix in ("Answer: ", "Antwort: "):
            if cleaned.startswith(prefix):
                cleaned = cleaned[len(prefix):]
        text = cleaned if cleaned.endswith((".", "!", "?")) else cleaned + "."
        parts.append(f"{text} [{by_chunk[chunk.chunk_id]}]")
    answer_text = " ".join(parts) + "\n\n" + format_citations(citations)
    return Answer(
        question=question,
        text=answer_text,
        confidence=confidence,
        abstained=False,
        citations=citations,
        results=results,
    )


def _llm_answer(
    question: str, results: list[SearchResult], confidence: float
) -> Answer | None:
    """Optional OpenAI-compatible generation. Returns None on any problem."""
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not api_key:
        return None
    base_url = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
    context_blocks = []
    citations: list[Citation] = []
    for number, result in enumerate(results[:4], start=1):
        chunk = result.chunk
        citations.append(
            Citation(
                number, chunk.source, chunk.heading, chunk.chunk_id,
                dataset=str(chunk.metadata.get("dataset", "")),
                row_id=chunk.metadata.get("row_id"),
            )
        )
        context_blocks.append(
            f"[{number}] ({chunk.source} — {chunk.heading})\n{chunk.text}"
        )
    prompt = (
        "Answer the question using ONLY the numbered sources below. "
        "Cite every claim inline like [1]. If the sources do not contain "
        "the answer, say exactly that you don't have it in the documents. "
        "Answer in the language of the question.\n\n"
        + "\n\n".join(context_blocks)
        + f"\n\nQuestion: {question}"
    )
    payload = json.dumps(
        {
            "model": model,
            "messages": [
                {"role": "system", "content": "You are a grounded RAG assistant."},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.1,
        }
    ).encode()
    request = urllib.request.Request(
        f"{base_url}/chat/completions",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            data = json.loads(response.read().decode("utf-8"))
        text = data["choices"][0]["message"]["content"].strip()
    except (urllib.error.URLError, KeyError, IndexError, ValueError, TimeoutError):
        return None
    if not text:
        return None
    return Answer(
        question=question,
        text=text + "\n\n" + format_citations(citations),
        confidence=confidence,
        abstained=False,
        citations=citations,
        results=results,
        mode="llm",
    )


def answer_question(
    retriever: HybridRetriever,
    question: str,
    *,
    top_k: int = 5,
    use_llm: bool = True,
    source: str | None = None,
) -> Answer:
    results = retriever.search(question, top_k=top_k, source=source)
    confidence = confidence_score(question, results)
    if not results or confidence < CONFIDENCE_THRESHOLD:
        return Answer(
            question=question,
            text=ABSTAIN_MESSAGE,
            confidence=confidence,
            abstained=True,
            results=results,
        )
    if use_llm:
        llm = _llm_answer(question, results, confidence)
        if llm is not None:
            return llm
    return extractive_answer(question, results, confidence)
