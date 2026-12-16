"""Answer from a web link (v16).

fetch_page() downloads one public web page safely:

* http/https only, ports 80/443 only, no credentials in the URL;
* every DNS answer must be a public (global) IP. The connection is
  pinned to the checked IP, so DNS rebinding cannot swap in a private
  address between the check and the connect;
* redirects are followed manually (max 4), each hop re-checked;
* 2 MB body cap (5 MB for PDFs), 12 s overall deadline;
* HTML, plain text and PDF only.

The readable text is indexed into the user's session as a document
(so normal retrieval, citations and the "source" filter all work)
with the URL written into the document header for citation.
"""

from __future__ import annotations

import hashlib
import http.client
import ipaddress
import re
import socket
import ssl
import time
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

MAX_HTML_BYTES = 2 * 1024 * 1024
MAX_PDF_BYTES = 5 * 1024 * 1024
MAX_TEXT_CHARS = 200_000
DEADLINE_SECONDS = 12.0
MAX_REDIRECTS = 4
ALLOWED_PORTS = {80, 443}
USER_AGENT = ("Mozilla/5.0 (compatible; DocuMindAI/16; "
              "+https://documind-ai-h4cm.onrender.com)")


class LinkError(ValueError):
    """User-facing fetch failure (safe to show)."""


def _check_ip(ip_text: str) -> None:
    ip = ipaddress.ip_address(ip_text.split("%", 1)[0])
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    if (not ip.is_global or ip.is_multicast or ip.is_private
            or ip.is_loopback or ip.is_link_local or ip.is_reserved
            or ip.is_unspecified):
        raise LinkError("That address is private or local, so it can't be fetched.")


def validate_url(url) -> tuple[str, str, int, str]:
    """(scheme, host, port, normalised_url) or LinkError."""
    if not isinstance(url, str) or not url.strip():
        raise LinkError("Paste a web link that starts with http:// or https://.")
    url = url.strip()
    if len(url) > 2000:
        raise LinkError("That link is too long.")
    if not re.match(r"^https?://", url, re.I):
        url = "https://" + url if re.match(r"^[\w.-]+\.[a-z]{2,}(/|$)", url, re.I) else url
    parts = urlsplit(url)
    scheme = (parts.scheme or "").lower()
    if scheme not in ("http", "https"):
        raise LinkError("Only http:// and https:// links are supported.")
    if parts.username or parts.password:
        raise LinkError("Links with a username or password are not allowed.")
    host = (parts.hostname or "").strip().lower().rstrip(".")
    if not host:
        raise LinkError("That link has no website name.")
    try:
        port = parts.port or (443 if scheme == "https" else 80)
    except ValueError:
        raise LinkError("That link has an invalid port.") from None
    if port not in ALLOWED_PORTS:
        raise LinkError("Only standard web ports (80 and 443) are allowed.")
    if host == "localhost" or host.endswith((".localhost", ".local", ".internal", ".lan")):
        raise LinkError("That address is private or local, so it can't be fetched.")
    try:
        _check_ip(host)  # literal IPs are checked directly
    except ValueError as exc:
        if isinstance(exc, LinkError):
            raise
    return scheme, host, port, parts._replace(fragment="").geturl()


def resolve_public(host: str, port: int) -> str:
    """First public IP for host; every answer must be public."""
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except (socket.gaierror, UnicodeError, OSError):
        raise LinkError("Couldn't find that website (DNS lookup failed).") from None
    ips = []
    for info in infos:
        ip = info[4][0]
        _check_ip(ip)
        ips.append(ip)
    if not ips:
        raise LinkError("Couldn't find that website (DNS lookup failed).")
    return ips[0]


class _PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self, host, ip, port, timeout):
        super().__init__(host, port, timeout=timeout,
                         context=ssl.create_default_context())
        self._ip = ip

    def connect(self):
        sock = socket.create_connection((self._ip, self.port), self.timeout)
        self.sock = self._context.wrap_socket(sock, server_hostname=self.host)


