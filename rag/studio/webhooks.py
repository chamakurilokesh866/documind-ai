"""HTTP wiring for the studio (kept out of rag/web.py on purpose).

rag/web.py calls three small hooks:
  * handle_get(handler, path, query)  -> True when it served the request
  * post_routes(app, user)            -> extra POST routes
  * inject(page_html)                 -> adds studio.css/studio.js to the UI
"""

from __future__ import annotations

from functools import lru_cache

from pathlib import Path
from urllib.parse import parse_qs, quote

from .service import default_studio

STATIC_DIR = Path(__file__).resolve().parent / "static"
POST_PATHS = ("/api/studio/document", "/api/studio/draft", "/api/studio/intent")
# Rate-limited like /api/ask (they may call the LLM); intent is a cheap regex.
HEAVY_PATHS = ("/api/studio/document", "/api/studio/draft")
MAX_BODY = 1_500_000
_STATIC = {
    "/static/studio.js": ("studio.js", "text/javascript; charset=utf-8"),
    "/static/studio.css": ("studio.css", "text/css; charset=utf-8"),
}
_INLINE_OK = ("application/pdf", "text/html; charset=utf-8")


@lru_cache(maxsize=8)
def _static(name: str) -> bytes:
    return (STATIC_DIR / name).read_bytes()


def static_content(path: str) -> bytes | None:
    """Studio asset bytes for a /static path (None when not ours)."""
    entry = _STATIC.get(path)
    return _static(entry[0]) if entry else None


def inject(page: str) -> str:
    """Add the studio assets to the India-first UI (not the classic UI)."""
    if "/static/india.js" not in page or "/static/studio.js" in page:
        return page
    page = page.replace("</head>", '<link rel="stylesheet" href="/static/studio.css">\n</head>', 1)
    return page.replace("</body>", '<script src="/static/studio.js" defer></script>\n</body>', 1)


def _disposition(filename: str, inline: bool) -> str:
    ascii_name = "".join(c if c.isascii() and (c.isalnum() or c in "._-") else "-"
                         for c in filename).strip("-") or "document"
    if ascii_name.startswith(".") or ascii_name.split(".")[0].strip("-") == "":
        ascii_name = "document" + ascii_name[ascii_name.rfind("."):]
    kind = "inline" if inline else "attachment"
    return f"{kind}; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(filename)}"


def _send_bytes(handler, status: int, body: bytes, content_type: str,
                extra: dict | None = None) -> None:
    handler.send_response(status)
    handler.send_header("Content-Type", content_type)
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Cache-Control", "no-store")
    handler._security_headers()
    for k, v in (extra or {}).items():
        handler.send_header(k, v)
    handler.end_headers()
    if handler.command != "HEAD":
        handler.wfile.write(body)


def handle_get(handler, path: str, query: str = "") -> bool:
    if path in _STATIC:
        from ..perf.static import send_asset
        name, ctype = _STATIC[path]
        send_asset(handler, _static(name), ctype, query)
        return True
    if path == "/api/studio/meta":
        handler._send_json(200, default_studio().meta())
        return True
    if path.startswith("/api/download/"):
        file_id = path[len("/api/download/"):]
        found = default_studio().download(file_id)
        if found is None:
            handler._send_json(404, {"error": "This file has expired or does not exist. "
                                              "Please generate it again.",
                                     "code": "file_expired"})
            return True
        item, data = found
        inline = parse_qs(query or "").get("inline", ["0"])[0] == "1" and item.mime in _INLINE_OK
        extra = {"Content-Disposition": _disposition(item.filename, inline)}
        if inline and item.mime.startswith("text/html"):
            # Generated HTML has no scripts; keep it locked down anyway.
            extra["Content-Security-Policy"] = (
                "default-src 'none'; style-src 'unsafe-inline'; img-src data:; "
                "frame-ancestors 'none'")
        _send_bytes(handler, 200, data, item.mime, extra)
        return True
    return False


def post_routes(app, user) -> dict:
    studio = default_studio()
    return {
        "/api/studio/document": (MAX_BODY, lambda p: studio.document(p, app=app, user=user)),
        "/api/studio/draft": (MAX_BODY, lambda p: studio.draft(p, app=app, user=user)),
        "/api/studio/intent": (MAX_BODY, studio.intent),
    }
