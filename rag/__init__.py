"""DocuMind AI.

Bilingual EN/DE document & world-knowledge assistant: hybrid BM25 +
TF-IDF retrieval with Reciprocal Rank Fusion, fuzzy typo matching,
multi-dataset ingestion, CV/PDF upload with browser OCR, cited
extractive or server-configured AI answers, abstention, image
retrieval, and a stdlib streaming web app. Standard library only.
"""

from .answer import Answer, LLMConfig, ai_status, answer_question, env_llm_config
from .router import Route, classify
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
    "env_llm_config",
    "ai_status",
    "Route",
    "classify",
]

__version__ = "6.0.0"