class _PinnedHTTP(http.client.HTTPConnection):
    def __init__(self, host, ip, port, timeout):
        super().__init__(host, port, timeout=timeout)
        self._ip = ip

    def connect(self):
        self.sock = socket.create_connection((self._ip, self.port), self.timeout)


def _open(scheme, host, ip, port, timeout):
    cls = _PinnedHTTPS if scheme == "https" else _PinnedHTTP
    return cls(host, ip, port, timeout)


def fetch_page(url: str, *, resolver=resolve_public, opener=_open,
               deadline_seconds: float = DEADLINE_SECONDS) -> dict:
    """{"url", "final_url", "content_type", "body"} or LinkError."""
    deadline = time.monotonic() + deadline_seconds
    current = url
    for _hop in range(MAX_REDIRECTS + 1):
        scheme, host, port, current = validate_url(current)
        ip = resolver(host, port)
        remaining = deadline - time.monotonic()
        if remaining <= 0.5:
            raise LinkError("The website took too long to answer.")
        parts = urlsplit(current)
        path = parts.path or "/"
        if parts.query:
            path += "?" + parts.query
        conn = opener(scheme, host, ip, port, min(remaining, 8.0))
        try:
            conn.request("GET", path, headers={
                "Host": parts.netloc.split("@")[-1],
                "User-Agent": USER_AGENT,
                "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9,"
                          "application/pdf;q=0.8,*/*;q=0.1",
                "Accept-Language": "en-IN,en;q=0.9,hi;q=0.8",
                "Accept-Encoding": "identity",
            })
            resp = conn.getresponse()
            if resp.status in (301, 302, 303, 307, 308):
                location = resp.getheader("Location") or ""
                if not location:
                    raise LinkError("The website sent a broken redirect.")
                current = urljoin(current, location)
                continue
            if resp.status >= 400:
                raise LinkError(f"The website answered with an error (HTTP {resp.status}).")
            ctype = (resp.getheader("Content-Type") or "").lower()
            is_pdf = "application/pdf" in ctype or path.lower().split("?")[0].endswith(".pdf")
            if not is_pdf and not any(t in ctype for t in (
                    "text/html", "application/xhtml", "text/plain", "text/markdown")) \
                    and ctype:
                raise LinkError("That link is not a web page, text or PDF.")
            cap = MAX_PDF_BYTES if is_pdf else MAX_HTML_BYTES
            declared = resp.getheader("Content-Length")
            if declared and declared.isdigit() and int(declared) > cap:
                raise LinkError("That page is too large to read (max 2 MB, PDFs 5 MB).")
            chunks, total = [], 0
            while True:
                if time.monotonic() > deadline:
                    raise LinkError("The website took too long to answer.")
                block = resp.read(65536)
                if not block:
                    break
                total += len(block)
                if total > cap:
                    raise LinkError("That page is too large to read (max 2 MB, PDFs 5 MB).")
                chunks.append(block)
            return {"url": url, "final_url": current,
                    "content_type": "application/pdf" if is_pdf else (ctype or "text/html"),
                    "body": b"".join(chunks)}
        except LinkError:
            raise
        except (OSError, http.client.HTTPException, ssl.SSLError):
            raise LinkError("Couldn't connect to that website.") from None
        finally:
            conn.close()
    raise LinkError("Too many redirects.")


_SKIP = {"script", "style", "noscript", "svg", "template", "iframe",
         "nav", "footer", "form", "button", "select", "aside", "canvas"}
_BLOCK = {"p", "div", "section", "article", "main", "li", "ul", "ol", "br",
          "tr", "table", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote",
          "pre", "header", "dd", "dt", "figcaption", "hr"}


