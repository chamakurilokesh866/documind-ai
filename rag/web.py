"""Web app + JSON API, standard library only (``http.server``).

Run with ``python -m rag serve --port 8000``. The single-page app UI
is embedded in ``rag/ui.py`` (no build step, no external assets for
the core UI; OCR libraries load lazily from a CDN only when a user
uploads an image or scanned PDF). All user/document text is rendered
in the browser through ``textContent`` — never ``innerHTML``.

API:
- ``GET  /``                     the app
- ``GET  /api/health``           status, corpus size, feature flags
- ``GET  /api/sources``          corpus/dataset sources (+ session uploads)
- ``POST /api/ask``              {question, model, top_k, source, session_id, history, images}
- ``POST /api/ask/stream``       same body, SSE meta/delta/done events

``model`` selects the Documind model: only ``documind-1b``
(case-insensitive; missing defaults to it) is available;
``documind-2b`` / ``documind-3b`` return HTTP 400 "coming soon" and
unknown models return HTTP 400. ``GET /api/health`` reports the
model and feature flags for the UI.

Security: every response carries CSP + hardening headers (see
``SECURITY_HEADERS``), requests are rate-limited per client IP
(ask/stream 30/min, upload 10/min, general 120/min -> HTTP 429),
bodies are size-capped, errors are generic JSON (no stack traces,
no key echo), and CORS is same-origin only (no
``Access-Control-Allow-Origin`` is ever emitted; OPTIONS -> 405).
- ``POST /api/upload``           {session_id, filename, content_base64 | text}
- ``DELETE /api/session``        ?session_id=... clears uploads
- ``POST /api/session/clear``    {session_id}

Uploads live only in server memory for the session (TTL + caps, see
``rag/uploads.py``). The AI key comes only from server environment
variables set by the operator (e.g. in the Render dashboard); any
``llm``/``api_key`` fields sent by a client are ignored, and the key
is never exposed, stored in the browser or logged.
"""

from __future__ import annotations

import base64
import binascii
import gzip
import hashlib
import html
import json
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .answer import (
    ABSTAIN_MESSAGE,
    CONFIDENCE_THRESHOLD,
    GENERAL_LABEL,
    AIError,
    Answer,
    Citation,
    ai_status,
    answer_question,
    chat_answer,
    confidence_score,
    env_llm_config,
    extractive_answer,
    format_citations,
    general_messages,
    stream_chat_text,
)
from .router import AI_LABELS, classify, resolve_agent
from .images import search_images, wants_images
from .model import (
    CODEMIND_ID,
    CODEMIND_NAME,
    COMING_SOON_MODELS,
    MODEL_ID,
    MODEL_NAME,
)
from .ingest import ingest_many
from .retrieval import HybridRetriever
from .ui import INDEX_HTML
from .uploads import (
    IMAGE_SUFFIXES,
    MAX_TEXT_CHARS,
    MAX_UPLOAD_BYTES,
    SessionStore,
    UploadError,
    extract_upload_text,
    safe_filename,
    valid_session_id,
    validate_upload_bytes,
)

MAX_ASK_BODY_BYTES = 128 * 1024
# Base64 inflates by ~4/3; allow a 10 MB file plus JSON overhead.
MAX_UPLOAD_BODY_BYTES = int(MAX_UPLOAD_BYTES * 1.4) + 64 * 1024
MAX_QUESTION_CHARS = 8000  # room for pasted code (v5)
UPLOADS_SOURCE = "__uploads__"

# Content-Security-Policy. The UI is one embedded HTML file with
# inline <script>/<style>, so script-src/style-src need
# 'unsafe-inline' (a nonce would require templating the embedded
# page per request; user/document text is rendered via textContent,
# never innerHTML, which is the actual XSS boundary). Everything
# else is tight: only jsdelivr may serve scripts/workers (the lazily
# loaded tesseract.js / pdf.js OCR libraries), tessdata may serve
# OCR language data to the worker, and img-src allows https: because
# Openverse thumbnails come from arbitrary source hosts (Wikimedia,
# Flickr, WordPress, Pexels, ...) — images cannot execute script,
# and restricting to a host list would break legitimate thumbnails.
CONTENT_SECURITY_POLICY = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval' https://cdn.jsdelivr.net; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob: https:; "
    "font-src 'self' data:; "
    "connect-src 'self' https://cdn.jsdelivr.net https://tessdata.projectnaptha.com; "
    "worker-src 'self' blob: https://cdn.jsdelivr.net; "
    "media-src 'self' blob:; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "form-action 'self'; "
    "frame-ancestors 'none'"
)

SECURITY_HEADERS = {
    "Content-Security-Policy": CONTENT_SECURITY_POLICY,
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
}

# Per-IP fixed-window rate limits (requests per minute).
DEFAULT_RATE_LIMITS = {"ask": 30, "upload": 10, "general": 120}


