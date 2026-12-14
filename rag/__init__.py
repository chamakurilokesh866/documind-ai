"""DocuMind AI.

Bilingual EN/DE document & world-knowledge assistant: hybrid BM25 +
TF-IDF retrieval with Reciprocal Rank Fusion, fuzzy typo matching,
multi-dataset ingestion, CV/PDF upload with browser OCR, cited
extractive or bring-your-own-key AI answers, abstention, image
retrieval, and a stdlib streaming web app. Standard library only.
"""

from .answer import Answer, LLMConfig, answer_question, validate_llm_config
from .ingest import Chunk, Document, ingest, ingest_many, load_documents
from .retrieval import HybridRetriever, SearchResult

__all__ = [
    "Answer",
    "Chunk",
    "Document",
    "HybridRetriever",
    "LLMConfig",
    "SearchResult",
    "answer_question",
    "ingest",
    "ingest_many",
    "load_documents",
    "validate_llm_config",
]

__version__ = "2.0.0"