class _Readable(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.title = ""
        self.description = ""
        self._skip = 0
        self._in_title = False
        self._heading = None

    def handle_starttag(self, tag, attrs):
        if tag in _SKIP:
            self._skip += 1
        elif tag == "title":
            self._in_title = True
        elif tag == "meta":
            a = {k.lower(): (v or "") for k, v in attrs}
            if a.get("name", "").lower() in ("description", "og:description") \
                    or a.get("property", "").lower() == "og:description":
                self.description = self.description or a.get("content", "")[:500]
        if tag in _BLOCK:
            self.parts.append("\n")
        if tag in ("h1", "h2", "h3") and not self._skip:
            self.parts.append("## ")
        if tag == "li" and not self._skip:
            self.parts.append("- ")

    def handle_startendtag(self, tag, attrs):
        if tag in ("br", "hr"):
            self.parts.append("\n")
        elif tag == "meta":
            self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if tag in _SKIP:
            self._skip = max(0, self._skip - 1)
        elif tag == "title":
            self._in_title = False
        if tag in _BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if self._in_title:
            self.title += data
            return
        if not self._skip:
            self.parts.append(data)


def _decode(body: bytes, content_type: str) -> str:
    match = re.search(r"charset=([\w-]+)", content_type or "")
    charset = match.group(1) if match else None
    if not charset:
        head = body[:4096].decode("ascii", "ignore")
        meta = re.search(r"<meta[^>]+charset=[\"']?([\w-]+)", head, re.I)
        charset = meta.group(1) if meta else "utf-8"
    try:
        return body.decode(charset, errors="replace")
    except LookupError:
        return body.decode("utf-8", errors="replace")


def readable_text(body: bytes, content_type: str = "text/html") -> tuple[str, str]:
    """(title, readable text) from an HTML or text body."""
    text = _decode(body, content_type)
    if "html" not in (content_type or "") and not re.search(r"<html|<body|<p[ >]", text[:5000], re.I):
        lines = [ln.rstrip() for ln in text.splitlines()]
        return "", re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()[:MAX_TEXT_CHARS]
    parser = _Readable()
    try:
        parser.feed(text)
        parser.close()
    except Exception:  # malformed HTML: keep what was parsed
        pass
    raw = "".join(parser.parts)
    lines = []
    for line in raw.splitlines():
        line = re.sub(r"[ \t\u00a0]+", " ", line).strip()
        if line in ("##", "-"):
            continue
        lines.append(line)
    out = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    title = re.sub(r"\s+", " ", parser.title).strip()[:200]
    if parser.description and parser.description not in out[:2000]:
        out = parser.description.strip() + "\n\n" + out
    return title, out[:MAX_TEXT_CHARS]


def source_name(url: str, title: str = "") -> str:
    """Readable session filename for a web page (shown in citations).

    "PM Kisan Yojana - Eligibility (gov.example).md" when the page has a
    Latin-script title, otherwise "web-<host>-<hash>.md". The upload
    filename sanitiser only allows a small character set, so non-Latin
    titles fall back to the host form (the title is still in the text).
    """
    host = (urlsplit(url).hostname or "page").lower()
    host = re.sub(r"^www\.", "", host)
    clean = re.sub(r"[^A-Za-z0-9 ()-]+", " ", title or "")
    clean = re.sub(r"\s+", " ", clean).strip(" -")[:70].strip(" -")
    if len(re.sub(r"[^A-Za-z]", "", clean)) >= 4:
        return f"{clean} ({host[:40]}).md"
    slug = re.sub(r"[^a-z0-9]+", "-", host).strip("-")[:40] or "page"
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()[:8]
    return f"web-{slug}-{digest}.md"


def build_document(page: dict) -> tuple[str, str, str]:
    """(filename, title, document text) ready for session indexing."""
    if page["content_type"] == "application/pdf":
        from ..uploads import UploadError, extract_upload_text
        try:
            text = extract_upload_text("page.pdf", page["body"])
        except UploadError as exc:
            raise LinkError(str(exc)) from None
        title = ""
    else:
        title, text = readable_text(page["body"], page["content_type"])
    if len(re.sub(r"\s+", "", text)) < 40:
        raise LinkError("Couldn't find readable text on that page (it may need "
                        "JavaScript or a login).")
    final = page["final_url"]
    title = title or (urlsplit(final).hostname or "Web page")
    doc = f"Source URL: {final}\nTitle: {title}\n\n{text}"
    return source_name(final, title), title, doc
