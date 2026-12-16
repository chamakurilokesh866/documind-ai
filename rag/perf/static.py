"""v16 static delivery: gzip once, strong ETags, 304s and versioned URLs.

Pages (HTML) are served with "Cache-Control: no-cache" plus an ETag, so
a browser revalidates cheaply (304, no body). Their /static/*.js|css
references get a "?v=<content hash>" suffix; a versioned asset request
is cached for a year (immutable) because a new deploy changes the hash
and therefore the URL. Unversioned asset requests still revalidate.
"""

from __future__ import annotations

import gzip
import hashlib
import re
from functools import lru_cache
from typing import Callable

IMMUTABLE = "public, max-age=31536000, immutable"
REVALIDATE = "no-cache"
_ASSET_REF = re.compile(r'((?:src|href)=")(/static/[A-Za-z0-9_.-]+\.(?:js|css))(")')


@lru_cache(maxsize=64)
def prepared(content: str | bytes) -> tuple[bytes, str, bytes]:
    """(raw bytes, strong ETag, gzip bytes) - computed once per content."""
    body = content.encode("utf-8") if isinstance(content, str) else content
    etag = '"' + hashlib.sha256(body).hexdigest()[:20] + '"'
    return body, etag, gzip.compress(body, compresslevel=6)


def version_of(content: str | bytes) -> str:
    return prepared(content)[1].strip('"')[:10]


def versioned_page(html: str, lookup: Callable[[str], str | bytes | None]) -> str:
    """Append ?v=<hash> to same-origin /static asset references."""
    def repl(m: re.Match) -> str:
        content = lookup(m.group(2))
        if content is None:
            return m.group(0)
        return m.group(1) + m.group(2) + "?v=" + version_of(content) + m.group(3)
    return _ASSET_REF.sub(repl, html)


def send_asset(handler, content: str | bytes, content_type: str, query: str = "",
               extra: dict | None = None) -> None:
    body, etag, gz = prepared(content)
    is_html = content_type.startswith("text/html")
    cache = IMMUTABLE if (not is_html and "v=" in (query or "")) else REVALIDATE
    inm = handler.headers.get("If-None-Match") or ""
    if etag in inm:
        handler.send_response(304)
        handler.send_header("ETag", etag)
        handler.send_header("Cache-Control", cache)
        handler.send_header("Vary", "Accept-Encoding")
        handler._security_headers()
        handler.end_headers()
        return
    handler.send_response(200)
    handler.send_header("Content-Type", content_type)
    if len(body) > 512 and "gzip" in (handler.headers.get("Accept-Encoding") or ""):
        body = gz
        handler.send_header("Content-Encoding", "gzip")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("ETag", etag)
    handler.send_header("Cache-Control", cache)
    handler.send_header("Vary", "Accept-Encoding")
    for name, value in (extra or {}).items():
        handler.send_header(name, value)
    handler._security_headers()
    handler.end_headers()
    if handler.command != "HEAD":
        handler.wfile.write(body)
