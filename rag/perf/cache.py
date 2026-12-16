"""LRU + TTL caches for answers and retrieval results.

* ResponseCache: repeated questions (example chips, regenerate, the same
  FAQ from many guests) answer instantly. Keyed by the caller on the
  *normalized* question plus the document set; entries carry tags (the
  normalized question) so a thumbs-down can evict that answer at once.
* Retrieval cache: memoizes HybridRetriever.search for identical
  (query, top_k, filters) on the same retriever object.

Env:
  RESPONSE_CACHE_SIZE         max entries (default 512, 0 disables)
  RESPONSE_CACHE_TTL_SECONDS  entry lifetime (default 600)
  RETRIEVAL_CACHE_SIZE        memoized searches (default 1024, 0 disables)
"""
from __future__ import annotations

import functools
import gzip
import itertools
import os
import re
import threading
import time
import unicodedata
from collections import OrderedDict
from typing import Any, Callable, Hashable, Iterable


def _env_int(name: str, default: int, low: int, high: int) -> int:
    try:
        value = int(float(os.environ.get(name, "").strip() or default))
    except ValueError:
        value = default
    return max(low, min(high, value))


_FILLER = {"please", "pls", "plz", "kindly", "hey", "hi", "hello", "bro",
           "can", "you", "could", "tell", "me", "ji", "yaar"}
_SPACE = re.compile(r"\s+")


def normalize_question(text: str, *, drop_filler: bool = True) -> str:
    """Case/punctuation/whitespace-insensitive form of a question.

    Unicode-aware (NFKC, casefold) so Devanagari/Telugu/Tamil text keeps
    its letters and combining marks; only punctuation and symbols are
    removed. Polite filler words ("please", "can you tell me") are dropped
    so "Please tell me what is BM25?" == "what is bm25".
    """
    text = unicodedata.normalize("NFKC", str(text or "")).casefold()
    out = []
    for ch in text:
        cat = unicodedata.category(ch)
        if cat[0] in ("P", "S"):
            out.append(" ")
        else:
            out.append(ch)
    words = _SPACE.sub(" ", "".join(out)).strip().split(" ")
    if drop_filler:
        kept = [w for w in words if w not in _FILLER]
        if kept:
            words = kept
    return " ".join(w for w in words if w)


class TTLCache:
    """Thread-safe LRU cache with per-entry TTL and tag invalidation."""

    def __init__(self, maxsize: int = 512, ttl: float = 600.0,
                 clock: Callable[[], float] = time.monotonic):
        self.maxsize = max(0, int(maxsize))
        self.ttl = float(ttl)
        self._clock = clock
        self._data: "OrderedDict[Hashable, tuple[float, Any, tuple]]" = OrderedDict()
        self._tags: dict[str, set] = {}
        self._lock = threading.Lock()
        self.hits = 0
        self.misses = 0

    def __len__(self) -> int:
        with self._lock:
            return len(self._data)

    def _drop(self, key) -> None:
        entry = self._data.pop(key, None)
        if entry is None:
            return
        for tag in entry[2]:
            keys = self._tags.get(tag)
            if keys is not None:
                keys.discard(key)
                if not keys:
                    self._tags.pop(tag, None)

    def get(self, key, default=None):
        if self.maxsize <= 0:
            return default
        with self._lock:
            entry = self._data.get(key)
            if entry is None:
                self.misses += 1
                return default
            if self._clock() - entry[0] >= self.ttl:
                self._drop(key)
                self.misses += 1
                return default
            self._data.move_to_end(key)
            self.hits += 1
            return entry[1]

    def put(self, key, value, tags: Iterable[str] = ()) -> None:
        if self.maxsize <= 0:
            return
        tags = tuple(t for t in tags if t)
        with self._lock:
            self._drop(key)
            self._data[key] = (self._clock(), value, tags)
            for tag in tags:
                self._tags.setdefault(tag, set()).add(key)
            while len(self._data) > self.maxsize:
                oldest = next(iter(self._data))
                self._drop(oldest)

    def invalidate_tag(self, tag: str) -> int:
        with self._lock:
            keys = list(self._tags.get(tag, ()))
            for key in keys:
                self._drop(key)
            return len(keys)

    def clear(self) -> None:
        with self._lock:
            self._data.clear()
            self._tags.clear()

    def stats(self) -> dict:
        with self._lock:
            return {"size": len(self._data), "maxsize": self.maxsize,
                    "ttl_seconds": self.ttl, "hits": self.hits,
                    "misses": self.misses}


def response_cache_from_env() -> TTLCache:
    return TTLCache(
        maxsize=_env_int("RESPONSE_CACHE_SIZE", 512, 0, 100_000),
        ttl=float(_env_int("RESPONSE_CACHE_TTL_SECONDS", 600, 1, 7 * 86400)),
    )


# -- retrieval memo ---------------------------------------------------------

_TOKENS = itertools.count(1)

_RETRIEVAL_CACHE = TTLCache(
    maxsize=_env_int("RETRIEVAL_CACHE_SIZE", 1024, 0, 100_000),
    ttl=3600.0)


def cached_search(retriever, query: str, *, top_k: int = 5,
                  source: str | None = None,
                  allowed_sources: set | None = None):
    """retriever.search memoized on (retriever id, query, top_k, filters).

    A per-object token (and the chunk count) is part of the key, so a session
    retriever rebuilt after an upload never sees stale results.
    """
    token = getattr(retriever, "_perf_token", None)
    if token is None:
        token = next(_TOKENS)
        try:
            setattr(retriever, "_perf_token", token)
        except Exception:
            return list(retriever.search(query, top_k=top_k, source=source,
                                         allowed_sources=allowed_sources))
    key = (token, len(getattr(retriever, "chunks", ()) or ()),
           query, top_k, source,
           None if allowed_sources is None else tuple(sorted(allowed_sources)))
    hit = _RETRIEVAL_CACHE.get(key)
    if hit is not None:
        return list(hit)
    results = retriever.search(query, top_k=top_k, source=source,
                               allowed_sources=allowed_sources)
    _RETRIEVAL_CACHE.put(key, tuple(results))
    return list(results)


def retrieval_cache() -> TTLCache:
    return _RETRIEVAL_CACHE


WARMUP_QUERIES = (
    "What is Documind?", "how does retrieval work", "What is BM25?",
    "abstention", "भारत की राजधानी क्या है", "తెలంగాణ రాజధాని ఏది",
    "Wie funktioniert RRF?",
)


def warm_up(retriever, queries: Iterable[str] = WARMUP_QUERIES) -> dict:
    """Run a few searches so lazy structures (fuzzy vocab, token caches)
    are built before the first real user arrives. Returns timings (ms)."""
    timings = {}
    for q in queries:
        started = time.perf_counter()
        try:
            cached_search(retriever, q, top_k=5)
        except Exception:
            continue
        timings[q] = round((time.perf_counter() - started) * 1000, 1)
    return timings


@functools.lru_cache(maxsize=32)
def gzip_bytes(text: str) -> bytes:
    """gzip of a static page/asset, computed once per process."""
    return gzip.compress(text.encode("utf-8"), compresslevel=6)
