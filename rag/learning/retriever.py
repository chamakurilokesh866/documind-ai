"""Retriever proxy: memoized search + learned-answer boost / demotion.

Wraps any HybridRetriever without changing it. Attribute access is delegated,
so code that reads retriever.chunks etc. keeps working.
"""
from __future__ import annotations

from ..perf.cache import cached_search


class LearningRetriever:
    def __init__(self, inner, service=None, *, learned: bool = True):
        self._inner = inner
        self._service = service
        self._learned = learned

    def __getattr__(self, name):
        return getattr(self._inner, name)

    @property
    def inner(self):
        return self._inner

    def search(self, query: str, *, top_k: int = 5, source=None,
               allowed_sources=None):
        index = None
        if self._learned and self._service is not None \
                and source is None and allowed_sources is None:
            index = self._service.learned_index()
        # With demotions active, fetch a few extra candidates so chunks
        # below the demoted ones can move up into the top_k.
        want = top_k + 3 if index is not None and index.has_demotions() \
            else top_k
        results = cached_search(self._inner, query, top_k=want,
                                source=source, allowed_sources=allowed_sources)
        if index is None:
            return results[:top_k]
        return index.apply(query, results, top_k)


def wrap(retriever, service=None, *, learned: bool = True):
    if retriever is None or isinstance(retriever, LearningRetriever):
        return retriever
    return LearningRetriever(retriever, service, learned=learned)