class RateLimiter:
    """Thread-safe in-memory per-IP rate limiter (fixed 60s windows).

    Limits and clock are injectable for tests; ``reset()`` clears all
    counters. ``check`` returns ``(allowed, retry_after_seconds)``.
    """

    def __init__(self, limits: dict | None = None, *, window_seconds: float = 60.0,
                 clock=time.monotonic):
        self.limits = dict(limits or DEFAULT_RATE_LIMITS)
        self.window_seconds = window_seconds
        self._clock = clock
        self._lock = threading.Lock()
        self._buckets: dict[tuple[str, str], tuple[float, int]] = {}

    def check(self, client: str, bucket: str) -> tuple[bool, int]:
        limit = self.limits.get(bucket)
        if limit is None:
            return True, 0
        now = self._clock()
        key = (client, bucket)
        with self._lock:
            window_start, count = self._buckets.get(key, (now, 0))
            if now - window_start >= self.window_seconds:
                window_start, count = now, 0
            count += 1
            self._buckets[key] = (window_start, count)
            # Opportunistic cleanup so the dict cannot grow unbounded.
            if len(self._buckets) > 4096:
                self._buckets = {
                    k: v for k, v in self._buckets.items()
                    if now - v[0] < self.window_seconds
                }
            if count > limit:
                retry = int(self.window_seconds - (now - window_start)) + 1
                return False, max(retry, 1)
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


def validate_model(payload: dict) -> tuple[str | None, tuple[int, dict] | None]:
    """Resolve the requested Documind model (interface contract).

    Missing model defaults to Documind-1B (back-compat). Available
    (case-insensitive): ``auto`` (router picks Documind-1B or the
    CodeMind-1B coding agent per message), ``documind-1b`` and
    ``codemind-1b``; ``mode`` is accepted as an alias field. 2B/3B
    are "coming soon" (HTTP 400, friendly JSON); anything else is
    an unknown-model 400.
    """
    raw = payload.get("model")
    if raw is None:
        raw = payload.get("mode")
    if raw is None:
        return MODEL_ID, None
    if not isinstance(raw, str) or not raw.strip():
        return None, (400, {
            "error": f"Unknown model. Available: auto, {MODEL_NAME} ({MODEL_ID}), "
                f"{CODEMIND_NAME} ({CODEMIND_ID}).",
            "code": "unknown_model",
        })
    model_id = raw.strip().lower()
    if model_id in ("auto", MODEL_ID, CODEMIND_ID):
        return model_id, None
    if model_id in COMING_SOON_MODELS:
        name = COMING_SOON_MODELS[model_id]
        return None, (400, {
            "error": (
                f"{name} is coming soon and is not available yet. "
                f"Please use {MODEL_NAME} ({MODEL_ID}) for now."
            ),
            "code": "model_coming_soon",
            "model": name,
        })
    return None, (400, {
        "error": (
            f"Unknown model '{raw.strip()[:64]}'. "
            f"Available: auto, {MODEL_NAME} ({MODEL_ID}), "
            f"{CODEMIND_NAME} ({CODEMIND_ID})."
        ),
        "code": "unknown_model",
    })


def escape_html(text: str) -> str:
    """Escape text for safe interpolation into HTML."""
    return html.escape(str(text), quote=True)


