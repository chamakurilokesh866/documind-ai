"""DocuMind AI v16 core features, kept out of rag/web.py.

Voice in/out, OCR, chat history + share links, answer-from-a-link and
exam/study mode. rag/web.py only calls the three hooks below
(handle_get / handle_post / handle_delete) and rate_bucket(); every
route, size limit and response shape lives in this package.
"""

from __future__ import annotations

import gzip
from urllib.parse import urlsplit
import json
import re

from . import history, ocr, study, voice, weblink
from .assets import FEATURES_CSS, FEATURES_JS, SHARE_HTML, SHARE_JS

MB = 1024 * 1024
# path -> (max body bytes, rate-limit bucket)
POST_ROUTES = {
    "/api/voice/transcribe": (9 * MB, "upload"),
    "/api/voice/speak": (64 * 1024, "ask"),
    "/api/voice/neural": (64 * 1024, "ask"),
    "/api/ocr": (12 * MB, "upload"),
    "/api/link": (16 * 1024, "ask"),
    "/api/study": (256 * 1024, "ask"),
    "/api/history/save": (768 * 1024, None),
    "/api/history/rename": (16 * 1024, None),
    "/api/share": (768 * 1024, "upload"),
}
STATIC = {
    "/static/features.js": (FEATURES_JS, "text/javascript; charset=utf-8"),
    "/static/features.css": (FEATURES_CSS, "text/css; charset=utf-8"),
    "/static/share.js": (SHARE_JS, "text/javascript; charset=utf-8"),
}
SHARE_PATH = re.compile(r"^/share/([A-Za-z0-9_-]{8,32})/?$")
API_SHARE_PATH = re.compile(r"^/api/share/([A-Za-z0-9_-]{8,32})$")
HISTORY_ITEM = re.compile(r"^/api/history/([A-Za-z0-9_-]{4,64})$")


def rate_bucket(path: str) -> str | None:
    route = POST_ROUTES.get(path)
    return route[1] if route else None


def features_status() -> dict:
    try:
        from ..answer import env_llm_config
        ai = env_llm_config() is not None
    except Exception:
        ai = False
    return {
        "version": "16.0",
        "voice": voice.status(),
        "ocr": ocr.status(),
        "history": history.status(),
        "link": {"enabled": True, "max_bytes": weblink.MAX_HTML_BYTES},
        "study": {"ai": ai, "fallback": "extractive"},
    }


def _send_text(handler, text: str, content_type: str, *, extra=None) -> None:
    body = text.encode("utf-8")
    handler.send_response(200)
    handler.send_header("Content-Type", content_type)
    if "gzip" in (handler.headers.get("Accept-Encoding") or ""):
        body = gzip.compress(body, compresslevel=6)
        handler.send_header("Content-Encoding", "gzip")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Cache-Control", "no-store")
    for name, value in (extra or {}).items():
        handler.send_header(name, value)
    handler._security_headers()
    handler.end_headers()
    if handler.command != "HEAD":
        handler.wfile.write(body)


def _owner(handler, user) -> str | None:
    return history.owner_key(user, handler.headers.get(history.OWNER_HEADER))


def _effective_session(app, user, session_id):
    key = session_id
    if user is not None and getattr(app, "db", None) is not None:
        key = app._user_session_key(user)
        try:
            app._ensure_user_docs(user)
        except Exception:
            pass
    return key


def handle_get(handler, app, path: str) -> bool:
    """Serve v16 GET routes. Returns False when the path is not ours."""
    if path in STATIC:
        from ..perf.static import send_asset
        text, ctype = STATIC[path]
        send_asset(handler, text, ctype, urlsplit(handler.path).query)
        return True
    if SHARE_PATH.match(path):
        _send_text(handler, SHARE_HTML, "text/html; charset=utf-8",
                   extra={"X-Robots-Tag": "noindex"})
        return True
    if path == "/api/features/status":
        handler._send_json(200, features_status())
        return True
    if path == "/api/voice/catalog":
        from ..neural_voice import catalog
        handler._send_json(200, catalog())
        return True
    match = API_SHARE_PATH.match(path)
    if match:
        handler._send_json(*history.get_share(match.group(1)))
        return True
    if path == "/api/history":
        user, _down = handler._current_user()
        handler._send_json(*history.list_chats(_owner(handler, user)))
        return True
    return False


def handle_delete(handler, app, path: str) -> bool:
    match = HISTORY_ITEM.match(path)
    if not match:
        return False
    user, _down = handler._current_user()
    if not handler._csrf_ok(user, path):
        handler._send_csrf_error()
        return True
    handler._send_json(*history.delete_chat(_owner(handler, user), match.group(1)))
    return True


def handle_post(handler, app, path: str, user) -> bool:
    """Serve v16 POST routes (auth + CSRF already checked by web.py)."""
    route = POST_ROUTES.get(path)
    if route is None:
        return False
    payload, error = handler._read_json(route[0])
    if error:
        handler._send_json(*error)
        return True
    if path == "/api/voice/transcribe":
        result = voice.transcribe(payload)
    elif path == "/api/voice/neural":
        _send_neural(handler, payload)
        return True
    elif path == "/api/voice/speak":
        result = voice.speak(payload)
    elif path == "/api/ocr":
        result = ocr_and_index(app, user, payload)
    elif path == "/api/link":
        result = link_to_session(app, user, payload)
    elif path == "/api/study":
        result = study_set(app, user, payload)
    elif path == "/api/history/save":
        result = history.save_chat(_owner(handler, user), payload)
    elif path == "/api/history/rename":
        result = history.rename_chat(_owner(handler, user), payload)
    else:  # /api/share
        result = history.create_share(_owner(handler, user), payload)
    handler._send_json(*result)
    return True


