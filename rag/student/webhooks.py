"""HTTP wiring for the Student Hub (kept out of rag/web.py).

rag/web.py calls: handle_get(handler, path, query), post_routes(app, user),
inject(page_html) and static_content(path) -- same pattern as rag/studio.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from . import service

STATIC_DIR = Path(__file__).resolve().parent / "static"
MAX_BODY = 64 * 1024
_STATIC = {
    "/static/student.js": ("student.js", "text/javascript; charset=utf-8"),
    "/static/student.css": ("student.css", "text/css; charset=utf-8"),
}


@lru_cache(maxsize=4)
def _static(name: str) -> bytes:
    return (STATIC_DIR / name).read_bytes()


def static_content(path: str):
    entry = _STATIC.get(path)
    return _static(entry[0]) if entry else None


def inject(page: str) -> str:
    """Add student.css/js to the India-first UI (after studio.js if present)."""
    if "/static/india.js" not in page or "/static/student.js" in page:
        return page
    page = page.replace("</head>", '<link rel="stylesheet" href="/static/student.css">\n</head>', 1)
    return page.replace("</body>", '<script src="/static/student.js" defer></script>\n</body>', 1)


def handle_get(handler, path: str, query: str = "") -> bool:
    if path in _STATIC:
        from ..perf.static import send_asset
        name, ctype = _STATIC[path]
        send_asset(handler, _static(name), ctype, query)
        return True
    if path == "/api/student/meta":
        handler._send_json(200, service.meta())
        return True
    return False


def post_routes(app, user) -> dict:
    return {
        "/api/student/ask": (MAX_BODY, lambda p: service.ask(p, user)),
        "/api/student/schemes": (MAX_BODY, lambda p: service.match(p, user)),
        "/api/student/predict": (MAX_BODY, lambda p: service.predict(p, user)),
        "/api/student/plan": (MAX_BODY, lambda p: service.plan(p, user)),
    }
