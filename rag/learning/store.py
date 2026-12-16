"""Storage for learning data: Supabase when configured, else local JSONL.

Tables / files (see supabase/migrations/20261216_learning_feedback.sql):
  documind_feedback       one row per thumbs up/down (+ optional correction)
  documind_conversations  opted-in, PII-scrubbed question/answer turns
  (reviews)               status changes for corrections (local file only;
                          on Supabase the feedback row's status is patched)

Env:
  LEARNING_BACKEND   auto (default) | local | supabase
  LEARNING_DIR       local folder (default data/learning)
  SUPABASE_URL + SUPABASE_SERVICE_ROLE_KEY  (same as the app database)

Supabase writes happen on a background thread with a short timeout; on any
error the row is written to the local JSONL instead, so feedback is never
lost and the request is never slowed down by the database.
"""
from __future__ import annotations

import json
import os
import threading
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

FEEDBACK_TABLE = "documind_feedback"
CONVERSATIONS_TABLE = "documind_conversations"
_KINDS = {"feedback": FEEDBACK_TABLE, "conversations": CONVERSATIONS_TABLE,
          "reviews": None}


class LocalBackend:
    name = "local"

    def __init__(self, directory: str | Path):
        self.dir = Path(directory)
        self._lock = threading.Lock()
        self.version = 0

    def _file(self, kind: str) -> Path:
        return self.dir / f"{kind}.jsonl"

    def append(self, kind: str, row: dict) -> None:
        with self._lock:
            self.dir.mkdir(parents=True, exist_ok=True)
            with self._file(kind).open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            self.version += 1

    def read(self, kind: str, limit: int = 20000) -> list[dict]:
        path = self._file(kind)
        if not path.exists():
            return []
        rows = []
        with self._lock:
            lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
        for line in lines[-limit:]:
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict):
                rows.append(row)
        return rows

    def set_status(self, row_id: str, status: str, when: str) -> bool:
        self.append("reviews", {"id": row_id, "status": status, "at": when})
        return True

    def feedback_rows(self, limit: int = 20000) -> list[dict]:
        rows = self.read("feedback", limit)
        statuses = {r.get("id"): r.get("status") for r in self.read("reviews")}
        for row in rows:
            if row.get("id") in statuses:
                row["status"] = statuses[row["id"]]
        return rows


class SupabaseBackend:
    name = "supabase"

    def __init__(self, url: str, key: str, fallback: LocalBackend,
                 timeout: float = 6.0):
        self._base = url.rstrip("/") + "/rest/v1"
        self._key = key
        self._timeout = timeout
        self.fallback = fallback
        self.version = 0
        self.last_error: str | None = None

    def _request(self, method: str, table: str, *, params=None,
                 payload=None, prefer: str | None = None):
        query = urllib.parse.urlencode(params or [])
        url = f"{self._base}/{table}" + (f"?{query}" if query else "")
        headers = {"apikey": self._key, "Authorization": f"Bearer {self._key}",
                   "Accept": "application/json",
                   "User-Agent": "DocuMindAI/15.1-learning"}
        data = None
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if prefer:
            headers["Prefer"] = prefer
        req = urllib.request.Request(url, data=data, headers=headers,
                                     method=method)
        with urllib.request.urlopen(req, timeout=self._timeout) as resp:
            raw = resp.read()
        if not raw:
            return []
        parsed = json.loads(raw.decode("utf-8"))
        return parsed if isinstance(parsed, list) else [parsed]

    def _insert(self, kind: str, row: dict) -> None:
        try:
            self._request("POST", _KINDS[kind], payload=row,
                          prefer="return=minimal")
            self.last_error = None
        except (urllib.error.URLError, TimeoutError, ValueError, OSError) as exc:
            code = getattr(exc, "code", None)
            self.last_error = f"http_{code}" if code else "unavailable"
            self.fallback.append(kind, row)
        self.version += 1

    def append(self, kind: str, row: dict, *, background: bool = True) -> None:
        if _KINDS.get(kind) is None:
            self.fallback.append(kind, row)
            return
        if background:
            threading.Thread(target=self._insert, args=(kind, row),
                             daemon=True).start()
        else:
            self._insert(kind, row)

    def read(self, kind: str, limit: int = 20000) -> list[dict]:
        table = _KINDS.get(kind)
        rows: list[dict] = []
        if table is not None:
            try:
                rows = self._request("GET", table, params=[
                    ("select", "*"), ("order", "created_at.asc"),
                    ("limit", str(int(limit)))])
            except (urllib.error.URLError, TimeoutError, ValueError, OSError):
                self.last_error = "unavailable"
                rows = []
        # rows that could not reach Supabase live in the local fallback
        return rows + self.fallback.read(kind, limit)

    def set_status(self, row_id: str, status: str, when: str) -> bool:
        try:
            self._request("PATCH", FEEDBACK_TABLE,
                          params=[("id", f"eq.{row_id}")],
                          payload={"status": status, "reviewed_at": when},
                          prefer="return=minimal")
            self.version += 1
            return True
        except (urllib.error.URLError, TimeoutError, ValueError, OSError):
            return self.fallback.set_status(row_id, status, when)

    def feedback_rows(self, limit: int = 20000) -> list[dict]:
        rows = self.read("feedback", limit)
        statuses = {r.get("id"): r.get("status")
                    for r in self.fallback.read("reviews")}
        for row in rows:
            if row.get("id") in statuses:
                row["status"] = statuses[row["id"]]
        return rows


def backend_from_env(env=None):
    env = os.environ if env is None else env
    local = LocalBackend(env.get("LEARNING_DIR", "").strip()
                         or "data/learning")
    choice = (env.get("LEARNING_BACKEND") or "auto").strip().lower()
    url = (env.get("SUPABASE_URL") or "").strip()
    key = (env.get("SUPABASE_SERVICE_ROLE_KEY") or "").strip()
    if choice == "local":
        return local
    if url and key and url.startswith("https://") and choice in ("auto", "supabase"):
        return SupabaseBackend(url, key, local)
    return local
