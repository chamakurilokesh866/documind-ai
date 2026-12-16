"""Speed layer (v15.1): caches, hedged provider calls, fast path, prompt trimming.

Everything here is stdlib-only and switchable by environment variables so
the behaviour can be compared before/after (see docs/SPEED.md and
scripts/bench_latency.py).
"""
from .cache import TTLCache, normalize_question, response_cache_from_env
from .fastpath import fast_answer
from .hedge import hedge_after_seconds, hedged_stream
from .prompt import max_tokens_for, trim_messages

__all__ = [
    "TTLCache", "normalize_question", "response_cache_from_env",
    "fast_answer", "hedge_after_seconds", "hedged_stream",
    "max_tokens_for", "trim_messages",
]