class RagWebApp:
    """Transport-independent API logic (unit-testable without sockets)."""

    def __init__(
        self,
        retriever: HybridRetriever,
        session_store: SessionStore | None = None,
    ):
        self.retriever = retriever
        self._sources = sorted({c.source for c in retriever.chunks})
        self.sessions = session_store or SessionStore(retriever.chunks)
        # Small response cache: repeated questions (example chips,
        # regenerate) answer instantly.
        self._cache: dict[str, tuple[float, dict]] = {}
        self._cache_lock = threading.Lock()
        # Per-IP rate limiting (enforced in the HTTP handler, where
        # the client address is known). Tests may tighten
        # ``app.rate_limiter.limits`` or call ``.reset()``.
        self.rate_limiter = RateLimiter()

    @classmethod
    def from_directories(
        cls, corpus: str | Path, datasets: str | Path | None = None
    ) -> "RagWebApp":
        sources: list[tuple[str | Path, str]] = [(corpus, "corpus")]
        if datasets:
            sources.append((datasets, "dataset"))
        chunks = ingest_many(sources)
        if not chunks:
            raise ValueError("No chunks produced from corpus/datasets")
        return cls(HybridRetriever(chunks))

    # -- read endpoints ----------------------------------------------------

    def health(self) -> dict:
        return {
            "status": "ok",
            "model": MODEL_NAME,
            "documents": len(self._sources),
            "chunks": len(self.retriever.chunks),
            "sources": self._sources,
            "features": {
                "model": MODEL_NAME,
                # ai_configured + ai_status + last_ai_error (category
                # only) + ai_model in use — never the key.
                **ai_status(),
                "upload": True,
                "ocr": "browser",
                "images": True,
                "auto_routing": True,
                "agents": ["auto", MODEL_NAME, CODEMIND_NAME],
                "auto_switch": True,
                "coding": True,
                "conversation": True,
            },
        }

    def sources(self, session_id: str | None = None) -> dict:
        counts = Counter(c.source for c in self.retriever.chunks)
        titles: dict[str, str] = {}
        kinds: dict[str, str] = {}
        for chunk in self.retriever.chunks:
            titles.setdefault(chunk.source, chunk.title)
            kinds.setdefault(chunk.source, str(chunk.metadata.get("kind", "corpus")))
        sources = [
            {
                "source": source,
                "title": titles[source],
                "kind": kinds[source],
                "chunks": counts[source],
            }
            for source in self._sources
        ]
        uploads = self.sessions.documents_for(session_id)
        return {"sources": sources, "uploads": uploads}

    # -- upload ------------------------------------------------------------

    def upload(self, payload) -> tuple[int, dict]:
        if not isinstance(payload, dict):
            return 400, {"error": "Request body must be a JSON object."}
        session_id = payload.get("session_id")
        if not valid_session_id(session_id):
            return 400, {"error": "Field 'session_id' must be 8-64 chars [A-Za-z0-9_-]."}
        try:
            filename = safe_filename(payload.get("filename"))
        except UploadError as exc:
            return 400, {"error": str(exc)}
        suffix = Path(filename).suffix.lower()
        text = payload.get("text")
        if isinstance(text, str) and text.strip():
            if len(text) > MAX_TEXT_CHARS:
                return 400, {"error": "Text is too large (max 2M characters)."}
            extracted = text.strip()
        elif isinstance(payload.get("content_base64"), str):
            try:
                data = base64.b64decode(payload["content_base64"], validate=True)
            except (binascii.Error, ValueError):
                return 400, {"error": "Field 'content_base64' is not valid base64."}
            if len(data) > MAX_UPLOAD_BYTES:
                return 400, {"error": "File is too large (max 10 MB)."}
            try:
                validate_upload_bytes(filename, data)
            except UploadError as exc:
                return 400, {"error": str(exc)}
            if suffix in IMAGE_SUFFIXES:
                return 200, {
                    "ok": False,
                    "needs_ocr": True,
                    "filename": filename,
                    "message": (
                        "Images are OCRed in your browser, not on the server. "
                        "The app will extract the text locally and upload only the text."
                    ),
                }
            try:
                extracted = extract_upload_text(filename, data)
            except UploadError as exc:
                return 400, {"error": str(exc)}
            if not extracted.strip():
                return 200, {
                    "ok": False,
                    "needs_ocr": True,
                    "filename": filename,
                    "message": (
                        "No extractable text found — this looks like a scanned "
                        "PDF/image. OCR will run in your browser."
                    ),
                }
        else:
            return 400, {
                "error": "Provide either 'content_base64' (file) or 'text' (pasted/OCR)."
            }
        try:
            meta = self.sessions.add_document(session_id, filename, extracted)
        except UploadError as exc:
            return 400, {"error": str(exc)}
        return 200, {
            "ok": True,
            "needs_ocr": False,
            "document": meta,
            "uploads": self.sessions.documents_for(session_id),
            "message": (
                f"Indexed {filename} ({meta['chunks']} chunks). It stays in "
                "server memory for this session only and is not saved to disk."
            ),
        }

    def clear_session(self, session_id) -> tuple[int, dict]:
        if not valid_session_id(session_id):
            return 400, {"error": "Field 'session_id' must be 8-64 chars [A-Za-z0-9_-]."}
        cleared = self.sessions.clear(session_id)
        return 200, {"ok": True, "cleared": cleared}

    # -- ask ---------------------------------------------------------------

    def _prepare(self, payload) -> tuple[dict | None, tuple[int, dict] | None]:
        """Validate an ask payload once for /api/ask and /api/ask/stream."""
        if not isinstance(payload, dict):
            return None, (400, {"error": "Request body must be a JSON object."})
        model_id, model_error = validate_model(payload)
        if model_error:
            return None, model_error
        question = payload.get("question")
        if not isinstance(question, str) or not question.strip():
            return None, (400, {"error": "Field 'question' must be a non-empty string."})
        question = question.strip()
        if len(question) > MAX_QUESTION_CHARS:
            return None, (400, {
                "error": f"Question is too long (max {MAX_QUESTION_CHARS} characters)."
            })
        top_k = payload.get("top_k", 5)
        if isinstance(top_k, bool) or not isinstance(top_k, int) or not 1 <= top_k <= 10:
            return None, (400, {"error": "Field 'top_k' must be an integer between 1 and 10."})
        session_id = payload.get("session_id")
        if session_id is not None and not valid_session_id(session_id):
            return None, (400, {"error": "Field 'session_id' must be 8-64 chars [A-Za-z0-9_-]."})
        # Client-supplied llm/api_key fields are deliberately ignored:
        # the AI key comes only from server environment variables.

        history = payload.get("history") or []
        if not isinstance(history, list) or len(history) > 12:
            return None, (400, {"error": "Field 'history' must be a list of at most 12 turns."})
        clean_history = []
        for turn in history:
            if isinstance(turn, dict) and turn.get("role") in ("user", "assistant"):
                content = str(turn.get("content") or "")[:2000]
                if content.strip():
                    clean_history.append({"role": turn["role"], "content": content})

        uploads = self.sessions.documents_for(session_id)
        upload_sources = {d["source"] for d in uploads}
        retriever = self.sessions.retriever_for(session_id) or self.retriever

        source = payload.get("source") or None
        allowed_sources: set[str] | None = None
        threshold = CONFIDENCE_THRESHOLD
        if source == UPLOADS_SOURCE:
            if not upload_sources:
                return None, (400, {"error": "No uploaded documents in this session yet."})
            allowed_sources = upload_sources
            source = None
            threshold = 0.05  # user explicitly asked about their own docs
        elif source is not None:
            if source not in self._sources and source not in upload_sources:
                return None, (400, {
                    "error": f"Unknown source '{source}'. See GET /api/sources."
                })
            if source in upload_sources:
                threshold = 0.05

        # Intent routing (v4): understand the message and pick
        # sources automatically. A manual source filter (Settings)
        # still wins; otherwise the router's topic sources are
        # searched first, with a full-corpus retry in ask/stream
        # when the routed subset is not confident.
        route = classify(
            question, has_uploads=bool(uploads),
            has_history=bool(clean_history),
        )
        auto_routed = False
        if source is None and allowed_sources is None and route.sources:
            picked: set[str] = set()
            for name in route.sources:
                if name == UPLOADS_SOURCE:
                    picked |= upload_sources
                elif name in self._sources or name in upload_sources:
                    picked.add(name)
            if picked:
                allowed_sources = picked
                auto_routed = True
        if route.use_uploads and upload_sources:
            threshold = 0.05  # asking about their own CV/documents

        # Follow-up handling: short/pronoun questions inherit the last
        # user turn's terms for retrieval ("and in German?", "tell me more").
        retrieval_query = question
        last_user = next(
            (t["content"] for t in reversed(clean_history) if t["role"] == "user"),
            None,
        )
        followup_markers = {"it", "that", "this", "them", "more", "davon", "dazu", "und"}
        words = {w.strip("?.!,").lower() for w in question.split()}
        if last_user and (len(words) <= 8 or words & followup_markers):
            retrieval_query = f"{last_user} {question}"

        # Explicit picture requests always fetch images (even if the
        # toggle is off — the user just asked to *see* something);
        # otherwise the toggle / visual-subject heuristic decides.
        want_images = payload.get("images")
        if route.wants_images:
            want_images = True
        elif not isinstance(want_images, bool):
            want_images = wants_images(question)

        active_agent, auto_switched = resolve_agent(model_id, route.intent)
        return {
            "model": active_agent,
            "agent_mode": model_id,
            "active_agent": active_agent,
            "auto_switched": auto_switched,
            "question": question,
            "top_k": top_k,
            "session_id": session_id,
            "history": clean_history,
            "uploads": uploads,
            "retriever": retriever,
            "source": source,
            "allowed_sources": allowed_sources,
            "threshold": threshold,
            "retrieval_query": retrieval_query,
            "want_images": want_images,
            "route": route,
            "auto_routed": auto_routed,
            "image_query": route.image_query or question,
        }, None

    def _cache_key(self, prep: dict) -> str:
        raw = json.dumps({
            "q": prep["question"].lower(),
            "rq": prep["retrieval_query"].lower(),
            "top_k": prep["top_k"],
            "source": prep["source"],
            "allowed": sorted(prep["allowed_sources"] or []),
            "uploads": [(d["source"], d["chunks"], d["characters"]) for d in prep["uploads"]],
            "session": prep["session_id"] if prep["uploads"] else None,
            "ai_configured": env_llm_config() is not None,
            "images": prep["want_images"],
            "intent": prep["route"].intent,
            "agent_mode": prep["agent_mode"],
        }, sort_keys=True)
        return hashlib.sha1(raw.encode()).hexdigest()

    def _body_from_answer(self, prep: dict, answer, images: list) -> dict:
        data = answer.to_dict()
        body = data["answer"].split("\n\nSources:")[0].strip()
        return {
            "model": data.get("active_agent") or prep["active_agent"],
            "active_agent": data.get("active_agent") or prep["active_agent"],
            "agent_mode": data.get("agent_mode") or prep["agent_mode"],
            "auto_switched": bool(data.get("auto_switched")),
            "question": prep["question"],
            "answer": body,
            "answer_full": data["answer"],
            "citations": data["citations"],
            "confidence": data["confidence"],
            "abstained": data["abstained"],
            "mode": data["mode"],
            "llm_error": data["llm_error"],
            "ai_error": data.get("ai_error"),
            "ai_error_detail": data.get("ai_error_detail"),
            "route": data.get("route"),
            "sources_used": data.get("sources_used") or [],
            "label": data.get("label"),
            "suggestions": data.get("suggestions") or [],
            "chunks": data["retrieved"],
            "uploads": prep["uploads"],
            "images": images,
        }

    def _widen_if_needed(self, prep: dict) -> None:
        """Auto-routing safety net.

        When the router narrowed the search to topic sources but
        that subset cannot answer confidently, widen to the full
        corpus before answering — routing must never hide an answer
        that exists elsewhere. Cheap: the index is in memory.
        """
        if not prep["auto_routed"]:
            return
        if prep["route"].intent in ("greeting", "thanks", "help",
                                    "coding", "conversation", "creative"):
            return
        results = prep["retriever"].search(
            prep["retrieval_query"], top_k=prep["top_k"],
            source=prep["source"], allowed_sources=prep["allowed_sources"],
        )
        confidence = confidence_score(prep["retrieval_query"], results)
        if not results or confidence < prep["threshold"]:
            prep["allowed_sources"] = None
            prep["auto_routed"] = False

    def ask(self, payload) -> tuple[int, dict]:
        """Validate and answer one /api/ask payload. Returns (status, body)."""
        prep, error = self._prepare(payload)
        if error:
            return error
        cache_key = self._cache_key(prep)
        with self._cache_lock:
            hit = self._cache.get(cache_key)
            if hit and time.time() - hit[0] < 600:
                return 200, json.loads(json.dumps(hit[1]))
        self._widen_if_needed(prep)
        # Image retrieval runs in parallel with a short bounded wait
        # and can never block the text answer for long.
        executor = ThreadPoolExecutor(max_workers=1)
        image_future = (
            executor.submit(search_images, prep["image_query"],
                            limit=4, timeout=2.5)
            if prep["want_images"] else None
        )
        answer = answer_question(
            prep["retriever"],
            prep["question"],
            top_k=prep["top_k"],
            use_llm=True,
            source=prep["source"],
            allowed_sources=prep["allowed_sources"],
            confidence_threshold=prep["threshold"],
            retrieval_query=prep["retrieval_query"],
            route=prep["route"],
            has_uploads=bool(prep["uploads"]),
            history=prep["history"],
            agent=prep["agent_mode"],
        )
        images: list = []
        if image_future is not None:
            try:
                images = image_future.result(timeout=2.8)
            except Exception:
                images = []
        executor.shutdown(wait=False)
        body = self._body_from_answer(prep, answer, images)
        # Cache only deterministic answers (chat / extractive /
        # honest abstention without an AI failure): AI answers are
        # never cached, so a fixed provider is picked up immediately.
        if body["mode"] in ("chat", "extractive") and not body.get("ai_error"):
            with self._cache_lock:
                if len(self._cache) > 128:
                    self._cache.clear()
                self._cache[cache_key] = (time.time(), json.loads(json.dumps(body)))
        return 200, body

    def ask_stream(self, payload):
        """Yield SSE event dicts: meta, delta*, done (or error).

        The meta event (route + intent) is sent immediately so the
        UI can show what is happening before the first token.
        Greetings stream instantly, document answers stream AI
        tokens (extractive sentences on AI failure), and general
        questions stream labelled AI general answers.
        """
        prep, error = self._prepare(payload)
        if error:
            yield {"event": "error", "data": error[1]}
            return
        route = prep["route"]
        yield {"event": "meta", "data": {
            "model": prep["active_agent"],
            "active_agent": prep["active_agent"],
            "agent_mode": prep["agent_mode"],
            "auto_switched": prep["auto_switched"],
            "route": route.to_dict(),
            "intent": route.intent,
        }}
        executor = ThreadPoolExecutor(max_workers=1)
        image_future = (
            executor.submit(search_images, prep["image_query"],
                            limit=4, timeout=2.5)
            if prep["want_images"] else None
        )
        from .ingest import split_sentences

        def _sentence_deltas(text: str):
            sentences = split_sentences(text) or [text]
            for i, sentence in enumerate(sentences):
                yield {"event": "delta",
                       "data": {"text": ("" if i == 0 else " ") + sentence}}

        answer = None
        if route.intent in ("greeting", "thanks", "help") and \
                prep["agent_mode"] != CODEMIND_ID:
            answer = chat_answer(prep["question"], route)
            yield from _sentence_deltas(answer.text)
        elif route.intent in ("coding", "conversation", "creative") or \
                prep["agent_mode"] == CODEMIND_ID:
            # v5: coding/chat/creative generate via server AI with a
            # tailored prompt (CodeMind-1B when active); manual
            # CodeMind non-coding redirects via answer_question.
            config = env_llm_config()
            manual_redirect = (
                prep["agent_mode"] == CODEMIND_ID
                and route.intent != "coding"
            )
            streamed = ""
            ai_error = None
            ai_error_detail = None
            if config is not None and not manual_redirect:
                prompt_intent = (
                    "codemind"
                    if prep["active_agent"] == CODEMIND_NAME
                    else route.intent
                )
                try:
                    for piece in stream_chat_text(
                        config,
                        general_messages(
                            prep["question"], prep["history"],
                            prompt_intent,
                        ),
                    ):
                        streamed += piece
                        yield {"event": "delta", "data": {"text": piece}}
                except AIError as exc:
                    ai_error = exc.category
                    ai_error_detail = exc.detail
                    streamed = ""
            if streamed.strip():
                answer = Answer(
                    question=prep["question"], text=streamed.strip(),
                    confidence=1.0, abstained=False, mode="general-ai",
                    route=route.to_dict(),
                    label=(
                        "CodeMind-1B coding answer — not from documents"
                        if prep["active_agent"] == CODEMIND_NAME
                        else AI_LABELS[route.intent]
                    ),
                )
            else:
                answer = answer_question(
                    prep["retriever"], prep["question"],
                    top_k=prep["top_k"],
                    use_llm=bool(config) and manual_redirect,
                    source=prep["source"],
                    allowed_sources=prep["allowed_sources"],
                    confidence_threshold=prep["threshold"],
                    retrieval_query=prep["retrieval_query"],
                    route=route, has_uploads=bool(prep["uploads"]),
                    history=prep["history"], agent=prep["agent_mode"],
                )
                if ai_error and not answer.ai_error:
                    answer.ai_error = ai_error
                    answer.ai_error_detail = ai_error_detail
                # Whole-text delta: sentence splitting would mangle
                # fenced code blocks in the offline coding fallback.
                yield {"event": "delta", "data": {
                    "text": answer.text.split("\n\nSources:")[0].strip(),
                }}
        else:
            self._widen_if_needed(prep)
            retriever = prep["retriever"]
            results = retriever.search(
                prep["retrieval_query"], top_k=prep["top_k"],
                source=prep["source"],
                allowed_sources=prep["allowed_sources"],
            )
            confidence = confidence_score(prep["retrieval_query"], results)
            config = env_llm_config()
            if not results or confidence < prep["threshold"]:
                if config is not None and not route.document_only:
                    streamed = ""
                    ai_error = None
                    ai_error_detail = None
                    try:
                        for piece in stream_chat_text(
                            config,
                            general_messages(prep["question"], prep["history"]),
                        ):
                            streamed += piece
                            yield {"event": "delta", "data": {"text": piece}}
                    except AIError as exc:
                        ai_error = exc.category
                        ai_error_detail = exc.detail
                    if streamed.strip():
                        answer = Answer(
                            question=prep["question"], text=streamed.strip(),
                            confidence=confidence, abstained=False,
                            results=results, mode="general-ai",
                            route=route.to_dict(), label=GENERAL_LABEL,
                        )
                    else:
                        answer = Answer(
                            question=prep["question"], text=ABSTAIN_MESSAGE,
                            confidence=confidence, abstained=True,
                            results=results, mode="extractive",
                            ai_error=ai_error,
                            ai_error_detail=ai_error_detail,
                            llm_error=(
                                f"AI unavailable ({ai_error.replace('_', ' ')}) "
                                "— answered from documents instead."
                                if ai_error else None
                            ),
                            route=route.to_dict(),
                        )
                        yield from _sentence_deltas(answer.text)
                else:
                    # Reuse answer_question for the honest-abstain /
                    # CV-upload guidance wording (no AI call happens
                    # on this path: document-only or no AI configured).
                    answer = answer_question(
                        retriever, prep["question"], top_k=prep["top_k"],
                        use_llm=config is not None,
                        source=prep["source"],
                        allowed_sources=prep["allowed_sources"],
                        confidence_threshold=prep["threshold"],
                        retrieval_query=prep["retrieval_query"],
                        route=route, has_uploads=bool(prep["uploads"]),
                        history=prep["history"], agent=prep["agent_mode"],
                    )
                    yield from _sentence_deltas(
                        answer.text.split("\n\nSources:")[0].strip()
                    )
            else:
                streamed = ""
                ai_error = None
                ai_error_detail = None
                if config is not None:
                    from .answer import SYSTEM_PROMPT, _grounded_prompt
                    prompt, _cites = _grounded_prompt(prep["question"], results)
                    try:
                        for piece in stream_chat_text(config, [
                            {"role": "system", "content": SYSTEM_PROMPT},
                            {"role": "user", "content": prompt},
                        ]):
                            streamed += piece
                            yield {"event": "delta", "data": {"text": piece}}
                    except AIError as exc:
                        ai_error = exc.category
                        ai_error_detail = exc.detail
                        streamed = ""
                if streamed.strip():
                    citations = [
                        Citation(
                            i, r.chunk.source, r.chunk.heading,
                            r.chunk.chunk_id,
                            dataset=str(r.chunk.metadata.get("dataset", "")),
                            row_id=r.chunk.metadata.get("row_id"),
                        )
                        for i, r in enumerate(results[:4], start=1)
                    ]
                    from .answer import _sources_used
                    answer = Answer(
                        question=prep["question"],
                        text=streamed.strip() + "\n\n" + format_citations(citations),
                        confidence=confidence, abstained=False,
                        citations=citations, results=results, mode="ai",
                        route=route.to_dict(),
                        sources_used=_sources_used(results, citations),
                    )
                else:
                    answer = extractive_answer(
                        prep["question"], results, confidence
                    )
                    answer.route = route.to_dict()
                    from .answer import _sources_used
                    answer.sources_used = _sources_used(
                        results, answer.citations
                    )
                    if ai_error:
                        answer.ai_error = ai_error
                        answer.ai_error_detail = ai_error_detail
                        answer.llm_error = (
                            f"AI unavailable ({ai_error.replace('_', ' ')}) "
                            "— answered from documents instead."
                        )
                    yield from _sentence_deltas(
                        answer.text.split("\n\nSources:")[0].strip()
                    )
        images: list = []
        if image_future is not None:
            try:
                images = image_future.result(timeout=2.8)
            except Exception:
                images = []
        executor.shutdown(wait=False)
        answer.active_agent = prep["active_agent"]
        answer.agent_mode = prep["agent_mode"]
        answer.auto_switched = prep["auto_switched"]
        yield {"event": "done", "data": self._body_from_answer(prep, answer, images)}


