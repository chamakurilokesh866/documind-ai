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
- ``POST /api/ask``              {question, top_k, source, session_id, llm}
- ``POST /api/upload``           {session_id, filename, content_base64 | text}
- ``POST /api/test-key``         {llm: {base_url, model, api_key}}
- ``DELETE /api/session``        ?session_id=... clears uploads
- ``POST /api/session/clear``    {session_id}

Uploads live only in server memory for the session (TTL + caps, see
``rag/uploads.py``). A bring-your-own AI key is used for that single
request's provider call and is never stored or logged.
"""

from __future__ import annotations

import base64
import binascii
import gzip
import hashlib
import html
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .answer import (
    CONFIDENCE_THRESHOLD,
    answer_question,
    confidence_score,
    env_llm_config,
    extractive_answer,
    format_citations,
    stream_llm_text,
    test_llm_connection,
    validate_llm_config,
)
from .images import search_images, wants_images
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
)

MAX_ASK_BODY_BYTES = 128 * 1024
# Base64 inflates by ~4/3; allow a 10 MB file plus JSON overhead.
MAX_UPLOAD_BODY_BYTES = int(MAX_UPLOAD_BYTES * 1.4) + 64 * 1024
MAX_QUESTION_CHARS = 2000
UPLOADS_SOURCE = "__uploads__"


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
        # regenerate) answer instantly. Keyed without the API key.
        self._cache: dict[str, tuple[float, dict]] = {}
        self._cache_lock = threading.Lock()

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
            "documents": len(self._sources),
            "chunks": len(self.retriever.chunks),
            "sources": self._sources,
            "features": {
                "upload": True,
                "ocr": "browser",
                "byok_ai": True,
                "server_ai_configured": env_llm_config() is not None,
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

    # -- AI key ------------------------------------------------------------

    def test_key(self, payload) -> tuple[int, dict]:
        if not isinstance(payload, dict):
            return 400, {"error": "Request body must be a JSON object."}
        config, error = validate_llm_config(payload.get("llm", payload))
        if error:
            return 400, {"ok": False, "error": error}
        if config is None:
            return 400, {"ok": False, "error": "Enter a provider, model and API key first."}
        ok, message = test_llm_connection(config)
        return 200, {"ok": ok, "message": message}

    # -- ask ---------------------------------------------------------------

    def _prepare(self, payload) -> tuple[dict | None, tuple[int, dict] | None]:
        """Validate an ask payload once for /api/ask and /api/ask/stream."""
        if not isinstance(payload, dict):
            return None, (400, {"error": "Request body must be a JSON object."})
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
        llm_config, llm_error = validate_llm_config(payload.get("llm"))
        if llm_error:
            return None, (400, {"error": llm_error})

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

        want_images = payload.get("images")
        if not isinstance(want_images, bool):
            want_images = wants_images(question)

        return {
            "question": question,
            "top_k": top_k,
            "session_id": session_id,
            "llm_config": llm_config,
            "history": clean_history,
            "uploads": uploads,
            "retriever": retriever,
            "source": source,
            "allowed_sources": allowed_sources,
            "threshold": threshold,
            "retrieval_query": retrieval_query,
            "want_images": want_images,
        }, None

    def _cache_key(self, prep: dict) -> str:
        llm = prep["llm_config"]
        raw = json.dumps({
            "q": prep["question"].lower(),
            "rq": prep["retrieval_query"].lower(),
            "top_k": prep["top_k"],
            "source": prep["source"],
            "allowed": sorted(prep["allowed_sources"] or []),
            "uploads": [(d["source"], d["chunks"], d["characters"]) for d in prep["uploads"]],
            "session": prep["session_id"] if prep["uploads"] else None,
            "model": llm.model if llm else None,
            "base": llm.base_url if llm else None,
            "images": prep["want_images"],
        }, sort_keys=True)
        return hashlib.sha1(raw.encode()).hexdigest()

    def _body_from_answer(self, prep: dict, answer, images: list) -> dict:
        data = answer.to_dict()
        body = data["answer"].split("\n\nSources:")[0].strip()
        return {
            "question": prep["question"],
            "answer": body,
            "answer_full": data["answer"],
            "citations": data["citations"],
            "confidence": data["confidence"],
            "abstained": data["abstained"],
            "mode": data["mode"],
            "llm_error": data["llm_error"],
            "chunks": data["retrieved"],
            "uploads": prep["uploads"],
            "images": images,
        }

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
        # Image retrieval runs in parallel and can never block the answer.
        executor = ThreadPoolExecutor(max_workers=1)
        image_future = (
            executor.submit(search_images, prep["question"], limit=4, timeout=3.0)
            if prep["want_images"] else None
        )
        answer = answer_question(
            prep["retriever"],
            prep["question"],
            top_k=prep["top_k"],
            use_llm=True,
            source=prep["source"],
            allowed_sources=prep["allowed_sources"],
            llm_config=prep["llm_config"],
            confidence_threshold=prep["threshold"],
            retrieval_query=prep["retrieval_query"],
        )
        images: list = []
        if image_future is not None:
            try:
                images = image_future.result(timeout=3.6)
            except Exception:
                images = []
        executor.shutdown(wait=False)
        body = self._body_from_answer(prep, answer, images)
        if prep["llm_config"] is None and not body.get("llm_error"):
            with self._cache_lock:
                if len(self._cache) > 128:
                    self._cache.clear()
                self._cache[cache_key] = (time.time(), json.loads(json.dumps(body)))
        return 200, body

    def ask_stream(self, payload):
        """Yield SSE event dicts: delta* then done (or error).

        Extractive answers stream sentence by sentence; AI mode
        streams provider tokens when available and falls back to
        extractive streaming on any provider error.
        """
        prep, error = self._prepare(payload)
        if error:
            yield {"event": "error", "data": error[1]}
            return
        executor = ThreadPoolExecutor(max_workers=1)
        image_future = (
            executor.submit(search_images, prep["question"], limit=4, timeout=3.0)
            if prep["want_images"] else None
        )
        retriever = prep["retriever"]
        results = retriever.search(
            prep["retrieval_query"], top_k=prep["top_k"],
            source=prep["source"], allowed_sources=prep["allowed_sources"],
        )
        confidence = confidence_score(prep["retrieval_query"], results)
        yield {"event": "meta", "data": {"confidence": round(confidence, 4)}}
        answer = None
        if not results or confidence < prep["threshold"]:
            from .answer import ABSTAIN_MESSAGE, Answer
            answer = Answer(
                question=prep["question"], text=ABSTAIN_MESSAGE,
                confidence=confidence, abstained=True, results=results,
            )
            yield {"event": "delta", "data": {"text": ABSTAIN_MESSAGE}}
        else:
            config = prep["llm_config"] or env_llm_config()
            streamed = ""
            if config is not None:
                try:
                    for piece in stream_llm_text(prep["question"], results, config):
                        streamed += piece
                        yield {"event": "delta", "data": {"text": piece}}
                except Exception:
                    streamed = ""
            if streamed.strip():
                from .answer import Answer, Citation
                citations = [
                    Citation(
                        i, r.chunk.source, r.chunk.heading, r.chunk.chunk_id,
                        dataset=str(r.chunk.metadata.get("dataset", "")),
                        row_id=r.chunk.metadata.get("row_id"),
                    )
                    for i, r in enumerate(results[:4], start=1)
                ]
                answer = Answer(
                    question=prep["question"],
                    text=streamed.strip() + "\n\n" + format_citations(citations),
                    confidence=confidence, abstained=False,
                    citations=citations, results=results, mode="llm",
                )
            else:
                answer = extractive_answer(prep["question"], results, confidence)
                if config is not None:
                    answer.llm_error = (
                        "AI provider request failed, so this answer is extractive. "
                        "Check your AI settings (key, model, base URL)."
                    )
                body_text = answer.text.split("\n\nSources:")[0].strip()
                # Stream sentence by sentence for a ChatGPT-like feel.
                from .ingest import split_sentences
                sentences = split_sentences(body_text) or [body_text]
                for i, sentence in enumerate(sentences):
                    yield {"event": "delta",
                           "data": {"text": ("" if i == 0 else " ") + sentence}}
        images: list = []
        if image_future is not None:
            try:
                images = image_future.result(timeout=3.6)
            except Exception:
                images = []
        executor.shutdown(wait=False)
        yield {"event": "done", "data": self._body_from_answer(prep, answer, images)}


_CSP = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "worker-src 'self' blob: https://cdn.jsdelivr.net; "
    "connect-src 'self' https://cdn.jsdelivr.net; "
    "img-src 'self' data: blob:; "
    "style-src 'unsafe-inline'; "
    "base-uri 'none'; form-action 'self'"
)


def make_handler(app: RagWebApp):
    class Handler(BaseHTTPRequestHandler):
        server_version = "DocuMindAI/2.0"

        def log_message(self, format, *args):  # noqa: A002 - stdlib name
            # Keep the console clean and, importantly, never log request
            # bodies or headers: BYOK API keys travel in /api/ask bodies.
            pass

        def _send_json(self, status: int, payload: dict) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def _read_json(self, max_bytes: int):
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = 0
            if length <= 0 or length > max_bytes:
                return None, (400, {"error": "Invalid or oversized request body."})
            raw = self.rfile.read(length)
            try:
                return json.loads(raw.decode("utf-8")), None
            except (ValueError, UnicodeDecodeError):
                return None, (400, {"error": "Request body must be valid JSON."})

        def do_GET(self):  # noqa: N802 - stdlib handler API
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
                self.send_header("Content-Security-Policy", _CSP)
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Referrer-Policy", "no-referrer")
                self.end_headers()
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

        def do_DELETE(self):  # noqa: N802 - stdlib handler API
            parsed = urlparse(self.path)
            if parsed.path == "/api/session":
                session_id = parse_qs(parsed.query).get("session_id", [None])[0]
                status, body = app.clear_session(session_id)
                self._send_json(status, body)
            else:
                self._send_json(404, {"error": f"Not found: {parsed.path}"})

        def do_POST(self):  # noqa: N802 - stdlib handler API
            path = urlparse(self.path).path
            routes = {
                "/api/ask": (MAX_ASK_BODY_BYTES, app.ask),
                "/api/upload": (MAX_UPLOAD_BODY_BYTES, app.upload),
                "/api/test-key": (MAX_ASK_BODY_BYTES, app.test_key),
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
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.end_headers()
                try:
                    for event in app.ask_stream(payload):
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
