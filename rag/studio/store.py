"""Temporary file store for generated studio files.

Files live in a private temp directory for STUDIO_FILE_TTL_SECONDS
(default 1 hour) and are addressed by an unguessable random id. Old
files are pruned on every write and read; total size and count are
capped so a busy free-tier instance never fills its disk.
"""

from __future__ import annotations

import os
import re
import secrets
import shutil
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path

ID_RE = re.compile(r"^[A-Za-z0-9_-]{16,64}$")


def _env_int(name: str, default: int, low: int, high: int) -> int:
    try:
        return max(low, min(high, int(os.environ.get(name, default))))
    except ValueError:
        return default


@dataclass
class StoredFile:
    file_id: str
    path: Path
    filename: str
    mime: str
    size: int
    created: float
    owner: str = ""


class FileStore:
    def __init__(self, root: str | Path | None = None, *, ttl_seconds: int | None = None,
                 max_files: int | None = None, max_bytes: int | None = None):
        self.root = Path(root) if root else Path(tempfile.mkdtemp(prefix="documind-studio-"))
        self.root.mkdir(parents=True, exist_ok=True)
        self.ttl = ttl_seconds if ttl_seconds is not None else \
            _env_int("STUDIO_FILE_TTL_SECONDS", 3600, 60, 7 * 86400)
        self.max_files = max_files or _env_int("STUDIO_MAX_FILES", 600, 10, 100_000)
        self.max_bytes = max_bytes or _env_int("STUDIO_MAX_BYTES", 200_000_000, 1_000_000, 10**10)
        self._files: dict[str, StoredFile] = {}
        self._lock = threading.Lock()

    def _drop(self, file_id: str) -> None:
        item = self._files.pop(file_id, None)
        if item is not None:
            try:
                item.path.unlink()
            except OSError:
                pass

    def cleanup(self, now: float | None = None) -> int:
        now = now if now is not None else time.time()
        with self._lock:
            expired = [k for k, v in self._files.items() if now - v.created > self.ttl]
            for k in expired:
                self._drop(k)
            ordered = sorted(self._files.values(), key=lambda v: v.created)
            total = sum(v.size for v in ordered)
            while ordered and (len(self._files) > self.max_files or total > self.max_bytes):
                oldest = ordered.pop(0)
                total -= oldest.size
                self._drop(oldest.file_id)
            return len(expired)

    def put(self, data: bytes, *, filename: str, mime: str, owner: str = "") -> StoredFile:
        self.cleanup()
        file_id = secrets.token_urlsafe(18)
        path = self.root / file_id
        path.write_bytes(data)
        item = StoredFile(file_id, path, filename, mime, len(data), time.time(), owner)
        with self._lock:
            self._files[file_id] = item
        self.cleanup()
        return item

    def get(self, file_id: str) -> StoredFile | None:
        if not isinstance(file_id, str) or not ID_RE.match(file_id):
            return None
        self.cleanup()
        with self._lock:
            item = self._files.get(file_id)
        if item is None or not item.path.exists():
            return None
        return item

    def read(self, file_id: str) -> tuple[StoredFile, bytes] | None:
        item = self.get(file_id)
        if item is None:
            return None
        try:
            return item, item.path.read_bytes()
        except OSError:
            return None

    def clear(self) -> None:
        with self._lock:
            for k in list(self._files):
                self._drop(k)
        shutil.rmtree(self.root, ignore_errors=True)
        self.root.mkdir(parents=True, exist_ok=True)
