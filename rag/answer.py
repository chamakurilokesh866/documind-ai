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
import urllib.parse
import urllib.request
from dataclasses import dataclass, field

from .ingest import split_sentences
from .retrieval import HybridRetriever, SearchResult
from .text import SYNONYM_GROUPS, expand_query, is_fuzzy_match, normalize, tokenize

ABSTAIN_MESSAGE = (
    "I don't have that in the documents I can search, so I won't guess. "
    "Try asking about the world (geography, science, history, technology, "
    "health, environment, languages), Berlin and Germany life, Werkstudent "
    "rules, applications and CVs — or upload your own document and ask about it."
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
    # Set when AI generation was requested but failed and the answer
    # fell back to extractive. Generic on purpose: provider error
    # bodies are never echoed back (they could reflect request data).
    llm_error: str | None = None

    def to_dict(self) -> dict:
        return {
            "question": self.question,
            "answer": self.text,
            "confidence": round(self.confidence, 4),
            "abstained": self.abstained,
            "mode": self.mode,
            "llm_error": self.llm_error,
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


@dataclass(frozen=True)
class LLMConfig:
    """One OpenAI-compatible provider config (bring your own key).

    A per-request config comes from the browser settings panel; the
    server never stores or logs the key — it is used for that single
    provider call and then dropped.
    """

    base_url: str
    model: str
    api_key: str


def validate_llm_config(payload: object) -> tuple[LLMConfig | None, str | None]:
    """Validate a client-supplied ``llm`` object. Returns (config, error)."""
    if payload is None:
        return None, None
    if not isinstance(payload, dict):
        return None, "Field 'llm' must be an object with base_url, model, api_key."
    base_url = str(payload.get("base_url") or "").strip().rstrip("/")
    model = str(payload.get("model") or "").strip()
    api_key = str(payload.get("api_key") or "").strip()
    if not base_url and not model and not api_key:
        return None, None  # empty settings = extractive mode
    if not api_key:
        return None, "AI settings: an API key is required to use AI mode."
    if len(api_key) > 500:
        return None, "AI settings: API key looks too long."
    if not model or len(model) > 200:
        return None, "AI settings: a model name is required (max 200 characters)."
    if base_url.endswith("/chat/completions"):
        base_url = base_url[: -len("/chat/completions")]
    parsed = urllib.parse.urlparse(base_url)
    host = (parsed.hostname or "").lower()
    is_local = host in ("localhost", "127.0.0.1", "::1")
    if parsed.scheme != "https" and not (parsed.scheme == "http" and is_local):
        return None, (
            "AI settings: base URL must start with https:// "
            "(http:// is only allowed for localhost)."
        )
    if not host or parsed.username or parsed.password:
        return None, "AI settings: base URL is not a valid provider URL."
    return LLMConfig(base_url=base_url, model=model, api_key=api_key), None


def env_llm_config() -> LLMConfig | None:
    """Server-side default from environment variables, if configured."""
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not api_key:
        return None
    base_url = os.environ.get(
        "OPENAI_BASE_URL", "https://api.openai.com/v1"
    ).strip().rstrip("/")
    model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini").strip()
    config, _error = validate_llm_config(
        {"base_url": base_url, "model": model, "api_key": api_key}
    )
    return config


def _provider_request(config: LLMConfig, path: str, payload: dict | None):
    data = json.dumps(payload).encode() if payload is not None else None
    return urllib.request.Request(
        f"{config.base_url}{path}",
        data=data,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {config.api_key}",
        },
        method="POST" if payload is not None else "GET",
    )


def test_llm_connection(config: LLMConfig) -> tuple[bool, str]:
    """Minimal provider ping. Never returns or logs the key.

    Tries ``GET /models`` first (OpenAI, NVIDIA NIM and OpenRouter all
    support it); some compatible servers only implement chat, so a
    404/405 falls back to a 1-token chat completion.
    """
    try:
        with urllib.request.urlopen(
            _provider_request(config, "/models", None), timeout=20
        ) as response:
            response.read()
        return True, f"Connected to {config.base_url} (model: {config.model})."
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            return False, "Provider rejected the API key (check the key and provider)."
        if exc.code not in (404, 405):
            return False, f"Provider returned HTTP {exc.code}."
    except (urllib.error.URLError, TimeoutError, ValueError):
        return False, "Could not reach the provider. Check the base URL."
    try:
        payload = {
            "model": config.model,
            "messages": [{"role": "user", "content": "ping"}],
            "max_tokens": 1,
        }
        with urllib.request.urlopen(
            _provider_request(config, "/chat/completions", payload), timeout=20
        ) as response:
            response.read()
        return True, f"Connected to {config.base_url} (model: {config.model})."
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            return False, "Provider rejected the API key (check the key and provider)."
        return False, f"Provider returned HTTP {exc.code} (check the model name)."
    except (urllib.error.URLError, TimeoutError, ValueError):
        return False, "Could not reach the provider. Check the base URL."


def _llm_answer(
    question: str,
    results: list[SearchResult],
    confidence: float,
    config: LLMConfig,
) -> Answer | None:
    """OpenAI-compatible grounded generation. Returns None on any problem."""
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
    payload = {
        "model": config.model,
        "messages": [
            {"role": "system", "content": "You are a grounded RAG assistant."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.1,
    }
    try:
        with urllib.request.urlopen(
            _provider_request(config, "/chat/completions", payload), timeout=45
        ) as response:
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
    allowed_sources: set[str] | None = None,
    llm_config: LLMConfig | None = None,
    confidence_threshold: float = CONFIDENCE_THRESHOLD,
    retrieval_query: str | None = None,
) -> Answer:
    results = retriever.search(
        retrieval_query or question,
        top_k=top_k, source=source, allowed_sources=allowed_sources
    )
    confidence = confidence_score(retrieval_query or question, results)
    if not results or confidence < confidence_threshold:
        return Answer(
            question=question,
            text=ABSTAIN_MESSAGE,
            confidence=confidence,
            abstained=True,
            results=results,
        )
    if use_llm:
        config = llm_config or env_llm_config()
        if config is not None:
            llm = _llm_answer(question, results, confidence, config)
            if llm is not None:
                return llm
            fallback = extractive_answer(question, results, confidence)
            fallback.llm_error = (
                "AI provider request failed, so this answer is extractive. "
                "Check your AI settings (key, model, base URL)."
            )
            return fallback
    return extractive_answer(question, results, confidence)


def _grounded_prompt(question: str, results: list[SearchResult]) -> tuple[str, list[Citation]]:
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
        "Answer in the language of the question. Use short markdown "
        "(bold, bullet lists) when it helps.\n\n"
        + "\n\n".join(context_blocks)
        + f"\n\nQuestion: {question}"
    )
    return prompt, citations


def stream_llm_text(
    question: str, results: list[SearchResult], config: LLMConfig
):
    """Yield answer text deltas from a streaming chat completion.

    Raises on transport/HTTP errors so the caller can fall back to
    extractive answering. Providers that ignore ``stream=true`` and
    return plain JSON are handled by yielding the full text once.
    """
    prompt, _citations = _grounded_prompt(question, results)
    payload = {
        "model": config.model,
        "messages": [
            {"role": "system", "content": "You are a grounded RAG assistant."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.1,
        "stream": True,
    }
    request = _provider_request(config, "/chat/completions", payload)
    with urllib.request.urlopen(request, timeout=60) as response:
        content_type = response.headers.get("Content-Type", "")
        if "text/event-stream" not in content_type:
            data = json.loads(response.read().decode("utf-8"))
            text = data["choices"][0]["message"]["content"].strip()
            if text:
                yield text
            return
        for raw_line in response:
            line = raw_line.decode("utf-8", errors="replace").strip()
            if not line.startswith("data:"):
                continue
            data_text = line[5:].strip()
            if data_text == "[DONE]":
                break
            try:
                chunk = json.loads(data_text)
                delta = chunk["choices"][0].get("delta") or {}
                piece = delta.get("content") or ""
            except (ValueError, KeyError, IndexError, AttributeError):
                continue
            if piece:
                yield piece
