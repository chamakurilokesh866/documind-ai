"""DocuMind AI.

Hybrid BM25 + TF-IDF retrieval with Reciprocal Rank Fusion, bilingual
EN/DE query expansion, fuzzy typo matching, multi-dataset ingestion
(CSV/JSONL/JSON), cited extractive answers, abstention, and a stdlib
web UI. Standard library only.
"""

from .answer import Answer, answer_question
from .ingest import Chunk, Document, ingest, ingest_many, load_documents
from .retrieval import HybridRetriever, SearchResult

__all__ = [
    "Answer",
    "Chunk",
    "Document",
    "HybridRetriever",
    "SearchResult",
    "answer_question",
    "ingest",
    "ingest_many",
    "load_documents",
]

__version__ = "1.1.0"
