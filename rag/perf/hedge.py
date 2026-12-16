"""Hedged (raced) provider calls.

The own model runs on a Hugging Face ZeroGPU Space: when it is warm it
answers in ~1-3s, but a cold start or a GPU queue can take 10-40s. Waiting
for it serially before trying the fallback makes every slow request slow.

hedged_stream() starts the first provider; if it has not produced its first
token within AI_HEDGE_AFTER_SECONDS (default 6s) the next provider is started
*in parallel* and whichever produces a token first wins. The loser is
cancelled (its generator is closed, which closes the HTTP response). A
provider that fails fast simply hands over to the next one immediately, so
the serial fallback behaviour of v14.3 is preserved.

Env:
  AI_HEDGE_AFTER_SECONDS  seconds before racing the next provider
                          (default 6, 0 = hedging off, serial fallback)
"""
from __future__ import annotations

import contextvars
import os
import queue
import threading
import time
from typing import Callable, Iterable, Iterator, Sequence


def hedge_after_seconds() -> float:
    raw = os.environ.get("AI_HEDGE_AFTER_SECONDS", "").strip()
    try:
        value = float(raw) if raw else 6.0
    except ValueError:
        value = 6.0
    if value <= 0:
        return 0.0
    return max(0.5, min(60.0, value))


_TOKEN, _ERROR, _END = "tok", "err", "end"


def hedged_stream(
    providers: Sequence,
    open_stream: Callable[[object], Iterable[str]],
    *,
    hedge_after: float | None = None,
    on_first_token: Callable[[object, float], None] | None = None,
    on_error: Callable[[object, BaseException], None] | None = None,
    empty_error: Callable[[], BaseException] | None = None,
) -> Iterator[str]:
    """Yield text pieces from the first provider to produce a token.

    providers     ordered list (precedence order)
    open_stream   provider -> iterable of text pieces (may raise)
    on_first_token(provider, seconds) called once for the winner
    on_error(provider, exc) called for providers that failed before
                  producing anything (not for cancelled losers)
    Raises the last provider error when every provider failed.
    """
    if hedge_after is None:
        hedge_after = hedge_after_seconds()
    providers = list(providers)
    if not providers:
        raise (empty_error() if empty_error else RuntimeError("no providers"))
    events: "queue.Queue[tuple[int, str, object]]" = queue.Queue()
    stops: list[threading.Event] = []
    started_at: list[float] = []

    def _worker(index: int, provider, stop: threading.Event, ctx) -> None:
        def _run():
            gen = None
            produced = False
            try:
                gen = iter(open_stream(provider))
                for piece in gen:
                    if stop.is_set():
                        break
                    if not piece:
                        continue
                    produced = True
                    events.put((index, _TOKEN, piece))
                if not stop.is_set():
                    if produced:
                        events.put((index, _END, None))
                    else:
                        events.put((index, _ERROR, empty_error() if empty_error
                                    else RuntimeError("empty_response")))
            except BaseException as exc:  # forwarded to the consumer
                events.put((index, _ERROR, exc))
            finally:
                close = getattr(gen, "close", None)
                if close is not None:
                    try:
                        close()
                    except Exception:
                        pass
        ctx.run(_run)

    def _launch(index: int) -> None:
        stop = threading.Event()
        stops.append(stop)
        started_at.append(time.monotonic())
        thread = threading.Thread(
            target=_worker,
            args=(index, providers[index], stop, contextvars.copy_context()),
            daemon=True, name=f"hedge-{index}")
        thread.start()

    winner: int | None = None
    failed: set[int] = set()
    last_error: BaseException | None = None
    _launch(0)
    next_launch = (time.monotonic() + hedge_after) if hedge_after > 0 else None
    try:
        while True:
            launched = len(stops)
            timeout = None
            if winner is None and launched < len(providers) \
                    and next_launch is not None:
                timeout = max(0.0, next_launch - time.monotonic())
            try:
                index, kind, payload = events.get(timeout=timeout)
            except queue.Empty:
                # Primary (and any earlier hedge) still silent: race the next.
                _launch(launched)
                next_launch = time.monotonic() + hedge_after
                continue
            if winner is not None and index != winner:
                continue  # late output from a cancelled loser
            if kind == _TOKEN:
                if winner is None:
                    winner = index
                    for i, stop in enumerate(stops):
                        if i != index:
                            stop.set()
                    if on_first_token is not None:
                        on_first_token(providers[index],
                                       time.monotonic() - started_at[index])
                yield payload  # type: ignore[misc]
                continue
            if kind == _END:
                return
            # _ERROR
            if winner == index:
                return  # mid-stream failure: keep the partial answer
            failed.add(index)
            last_error = payload  # type: ignore[assignment]
            if on_error is not None:
                on_error(providers[index], payload)  # type: ignore[arg-type]
            if len(failed) == len(stops):
                if len(stops) < len(providers):
                    _launch(len(stops))  # nobody running: fall back now
                    if next_launch is not None:
                        next_launch = time.monotonic() + hedge_after
                    continue
                raise last_error  # type: ignore[misc]
    finally:
        for stop in stops:
            stop.set()


def hedged_call(providers: Sequence, call: Callable[[object], str],
                **kwargs) -> str:
    """Non-streaming variant: first provider to return text wins."""
    pieces = list(hedged_stream(providers, lambda p: [call(p)], **kwargs))
    return "".join(pieces)
