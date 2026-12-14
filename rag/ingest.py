"""Corpus + dataset ingestion: load documents, split into citable chunks.

Supported inputs, all standard-library:
- ``.md`` / ``.txt`` documents (heading-aware)
- ``.json`` single document, array of objects, or role->keywords mapping
- ``.jsonl`` one object per line (question/answer, title/text,
  term/definition and generic key/value shapes)
- ``.csv`` one row per record, rendered column-aware
  (``term: X. translation: Y. example: Z``)

Dataset records keep ``dataset`` (file stem) and ``row_id`` metadata so
citations can name the exact dataset file and row they came from.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

SUPPORTED_SUFFIXES = {".md", ".txt", ".json", ".jsonl", ".csv"}
DATASET_SUFFIXES = {".jsonl", ".csv"}

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
_SENTENCE_RE = re.compile(r"[^.!?\n]+(?:[.!?]+|$)")


@dataclass(frozen=True)
class Document:
    source: str  # file name, e.g. "werkstudent-basics.md"
    title: str
    text: str
    path: str = ""
    metadata: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    source: str
    title: str
    heading: str
    text: str
    index: int
    metadata: dict = field(default_factory=dict)

    def citation_label(self) -> str:
        label = f"{self.source} — {self.heading}" if self.heading else self.source
        row_id = self.metadata.get("row_id")
        if row_id is not None:
            label += f" (row {row_id})"
        return label


def _title_from_markdown(text: str, fallback: str) -> str:
    for line in text.splitlines():
        match = _HEADING_RE.match(line.strip())
        if match and len(match.group(1)) == 1:
            return match.group(2).strip()
    return fallback


def _record_text(record: dict) -> tuple[str, str]:
    """Render one dataset record as (heading, column-aware text).

    Recognises question/answer, title/text, term/definition/translation
    shapes and falls back to generic ``key: value`` sentences. Keys
    starting with ``_`` are metadata notes and are not indexed.
    """
    def val(*keys: str) -> str:
        for key in keys:
            value = record.get(key)
            if value not in (None, "", []):
                if isinstance(value, list):
                    return ", ".join(str(v) for v in value)
                return str(value)
        return ""

    question, answer = val("question", "frage"), val("answer", "antwort")
    if question and answer:
        return question, f"Question: {question} Answer: {answer}"
    title = val("title", "heading", "name")
    body = val("text", "content", "body", "description")
    if title and body:
        return title, f"{title}. {body}"
    term = val("term", "german", "word", "keyword")
    if term:
        parts = [f"term: {term}"]
        for key in ("english", "translation", "definition", "meaning",
                    "category", "example", "example_sentence", "role"):
            value = val(key)
            if value:
                parts.append(f"{key}: {value.rstrip('.')}")
        return term, ". ".join(parts) + "."
    role = val("role")
    keywords = val("keywords", "required_skills", "skills")
    if role and keywords:
        parts = [f"role: {role}", f"keywords: {keywords}"]
        for key in ("company_type", "german_level", "hours_per_week", "category"):
            value = val(key)
            if value:
                parts.append(f"{key}: {value.rstrip('.')}")
        return role, ". ".join(parts) + "."
    parts = []
    for key, value in record.items():
        if key.startswith("_") or value in (None, "", []):
            continue
        rendered = ", ".join(str(v) for v in value) if isinstance(value, list) else str(value)
        parts.append(f"{key}: {rendered.rstrip('.')}")
    heading = title or (parts[0][:60] if parts else "Record")
    return heading, ". ".join(parts) + ("." if parts else "")


def _dataset_documents(path: Path, records: list[dict], kind: str) -> list[Document]:
    documents: list[Document] = []
    dataset = path.stem
    for row_id, record in enumerate(records, start=1):
        if not isinstance(record, dict):
            record = {"text": str(record)}
        heading, text = _record_text(record)
        if not text.strip(" ."):
            continue
        documents.append(
            Document(
                source=path.name,
                title=dataset.replace("_", " ").replace("-", " ").title(),
                text=f"# {dataset}\n\n## {heading}\n\n{text}",
                path=str(path),
                metadata={"dataset": dataset, "row_id": row_id, "kind": kind},
            )
        )
    return documents


def _load_file(path: Path, kind: str) -> list[Document]:
    suffix = path.suffix.lower()
    raw = path.read_text(encoding="utf-8")
    if suffix == ".csv":
        rows = list(csv.DictReader(io.StringIO(raw)))
        return _dataset_documents(path, rows, "dataset")
    if suffix == ".jsonl":
        records = [
            json.loads(line) for line in raw.splitlines() if line.strip()
        ]
        return _dataset_documents(path, records, "dataset")
    if suffix == ".json":
        payload = json.loads(raw)
        if isinstance(payload, list):
            return _dataset_documents(path, payload, "dataset")
        if isinstance(payload, dict):
            body = payload.get("text") or payload.get("content")
            if body:
                title = str(payload.get("title") or path.stem)
                return [Document(
                    source=path.name, title=title,
                    text=f"# {title}\n\n{body}", path=str(path),
                    metadata={"kind": kind},
                )]
            # Mapping shape, e.g. role -> keywords (cv_keywords.json).
            records = [
                {"role": key, "keywords": value}
                for key, value in payload.items()
                if not key.startswith("_")
            ]
            if records:
                return _dataset_documents(path, records, "dataset")
        title = path.stem
        return [Document(
            source=path.name, title=title,
            text=f"# {title}\n\n{json.dumps(payload, ensure_ascii=False)}",
            path=str(path), metadata={"kind": kind},
        )]
    title = _title_from_markdown(raw, path.stem.replace("-", " ").title())
    return [Document(
        source=path.name, title=title, text=raw, path=str(path),
        metadata={"kind": kind},
    )]


def load_documents(
    corpus_dir: str | Path, *, kind: str | None = None
) -> list[Document]:
    """Load every supported document/dataset in ``corpus_dir``.

    ``kind`` is ``"corpus"`` or ``"dataset"``; when omitted it is
    inferred from the directory name (``datasets`` -> dataset).
    Dataset files (.csv/.jsonl, JSON arrays/mappings) always produce
    one document per record with dataset + row_id metadata.
    """
    directory = Path(corpus_dir)
    if not directory.is_dir():
        raise FileNotFoundError(f"Corpus directory not found: {directory}")
    if kind is None:
        kind = "dataset" if directory.name == "datasets" else "corpus"
    documents: list[Document] = []
    for path in sorted(directory.iterdir()):
        if path.suffix.lower() not in SUPPORTED_SUFFIXES or not path.is_file():
            continue
        documents.extend(_load_file(path, kind))
    return documents


def load_many(sources: list[tuple[str | Path, str]]) -> list[Document]:
    """Load several (directory, kind) sources, skipping missing dirs."""
    documents: list[Document] = []
    for directory, kind in sources:
        if Path(directory).is_dir():
            documents.extend(load_documents(directory, kind=kind))
    return documents


def split_sentences(text: str) -> list[str]:
    """Sentence-aware split that also respects line breaks and bullets.

    A full stop only ends a sentence when followed by whitespace and a
    capital/digit, so ``Next.js``, ``roledost.app`` and ``M.Sc.`` are
    never split apart.
    """
    sentences: list[str] = []
    for line in text.splitlines():
        cleaned = line.strip().lstrip("-*• ").strip()
        if not cleaned:
            continue
        parts = re.split(r"(?<=[.!?])\s+(?=[A-ZÄÖÜ0-9\"'(])", cleaned)
        for part in parts:
            sentence = part.strip()
            if sentence:
                sentences.append(sentence)
    return sentences


def _sections(document: Document) -> list[tuple[str, str]]:
    """Split a document into (heading, body) sections by markdown headings."""
    sections: list[tuple[str, str]] = []
    heading = document.title
    buffer: list[str] = []
    for line in document.text.splitlines():
        match = _HEADING_RE.match(line.strip())
        if match:
            if buffer:
                sections.append((heading, "\n".join(buffer).strip()))
                buffer = []
            heading = match.group(2).strip()
        else:
            buffer.append(line)
    if buffer:
        sections.append((heading, "\n".join(buffer).strip()))
    return [(h, b) for h, b in sections if b]


def _stable_id(source: str, heading: str, index: int, text: str) -> str:
    digest = hashlib.sha1(f"{source}|{heading}|{index}|{text}".encode()).hexdigest()
    return digest[:12]


def chunk_document(
    document: Document, *, max_chars: int = 700, overlap_sentences: int = 1
) -> list[Chunk]:
    """Chunk one document, keeping heading metadata and sentence overlap."""
    chunks: list[Chunk] = []
    index = 0
    for heading, body in _sections(document):
        sentences = split_sentences(body)
        current: list[str] = []
        current_len = 0

        def flush() -> None:
            nonlocal index
            text = " ".join(current).strip()
            if not text:
                return
            chunks.append(
                Chunk(
                    chunk_id=_stable_id(document.source, heading, index, text),
                    source=document.source,
                    title=document.title,
                    heading=heading,
                    text=text,
                    index=index,
                    metadata={"source": document.source, "heading": heading, **document.metadata},
                )
            )
            index += 1

        for sentence in sentences:
            addition = len(sentence) + (1 if current else 0)
            if current and current_len + addition > max_chars:
                flush()
                # Carry the last sentence(s) into the next chunk as overlap
                # so an answer spanning a boundary is still retrievable.
                current = current[-overlap_sentences:] if overlap_sentences else []
                current_len = sum(len(s) + 1 for s in current)
            current.append(sentence)
            current_len += len(sentence) + 1
        flush()
    return chunks


def ingest(
    corpus_dir: str | Path, *, kind: str | None = None, **chunk_kwargs
) -> list[Chunk]:
    """Load and chunk one corpus/dataset directory."""
    chunks: list[Chunk] = []
    for document in load_documents(corpus_dir, kind=kind):
        chunks.extend(chunk_document(document, **chunk_kwargs))
    return chunks


def ingest_many(
    sources: list[tuple[str | Path, str]], **chunk_kwargs
) -> list[Chunk]:
    """Load and chunk several (directory, kind) sources together."""
    chunks: list[Chunk] = []
    for document in load_many(sources):
        chunks.extend(chunk_document(document, **chunk_kwargs))
    return chunks