def make_handler(app: RagWebApp):
    class Handler(BaseHTTPRequestHandler):
        server_version = "DocuMindAI/4.0"
        sys_version = ""  # do not fingerprint the Python version

        def log_message(self, format, *args):  # noqa: A002 - stdlib name
            # Keep the console clean and never log request bodies or
            # headers (uploads and questions are private user data).
            pass

        # -- helpers ---------------------------------------------------

        def _security_headers(self) -> None:
            for name, value in SECURITY_HEADERS.items():
                self.send_header(name, value)
            # Same-origin only: no Access-Control-Allow-Origin is
            # ever emitted, so cross-origin browser reads are blocked
            # by the browser's same-origin policy.

        def _send_json(self, status: int, payload: dict,
                       extra_headers: dict | None = None) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self._security_headers()
            for name, value in (extra_headers or {}).items():
                self.send_header(name, value)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def send_error(self, code, message=None, explain=None):
            # Generic JSON for malformed requests too — never the
            # stdlib HTML error page, never internals.
            try:
                self._send_json(code, {"error": "Request could not be processed."})
            except Exception:
                pass

        def _client_id(self) -> str:
            # Behind the hosting proxy (Render) the socket address is
            # the proxy, so honour the first X-Forwarded-For entry
            # for rate-limit bucketing. Spoofing it only evades the
            # spoofer's own limit; it grants no access.
            forwarded = self.headers.get("X-Forwarded-For") or ""
            first = forwarded.split(",")[0].strip()
            if first and re.fullmatch(r"[0-9A-Fa-f:.]{3,45}", first):
                return first
            return self.client_address[0] if self.client_address else "unknown"

        def _rate_limited(self, bucket: str | None = None) -> bool:
            """True (and 429 already sent) when over the limit."""
            client = self._client_id()
            buckets = ["general"] + ([bucket] if bucket else [])
            for name in buckets:
                allowed, retry_after = app.rate_limiter.check(client, name)
                if not allowed:
                    self._send_json(
                        429,
                        {"error": (
                            "Too many requests — please wait a moment "
                            "and try again."
                        ), "code": "rate_limited"},
                        {"Retry-After": str(retry_after)},
                    )
                    return True
            return False

        def _read_json(self, max_bytes: int):
            if (self.headers.get("Transfer-Encoding") or "").lower() == "chunked":
                return None, (400, {"error": "Chunked request bodies are not supported."})
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = 0
            if length <= 0:
                return None, (400, {"error": "Invalid or empty request body."})
            if length > max_bytes:
                return None, (413, {"error": "Request body is too large."})
            raw = self.rfile.read(length)
            if len(raw) != length:
                return None, (400, {"error": "Request body was incomplete."})
            try:
                return json.loads(raw.decode("utf-8")), None
            except (ValueError, UnicodeDecodeError):
                return None, (400, {"error": "Request body must be valid JSON."})

        # -- routes ------------------------------------------------------

        def do_GET(self):  # noqa: N802 - stdlib handler API
            if self._rate_limited():
                return
            try:
                self._handle_get()
            except (BrokenPipeError, ConnectionResetError):
                pass
            except Exception:  # never leak stack traces (or keys)
                self._send_json(500, {"error": "Internal error. Please try again."})

        def _handle_get(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            if path in ("/", "/index.html"):
                body = INDEX_HTML.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                if "gzip" in (self.headers.get("Accept-Encoding") or ""):
                    body = gzip.compress(body, compresslevel=6)
                    self.send_header("Content-Encoding", "gzip")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-cache")
                self._security_headers()
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(body)
            elif path == "/api/health":
                self._send_json(200, app.health())
            elif path == "/api/sources":
                session_id = parse_qs(parsed.query).get("session_id", [None])[0]
                if session_id is not None and not valid_session_id(session_id):
                    self._send_json(400, {"error": "Invalid session_id."})
                    return
                self._send_json(200, app.sources(session_id))
            else:
                self._send_json(404, {"error": f"Not found: {path}"})

        def do_HEAD(self):  # noqa: N802 - stdlib handler API
            self.do_GET()

        def do_DELETE(self):  # noqa: N802 - stdlib handler API
            if self._rate_limited():
                return
            parsed = urlparse(self.path)
            if parsed.path == "/api/session":
                session_id = parse_qs(parsed.query).get("session_id", [None])[0]
                status, body = app.clear_session(session_id)
                self._send_json(status, body)
            else:
                self._send_json(404, {"error": f"Not found: {parsed.path}"})

        def _method_not_allowed(self) -> None:
            # Includes OPTIONS: same-origin only, so no CORS
            # preflight is ever granted.
            self._send_json(
                405, {"error": "Method not allowed."},
                {"Allow": "GET, HEAD, POST, DELETE"},
            )

        do_OPTIONS = _method_not_allowed  # noqa: N815
        do_PUT = _method_not_allowed  # noqa: N815
        do_PATCH = _method_not_allowed  # noqa: N815

        def do_POST(self):  # noqa: N802 - stdlib handler API
            path = urlparse(self.path).path
            bucket = (
                "ask" if path in ("/api/ask", "/api/ask/stream")
                else "upload" if path == "/api/upload"
                else None
            )
            if self._rate_limited(bucket):
                return
            routes = {
                "/api/ask": (MAX_ASK_BODY_BYTES, app.ask),
                "/api/upload": (MAX_UPLOAD_BODY_BYTES, app.upload),
                "/api/session/clear": (
                    MAX_ASK_BODY_BYTES,
                    lambda payload: app.clear_session(
                        payload.get("session_id") if isinstance(payload, dict) else None
                    ),
                ),
            }
            if path == "/api/ask/stream":
                payload, error = self._read_json(MAX_ASK_BODY_BYTES)
                if error:
                    self._send_json(*error)
                    return
                # Peek at the first event so validation failures
                # (e.g. model coming soon) are real HTTP 400s, not
                # 200s with an SSE error event.
                events = app.ask_stream(payload)
                try:
                    first = next(events)
                except StopIteration:
                    first = None
                except Exception:
                    self._send_json(500, {"error": "Internal error. Please try again."})
                    return
                if first is not None and first.get("event") == "error":
                    self._send_json(400, first["data"])
                    return
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("X-Accel-Buffering", "no")
                self._security_headers()
                self.end_headers()
                try:
                    def _all_events():
                        if first is not None:
                            yield first
                        yield from events

                    for event in _all_events():
                        chunk = (
                            f"event: {event['event']}\n"
                            f"data: {json.dumps(event['data'], ensure_ascii=False)}\n\n"
                        )
                        self.wfile.write(chunk.encode("utf-8"))
                        self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError):
                    pass
                return
            if path not in routes:
                self._send_json(404, {"error": f"Not found: {path}"})
                return
            max_bytes, handler = routes[path]
            payload, error = self._read_json(max_bytes)
            if error:
                self._send_json(*error)
                return
            try:
                status, body = handler(payload)
            except Exception:  # never leak stack traces (or keys) to the client
                status, body = 500, {"error": "Internal error. Please try again."}
            self._send_json(status, body)

    return Handler

def serve(
    corpus: str | Path,
    datasets: str | Path | None = None,
    *,
    host: str = "127.0.0.1",
    port: int = 8000,
) -> None:
    app = RagWebApp.from_directories(corpus, datasets)
    server = ThreadingHTTPServer((host, port), make_handler(app))
    health = app.health()
    print(
        f"DocuMind AI: http://{host}:{port} "
        f"({health['documents']} sources, {health['chunks']} chunks). Ctrl+C to stop."
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
