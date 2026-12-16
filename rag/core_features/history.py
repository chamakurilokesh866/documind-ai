"""Chat history sync and shareable read-only links (v16).

Conversations: stored in Supabase (tables documind_conversations and
documind_shares, see supabase/migrations/20261216_core_features.sql)
when SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are set. Without
Supabase the UI keeps chats in browser localStorage only ("local").

Shares: Supabase when configured, else a SQLite file
(DOCUMIND_FEATURES_DB, default data/documind_features.db). On Render's
free tier that disk is ephemeral, so the API reports persistent=false.

Ownership: a signed-in user owns their chats ("u:<id>"). A guest
browser sends a random 32-64 hex device key (X-DocuMind-Owner); only
its SHA-256 is stored ("d:<hash>"), so the database never holds the
key that grants access.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import sqlite3
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

OWNER_HEADER = "X-DocuMind-Owner"
MAX_TURNS = 80
MAX_TURN_CHARS = 12000
MAX_TITLE = 120
MAX_CHATS_LISTED = 50
SHARE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{8,32}$")
CHAT_ID_RE = re.compile(r"^[A-Za-z0-9_-]{4,64}$")


class HistoryError(Exception):
    def __init__(self, category: str):
        super().__init__(category)
        self.category = category


def owner_key(user: dict | None, header_value: str | None) -> str | None:
    if user and user.get("id") is not None:
        return "u:" + str(user["id"])[:64]
    value = (header_value or "").strip()
    if re.fullmatch(r"[A-Fa-f0-9]{32,64}", value):
        return "d:" + hashlib.sha256(value.lower().encode()).hexdigest()
    return None


def _safe_url(url) -> str | None:
    if isinstance(url, str) and re.match(r"^https?://", url) and len(url) <= 500:
        return url
    return None


def clean_title(title) -> str:
    title = re.sub(r"\s+", " ", str(title or "")).strip()
    return title[:MAX_TITLE] or "Untitled chat"


def clean_turns(turns) -> list[dict]:
    """Keep role, text and a few citation fields. Drops everything else."""
    out = []
    if not isinstance(turns, list):
        return out
    for turn in turns[-MAX_TURNS:]:
        if not isinstance(turn, dict):
            continue
        role = turn.get("role")
        if role not in ("user", "assistant"):
            continue
        content = str(turn.get("content") or "")[:MAX_TURN_CHARS]
        item = {"role": role, "content": content}
        if turn.get("hidden") is True:
            item["hidden"] = True
        if role == "assistant":
            if isinstance(turn.get("question"), str):
                item["question"] = turn["question"][:2000]
            data = turn.get("data") if isinstance(turn.get("data"), dict) else {}
            cites = []
            for c in (data.get("citations") or turn.get("citations") or [])[:10]:
                if isinstance(c, dict):
                    cites.append({k: v for k, v in {
                        "n": c.get("n") if isinstance(c.get("n"), int) else None,
                        "title": str(c.get("title") or c.get("source") or "")[:200] or None,
                        "source": str(c.get("source") or "")[:200] or None,
                        "url": _safe_url(c.get("url")),
                    }.items() if v is not None})
            if cites:
                item["citations"] = cites
        out.append(item)
    return out


# ------------------------------------------------------------------ backends
class SupabaseHistory:
    kind = "supabase"
    persistent = True

    def __init__(self, url: str, key: str, timeout: float = 4.0):
        base = url.strip().rstrip("/")
        if not base.endswith("/rest/v1"):
            base += "/rest/v1"
        if not re.match(r"^https://|^http://(localhost|127\.0\.0\.1)", base):
            raise HistoryError("config")
        self._base, self._key, self._timeout = base, key.strip(), timeout

    def _req(self, method, table, params=None, payload=None, prefer=None):
        query = urllib.parse.urlencode(params or [])
        url = f"{self._base}/{table}" + (f"?{query}" if query else "")
        headers = {"apikey": self._key, "Authorization": f"Bearer {self._key}",
                   "Accept": "application/json", "User-Agent": "DocuMindAI/16"}
        data = None
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if prefer:
            headers["Prefer"] = prefer
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=self._timeout) as resp:
                raw = resp.read()
        except urllib.error.HTTPError as exc:
            raise HistoryError("missing_table" if exc.code == 404 else "unavailable") from None
        except (TimeoutError, OSError, urllib.error.URLError):
            raise HistoryError("unavailable") from None
        if not raw:
            return []
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except ValueError:
            raise HistoryError("unavailable") from None
        return parsed if isinstance(parsed, list) else [parsed]

    def list_chats(self, owner):
        rows = self._req("GET", "documind_conversations", [
            ("owner_key", f"eq.{owner}"), ("select", "id,title,turns,updated_ms"),
            ("order", "updated_ms.desc"), ("limit", str(MAX_CHATS_LISTED))])
        return [{"id": r["id"], "title": r.get("title"), "turns": r.get("turns") or [],
                 "updated": r.get("updated_ms") or 0} for r in rows]

    def save_chat(self, owner, chat_id, title, turns, updated):
        self._req("POST", "documind_conversations",
                  [("on_conflict", "owner_key,id")],
                  {"owner_key": owner, "id": chat_id, "title": title,
                   "turns": turns, "updated_ms": updated},
                  prefer="resolution=merge-duplicates,return=minimal")

    def rename_chat(self, owner, chat_id, title):
        rows = self._req("PATCH", "documind_conversations",
                         [("owner_key", f"eq.{owner}"), ("id", f"eq.{chat_id}")],
                         {"title": title}, prefer="return=representation")
        return bool(rows)

    def delete_chat(self, owner, chat_id):
        rows = self._req("DELETE", "documind_conversations",
                         [("owner_key", f"eq.{owner}"), ("id", f"eq.{chat_id}")],
                         prefer="return=representation")
        return bool(rows)

    def create_share(self, share_id, owner, title, turns):
        self._req("POST", "documind_shares", None,
                  {"id": share_id, "owner_key": owner, "title": title,
                   "turns": turns}, prefer="return=minimal")

    def get_share(self, share_id):
        rows = self._req("GET", "documind_shares", [
            ("id", f"eq.{share_id}"), ("select", "id,title,turns,created_at")])
        if not rows:
            return None
        r = rows[0]
        return {"id": r["id"], "title": r.get("title"), "turns": r.get("turns") or [],
                "created": r.get("created_at")}


class SqliteShares:
    """Share links without Supabase (conversations stay in the browser)."""

    kind = "local"

    def __init__(self, path: str):
        self.persistent = path != ":memory:"
        if self.persistent:
            os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._lock = threading.Lock()
        with self._lock:
            self._conn.execute(
                "CREATE TABLE IF NOT EXISTS documind_shares (id TEXT PRIMARY KEY,"
                " owner_key TEXT, title TEXT, turns TEXT, created_at REAL)")
            self._conn.commit()

    def _local(self, *args, **kwargs):
        raise HistoryError("local")

    list_chats = save_chat = rename_chat = delete_chat = _local

    def create_share(self, share_id, owner, title, turns):
        with self._lock:
            self._conn.execute(
                "INSERT INTO documind_shares VALUES (?,?,?,?,?)",
                (share_id, owner, title, json.dumps(turns, ensure_ascii=False), time.time()))
            self._conn.commit()

    def get_share(self, share_id):
        with self._lock:
            row = self._conn.execute(
                "SELECT id,title,turns,created_at FROM documind_shares WHERE id=?",
                (share_id,)).fetchone()
        if not row:
            return None
        return {"id": row[0], "title": row[1], "turns": json.loads(row[2] or "[]"),
                "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(row[3] or 0))}


_backend = None
_backend_lock = threading.Lock()


def backend():
    global _backend
    with _backend_lock:
        if _backend is None:
            url = (os.environ.get("SUPABASE_URL") or "").strip()
            key = (os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or "").strip()
            if url and key:
                try:
                    _backend = SupabaseHistory(url, key)
                except HistoryError:
                    _backend = None
            if _backend is None:
                path = (os.environ.get("DOCUMIND_FEATURES_DB")
                        or os.path.join("data", "documind_features.db"))
                try:
                    _backend = SqliteShares(path)
                except (OSError, sqlite3.Error):
                    _backend = SqliteShares(":memory:")
        return _backend


def set_backend(value) -> None:
    """Tests: inject a backend (None resets to env)."""
    global _backend
    with _backend_lock:
        _backend = value


def status() -> dict:
    b = backend()
    return {"history": "supabase" if b.kind == "supabase" else "local",
            "shares_persistent": bool(getattr(b, "persistent", False))}


def _err(exc: HistoryError) -> tuple[int, dict]:
    if exc.category == "local":
        return 200, {"backend": "local", "chats": [],
                     "message": "Chats are kept in this browser."}
    if exc.category == "missing_table":
        return 503, {"error": "Chat history tables are missing. Run the "
                              "Supabase migration for v16.", "code": "missing_table"}
    return 503, {"error": "Chat history storage is unavailable right now.",
                 "code": "unavailable"}


def list_chats(owner) -> tuple[int, dict]:
    if owner is None:
        return 400, {"error": f"Missing {OWNER_HEADER} header."}
    try:
        return 200, {"backend": "supabase", "chats": backend().list_chats(owner)}
    except HistoryError as exc:
        return _err(exc)


def save_chat(owner, payload) -> tuple[int, dict]:
    if owner is None:
        return 400, {"error": f"Missing {OWNER_HEADER} header."}
    if not isinstance(payload, dict) or not CHAT_ID_RE.match(str(payload.get("id") or "")):
        return 400, {"error": "Field 'id' must be 4-64 chars [A-Za-z0-9_-]."}
    try:
        updated = int(payload.get("updated") or time.time() * 1000)
    except (TypeError, ValueError):
        updated = int(time.time() * 1000)
    try:
        backend().save_chat(owner, payload["id"], clean_title(payload.get("title")),
                            clean_turns(payload.get("turns")), updated)
    except HistoryError as exc:
        return _err(exc) if exc.category != "local" else (200, {"backend": "local", "saved": False})
    return 200, {"backend": "supabase", "saved": True}


def rename_chat(owner, payload) -> tuple[int, dict]:
    if owner is None:
        return 400, {"error": f"Missing {OWNER_HEADER} header."}
    if not isinstance(payload, dict) or not CHAT_ID_RE.match(str(payload.get("id") or "")):
        return 400, {"error": "Field 'id' must be 4-64 chars [A-Za-z0-9_-]."}
    title = clean_title(payload.get("title"))
    try:
        found = backend().rename_chat(owner, payload["id"], title)
    except HistoryError as exc:
        return _err(exc) if exc.category != "local" else (200, {"backend": "local", "title": title})
    return 200, {"backend": "supabase", "renamed": found, "title": title}


def delete_chat(owner, chat_id) -> tuple[int, dict]:
    if owner is None:
        return 400, {"error": f"Missing {OWNER_HEADER} header."}
    if not CHAT_ID_RE.match(chat_id or ""):
        return 400, {"error": "Invalid chat id."}
    try:
        found = backend().delete_chat(owner, chat_id)
    except HistoryError as exc:
        return _err(exc) if exc.category != "local" else (200, {"backend": "local", "deleted": False})
    return 200, {"backend": "supabase", "deleted": found}


def create_share(owner, payload) -> tuple[int, dict]:
    if not isinstance(payload, dict):
        return 400, {"error": "Request body must be a JSON object."}
    turns = clean_turns(payload.get("turns"))
    if not any(t["role"] == "assistant" for t in turns):
        return 400, {"error": "Nothing to share yet. Ask something first."}
    share_id = secrets.token_urlsafe(9)
    b = backend()
    try:
        b.create_share(share_id, owner or "anon", clean_title(payload.get("title")), turns)
    except HistoryError as exc:
        return _err(exc)
    return 200, {"id": share_id, "url": f"/share/{share_id}",
                 "persistent": bool(getattr(b, "persistent", False))}


def get_share(share_id) -> tuple[int, dict]:
    if not SHARE_ID_RE.match(share_id or ""):
        return 404, {"error": "Share link not found."}
    try:
        share = backend().get_share(share_id)
    except HistoryError as exc:
        return _err(exc)
    if not share:
        return 404, {"error": "This share link doesn't exist or has expired."}
    return 200, {"share": share}
