"""Studio service: request validation, generation, rendering, storage.

Transport-independent (unit-testable without sockets); rag/studio/
webhooks.py wires it into the stdlib HTTP handler.
"""

from __future__ import annotations

import threading
from typing import Callable

from ..languages import LANGUAGES, public_languages, resolve_reply_language
from ..uploads import valid_session_id
from .doc import Doc, doc_from_obj, plain, slug
from .drafts import KINDS, TONES, draft_message
from .generate import generate_document
from .intent import detect_intent
from .render import render
from .store import FileStore
from .templates import (FORMAT_ORDER, FORMATS, TEMPLATES, public_templates,
                        template_style)

MAX_PROMPT = 4000


def _shaping() -> str:
    from .pdf import shaping_engine
    return shaping_engine()


class Studio:
    def __init__(self, store: FileStore | None = None,
                 llm: Callable[[list[dict]], str] | None = None):
        self.store = store or FileStore()
        self.llm = llm

    # -- metadata --------------------------------------------------------
    def meta(self) -> dict:
        return {
            "templates": public_templates(),
            "formats": [{"id": f, "label": FORMATS[f][2]} for f in FORMAT_ORDER],
            "draft_kinds": [{"id": k, "label": v} for k, v in KINDS.items()],
            "tones": [{"id": k, "label": v} for k, v in TONES.items()],
            "languages": public_languages(),
            "pdf_indic_shaping": _shaping(),
            "auto_send": False,
        }

    def intent(self, payload) -> tuple[int, dict]:
        if not isinstance(payload, dict) or not isinstance(payload.get("text"), str):
            return 400, {"error": "Field 'text' is required."}
        picker = payload.get("reply_language")
        picker = picker if isinstance(picker, str) else None
        return 200, {"intent": detect_intent(payload["text"][:MAX_PROMPT], picker)}

    # -- context -----------------------------------------------------------
    def _source_text(self, payload: dict, app=None, user=None) -> tuple[str, list[str]]:
        texts: list[str] = []
        used: list[str] = []
        text = payload.get("text")
        if isinstance(text, str) and text.strip():
            texts.append(text[:60_000])
            used.append("pasted text")
        if app is not None and payload.get("document_id") is not None:
            title, doc_text, error = app._resolve_doc_text(
                user, {"document_id": payload.get("document_id")})
            if not error and doc_text:
                texts.append(doc_text[:60_000])
                used.append(title)
        sid = payload.get("session_id")
        if app is not None and payload.get("use_uploads", True) and valid_session_id(sid):
            store = getattr(app, "sessions", None)
            sessions = getattr(store, "_sessions", {}) if store is not None else {}
            lock = getattr(store, "_lock", None) or threading.Lock()
            with lock:
                session = sessions.get(sid)
                chunks = list(session.chunks) if session is not None else []
            by_source: dict[str, list] = {}
            for c in chunks:
                by_source.setdefault(c.source, []).append(c)
            for source, items in by_source.items():
                items.sort(key=lambda c: c.index)
                texts.append("\n".join(c.text for c in items)[:40_000])
                used.append(source)
        return "\n\n".join(texts)[:60_000], used

    # -- documents -----------------------------------------------------------
    def document(self, payload, *, app=None, user=None) -> tuple[int, dict]:
        if not isinstance(payload, dict):
            return 400, {"error": "Request body must be a JSON object."}
        prompt = payload.get("prompt")
        prompt = prompt.strip() if isinstance(prompt, str) else ""
        raw_doc = payload.get("doc") if isinstance(payload.get("doc"), dict) else None
        if not prompt and raw_doc is None:
            return 400, {"error": "Field 'prompt' is required."}
        if len(prompt) > MAX_PROMPT:
            return 400, {"error": f"Prompt is too long (max {MAX_PROMPT} characters)."}
        guess = detect_intent(prompt) if prompt else None
        guess = guess if guess and guess.get("kind") == "document" else {}
        template = payload.get("template") or guess.get("template") or "report"
        if template not in TEMPLATES:
            return 400, {"error": "Unknown template.", "templates": list(TEMPLATES)}
        primary = payload.get("format") or guess.get("format") or "pdf"
        if primary not in FORMATS:
            return 400, {"error": "Unknown format.", "formats": list(FORMAT_ORDER)}
        wanted = payload.get("formats")
        if isinstance(wanted, list) and wanted:
            formats = [f for f in wanted if f in FORMATS]
            if not formats:
                return 400, {"error": "Unknown formats.", "formats": list(FORMAT_ORDER)}
        else:
            formats = list(FORMAT_ORDER)
        formats = [primary] + [f for f in formats if f != primary]
        language = payload.get("language")
        if language not in LANGUAGES:
            picker = payload.get("reply_language")
            language = resolve_reply_language(prompt or "", picker if isinstance(picker, str) else None)
        title = str(payload.get("title") or "")[:200]
        source_text, used = self._source_text(payload, app, user)
        if raw_doc is not None:
            doc = doc_from_obj(raw_doc, template=template, language=language,
                               fallback_title=title or plain(str(raw_doc.get("title") or "Document")))
            if not doc.blocks:
                return 400, {"error": "Document has no content."}
        else:
            doc = generate_document(prompt, template=template, language=language,
                                    source_text=source_text, title=title, llm=self.llm)
        owner = str(user["id"]) if isinstance(user, dict) and user.get("id") is not None else ""
        files = []
        name = slug(plain(doc.title), "documind-document")
        for fmt in formats:
            mime, ext, label = FORMATS[fmt]
            data = render(doc, fmt)
            item = self.store.put(data, filename=f"{name}.{ext}", mime=mime, owner=owner)
            files.append({"format": fmt, "label": label, "filename": item.filename,
                          "mime": mime, "size": item.size, "id": item.file_id,
                          "url": f"/api/download/{item.file_id}"})
        heads = [plain(h["text"]) for h in doc.headings(1)][:12]
        excerpt = next((plain(b["text"]) for b in doc.blocks if b["type"] == "paragraph"), "")
        return 200, {"document": {
            "title": plain(doc.title), "subtitle": plain(doc.subtitle),
            "template": doc.template, "template_label": template_style(doc.template)["label"],
            "language": doc.language, "source": doc.source, "notes": doc.notes,
            "sources_used": used, "primary": primary, "files": files,
            "preview": {"headings": heads, "excerpt": excerpt[:400],
                        "blocks": len(doc.blocks), "tables": len(doc.tables())},
            "doc": doc.to_dict(),
            "pdf_indic_shaping": _shaping(),
        }}

    # -- drafts -----------------------------------------------------------------
    def draft(self, payload, *, app=None, user=None) -> tuple[int, dict]:
        if not isinstance(payload, dict):
            return 400, {"error": "Request body must be a JSON object."}
        prompt = payload.get("prompt")
        prompt = prompt.strip() if isinstance(prompt, str) else ""
        if not prompt:
            return 400, {"error": "Field 'prompt' is required."}
        if len(prompt) > MAX_PROMPT:
            return 400, {"error": f"Prompt is too long (max {MAX_PROMPT} characters)."}
        guess = detect_intent(prompt) or {}
        kind = payload.get("kind") or guess.get("draft_kind") or "email"
        if kind not in KINDS:
            return 400, {"error": "Unknown message type.", "kinds": list(KINDS)}
        tone = payload.get("tone") or guess.get("tone") or "formal"
        if tone not in TONES:
            return 400, {"error": "Unknown tone.", "tones": list(TONES)}
        language = payload.get("language")
        if language not in LANGUAGES:
            picker = payload.get("reply_language")
            language = resolve_reply_language(prompt, picker if isinstance(picker, str) else None)
        try:
            variant = max(0, min(20, int(payload.get("variant") or 0)))
        except (TypeError, ValueError):
            variant = 0
        context, _used = self._source_text(
            {**payload, "use_uploads": bool(payload.get("use_uploads", False))}, app, user)
        result = draft_message(prompt, kind=kind, tone=tone, language=language,
                               recipient=str(payload.get("recipient") or "")[:120],
                               to=str(payload.get("to") or "")[:200],
                               variant=variant, context=context[:4000], llm=self.llm)
        result["prompt"] = prompt
        return 200, {"draft": result}

    def download(self, file_id: str):
        return self.store.read(file_id)


_DEFAULT: Studio | None = None
_DEFAULT_LOCK = threading.Lock()


def default_studio() -> Studio:
    global _DEFAULT
    with _DEFAULT_LOCK:
        if _DEFAULT is None:
            _DEFAULT = Studio()
        return _DEFAULT