def _send_neural(handler, payload) -> None:
    """MPEG audio when Edge neural TTS works, otherwise JSON fallback."""
    from ..neural_voice import synthesize
    text = payload.get("text") if isinstance(payload, dict) else ""
    choice = payload.get("voice") if isinstance(payload, dict) else "auto"
    if not isinstance(text, str):
        text = ""
    if not isinstance(choice, str):
        choice = "auto"
    result = synthesize(text, choice or "auto")
    audio = result.get("audio")
    if audio:
        handler.send_response(200)
        handler.send_header("Content-Type", "audio/mpeg")
        handler.send_header("Content-Length", str(len(audio)))
        handler.send_header("Cache-Control", "no-store")
        handler.send_header("X-Documind-Voice", result["voice"])
        handler.send_header("X-Documind-Language", result["language"])
        handler._security_headers()
        handler.end_headers()
        if handler.command != "HEAD":
            handler.wfile.write(audio)
        return
    handler._send_json(200, {key: value for key, value in result.items() if key != "audio"})


# ------------------------------------------------------------ actions
def ocr_and_index(app, user, payload) -> tuple[int, dict]:
    status, body = ocr.extract(payload)
    if status != 200 or not isinstance(payload, dict) or not payload.get("index"):
        return status, body
    if not body.get("text"):
        return 200, {**body, "indexed": False}
    name = str(payload.get("filename") or "scan")
    name = re.sub(r"\.[A-Za-z0-9]{1,5}$", "", name)[:60] + ".txt"
    up_status, up = app.upload({"session_id": payload.get("session_id"),
                                "filename": name, "text": body["text"]}, user)
    if up_status != 200:
        return up_status, up
    return 200, {**body, "indexed": True, "upload": up}


def link_to_session(app, user, payload) -> tuple[int, dict]:
    if not isinstance(payload, dict):
        return 400, {"error": "Request body must be a JSON object."}
    try:
        page = weblink.fetch_page(payload.get("url"))
        filename, title, document = weblink.build_document(page)
    except weblink.LinkError as exc:
        return 422, {"error": str(exc), "code": "link_error"}
    status, body = app.upload({"session_id": payload.get("session_id"),
                               "filename": filename, "text": document}, user)
    if status != 200:
        return status, body
    meta = body.get("document") or {}
    return 200, {
        "ok": True, "source": meta.get("source", filename), "title": title,
        "url": page["final_url"], "chunks": meta.get("chunks"),
        "characters": meta.get("characters"),
        "message": f"Read {title} ({meta.get('chunks')} sections). Ask anything about it.",
    }


def _material(app, user, payload) -> tuple[str, str, str | None]:
    """(title, material, error) for the study generator."""
    text = payload.get("text")
    if isinstance(text, str) and text.strip():
        title = str(payload.get("title") or "Your notes")[:120]
        return title, text[:60000], None
    session_id = payload.get("session_id")
    key = _effective_session(app, user, session_id) if session_id else None
    retriever = (app.sessions.retriever_for(key) if key else None) or app.retriever
    source = payload.get("source")
    if isinstance(source, str) and source:
        docs = app.sessions.documents_for(key) if key else []
        wanted = {d["source"] for d in docs} if source == "__uploads__" else {source}
        chunks = [c for c in retriever.chunks if c.source in wanted]
        if not chunks:
            return "", "", "That document isn't in this session any more. Upload it again."
        title = next((d.get("title") for d in docs if d["source"] in wanted),
                     None) or chunks[0].title or source
        return str(title), "\n".join(c.text for c in chunks)[:60000], None
    topic = str(payload.get("topic") or "").strip()[:200]
    if not topic:
        return "", "", "Pick an uploaded document, paste some text, or type a topic."
    results = retriever.search(topic, top_k=8)
    material = "\n".join(r.chunk.text for r in results if r.score > 0)
    return topic, material, None


def study_set(app, user, payload) -> tuple[int, dict]:
    if not isinstance(payload, dict):
        return 400, {"error": "Request body must be a JSON object."}
    title, material, error = _material(app, user, payload)
    if error:
        return 400, {"error": error}
    count = study.clamp_count(payload.get("count"))
    language = str(payload.get("language") or "").strip().lower()[:5]
    llm = None
    try:
        from ..answer import AIError, call_ai, env_llm_config
        config = env_llm_config()
        if config is not None:
            def llm(messages):
                try:
                    return call_ai(config, messages, timeout=45)
                except AIError:
                    return None
    except Exception:
        llm = None
    if not material.strip():
        if llm is None:
            return 422, {"error": "I have no sources on that topic yet. Upload a "
                                  "document or paste your notes to make a quiz."}
        material = (f"Topic: {title}. No document was given; use well-established, "
                    "uncontroversial textbook facts about this topic.")
    result = study.generate(title, material, count, language, llm=llm)
    if not result["mcqs"] and not result["flashcards"]:
        return 422, {"error": "That text is too short to make questions from. "
                              "Try a longer document."}
    return 200, {"study": result}
