"""Prompt / context trimming and configurable max_tokens.

Smaller prompts mean faster prefill (very noticeable on CPU llama.cpp and on
a cold ZeroGPU Space) and fewer tokens billed on fallback providers.

Env:
  AI_MAX_TOKENS          default completion budget (default 1024)
  <PROVIDER>_MAX_TOKENS  per-provider override, e.g. DOCUMIND_MAX_TOKENS,
                         LLAMACPP_MAX_TOKENS (default 512), NVIDIA_MAX_TOKENS
  AI_MAX_PROMPT_CHARS    total prompt character budget (default 12000)
  AI_MAX_HISTORY_TURNS   history messages kept (default 6)
  AI_MAX_TURN_CHARS      max characters per history message (default 1500)
"""
from __future__ import annotations

import os

_PROVIDER_DEFAULTS = {"llamacpp": 512}


def _env_int(name: str, default: int, low: int, high: int) -> int:
    raw = os.environ.get(name, "").strip()
    try:
        value = int(float(raw)) if raw else default
    except ValueError:
        value = default
    return max(low, min(high, value))


def max_tokens_for(provider: str | None = None) -> int:
    default = _env_int("AI_MAX_TOKENS", 1024, 32, 8192)
    if provider:
        prov = provider.strip().lower()
        return _env_int(f"{prov.upper()}_MAX_TOKENS",
                        _PROVIDER_DEFAULTS.get(prov, default), 32, 8192)
    return default


def _cut(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    if limit < 40:
        return text[:limit]
    head = int(limit * 0.7)
    tail = limit - head - 5
    return text[:head].rstrip() + "\n…\n" + text[-tail:].lstrip()


def trim_messages(messages: list[dict], *, max_chars: int | None = None,
                  max_history: int | None = None,
                  per_turn: int | None = None) -> list[dict]:
    """Bound the prompt while keeping what matters most.

    Keeps every system message and the final user message; history in
    between is reduced to the most recent max_history messages, each
    capped at per_turn characters. If the total is still above max_chars,
    the oldest history goes first, then the final user message (which
    carries retrieved context) is shortened in the middle. Message
    objects are copied; the input list is not modified.
    """
    if not messages:
        return messages
    max_chars = max_chars or _env_int("AI_MAX_PROMPT_CHARS", 12000, 1000, 200000)
    max_history = (max_history if max_history is not None
                   else _env_int("AI_MAX_HISTORY_TURNS", 6, 0, 50))
    per_turn = per_turn or _env_int("AI_MAX_TURN_CHARS", 1500, 100, 50000)

    def text_of(m):
        c = m.get("content")
        return c if isinstance(c, str) else None

    systems = [dict(m) for m in messages if m.get("role") == "system"]
    rest = [dict(m) for m in messages if m.get("role") != "system"]
    if not rest:
        return systems
    last = rest[-1]
    history = rest[:-1]
    if max_history == 0:
        history = []
    elif len(history) > max_history:
        history = history[-max_history:]
        # never start the history with an orphan assistant turn
        while history and history[0].get("role") == "assistant":
            history = history[1:]
    for m in history:
        t = text_of(m)
        if t is not None:
            m["content"] = _cut(t, per_turn)

    def total():
        return sum(len(text_of(m) or "") for m in systems + history + [last])

    while history and total() > max_chars:
        history.pop(0)
        if history and history[0].get("role") == "assistant":
            history.pop(0)
    t = text_of(last)
    if t is not None and total() > max_chars:
        budget = max(200, max_chars - (total() - len(t)))
        last["content"] = _cut(t, budget)
    return systems + history + [last]
