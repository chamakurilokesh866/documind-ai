"""Minimal TrueType reader + glyph subsetter (standard library only).

Used by the PDF renderer to embed the bundled Noto fonts (SIL OFL 1.1)
so English and every Indian script render in generated PDFs. The
subsetter keeps glyph ids stable (unused glyphs become empty), which
lets the PDF use Identity-H encoding with CIDToGIDMap /Identity.
"""

from __future__ import annotations

import struct
from functools import lru_cache
from pathlib import Path


class TTFont:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.data = self.path.read_bytes()
        d = self.data
        num_tables = struct.unpack(">H", d[4:6])[0]
        self.tables: dict[str, tuple[int, int]] = {}
        for i in range(num_tables):
            rec = d[12 + 16 * i: 28 + 16 * i]
            tag = rec[:4].decode("latin-1")
            _cs, off, length = struct.unpack(">III", rec[4:16])
            self.tables[tag] = (off, length)
        head = self.table("head")
        self.units_per_em = struct.unpack(">H", head[18:20])[0]
        self.bbox = struct.unpack(">hhhh", head[36:44])
        self.index_to_loc = struct.unpack(">h", head[50:52])[0]
        hhea = self.table("hhea")
        self.ascent, self.descent = struct.unpack(">hh", hhea[4:8])
        n_hmetrics = struct.unpack(">H", hhea[34:36])[0]
        self.num_glyphs = struct.unpack(">H", self.table("maxp")[4:6])[0]
        hmtx = self.table("hmtx")
        adv = [struct.unpack(">H", hmtx[4 * i: 4 * i + 2])[0]
               for i in range(n_hmetrics)]
        last = adv[-1] if adv else 0
        self.advances = adv + [last] * (self.num_glyphs - n_hmetrics)
        self.cap_height = self.ascent
        if "OS/2" in self.tables:
            os2 = self.table("OS/2")
            if len(os2) >= 90 and struct.unpack(">H", os2[:2])[0] >= 2:
                self.cap_height = struct.unpack(">h", os2[88:90])[0]
        self.italic_angle = 0
        loca = self.table("loca")
        if self.index_to_loc == 0:
            self.loca = [2 * struct.unpack(">H", loca[2 * i: 2 * i + 2])[0]
                         for i in range(self.num_glyphs + 1)]
        else:
            self.loca = [struct.unpack(">I", loca[4 * i: 4 * i + 4])[0]
                         for i in range(self.num_glyphs + 1)]
        self.cmap = self._parse_cmap()
        self.name = self.path.stem

    def table(self, tag: str) -> bytes:
        off, length = self.tables[tag]
        return self.data[off: off + length]

    # -- cmap -----------------------------------------------------------
    def _parse_cmap(self) -> dict[int, int]:
        cmap = self.table("cmap")
        n = struct.unpack(">H", cmap[2:4])[0]
        best = None
        for i in range(n):
            pid, eid, off = struct.unpack(">HHI", cmap[4 + 8 * i: 12 + 8 * i])
            fmt = struct.unpack(">H", cmap[off: off + 2])[0]
            score = {(3, 10, 12): 3, (0, 4, 12): 3, (3, 1, 4): 2,
                     (0, 3, 4): 2}.get((pid, eid, fmt), 0)
            if score and (best is None or score > best[0]):
                best = (score, off, fmt)
        if best is None:
            return {}
        _s, off, fmt = best
        out: dict[int, int] = {}
        if fmt == 12:
            ngroups = struct.unpack(">I", cmap[off + 12: off + 16])[0]
            for g in range(ngroups):
                start, end, gid = struct.unpack(
                    ">III", cmap[off + 16 + 12 * g: off + 28 + 12 * g])
                for cp in range(start, end + 1):
                    out[cp] = gid + cp - start
            return out
        segx2 = struct.unpack(">H", cmap[off + 6: off + 8])[0]
        seg = segx2 // 2
        ends = struct.unpack(">%dH" % seg, cmap[off + 14: off + 14 + segx2])
        base = off + 16 + segx2
        starts = struct.unpack(">%dH" % seg, cmap[base: base + segx2])
        deltas = struct.unpack(">%dh" % seg, cmap[base + segx2: base + 2 * segx2])
        ro_base = base + 2 * segx2
        ranges = struct.unpack(">%dH" % seg, cmap[ro_base: ro_base + segx2])
        for i in range(seg):
            for cp in range(starts[i], ends[i] + 1):
                if cp == 0xFFFF:
                    continue
                if ranges[i] == 0:
                    gid = (cp + deltas[i]) & 0xFFFF
                else:
                    addr = ro_base + 2 * i + ranges[i] + 2 * (cp - starts[i])
                    gid = struct.unpack(">H", cmap[addr: addr + 2])[0]
                    if gid:
                        gid = (gid + deltas[i]) & 0xFFFF
                if gid:
                    out[cp] = gid
        return out

    def has(self, ch: str) -> bool:
        return ord(ch) in self.cmap

    def gid(self, ch: str) -> int:
        return self.cmap.get(ord(ch), 0)

    def advance(self, gid: int) -> int:
        return self.advances[gid] if 0 <= gid < len(self.advances) else 0

    # -- subsetting ------------------------------------------------------
    def _glyph(self, gid: int) -> bytes:
        off, _ = self.tables["glyf"]
        return self.data[off + self.loca[gid]: off + self.loca[gid + 1]]

    def _components(self, gid: int) -> list[int]:
        g = self._glyph(gid)
        if len(g) < 10 or struct.unpack(">h", g[:2])[0] >= 0:
            return []
        out, p = [], 10
        while p + 4 <= len(g):
            flags, comp = struct.unpack(">HH", g[p: p + 4])
            out.append(comp)
            p += 4 + (4 if flags & 0x1 else 2)
            if flags & 0x8:
                p += 2
            elif flags & 0x40:
                p += 4
            elif flags & 0x80:
                p += 8
            if not flags & 0x20:
                break
        return out

    def subset(self, gids: set[int]) -> bytes:
        keep = {0} | {g for g in gids if 0 <= g < self.num_glyphs}
        todo = list(keep)
        while todo:
            for comp in self._components(todo.pop()):
                if comp not in keep and comp < self.num_glyphs:
                    keep.add(comp)
                    todo.append(comp)
        glyf = bytearray()
        loca = [0]
        for gid in range(self.num_glyphs):
            if gid in keep:
                g = self._glyph(gid)
                glyf += g
                if len(glyf) % 4:
                    glyf += b"\0" * (4 - len(glyf) % 4)
            loca.append(len(glyf))
        head = bytearray(self.table("head"))
        head[8:12] = b"\0\0\0\0"
        head[50:52] = struct.pack(">h", 1)
        tables = {
            "head": bytes(head),
            "hhea": self.table("hhea"),
            "maxp": self.table("maxp"),
            "hmtx": self.table("hmtx"),
            "loca": struct.pack(">%dI" % len(loca), *loca),
            "glyf": bytes(glyf),
        }
        for tag in ("cvt ", "fpgm", "prep", "OS/2"):
            if tag in self.tables:
                tables[tag] = self.table(tag)
        return _build_sfnt(tables)


def _checksum(data: bytes) -> int:
    data = data + b"\0" * (-len(data) % 4)
    return sum(struct.unpack(">%dI" % (len(data) // 4), data)) & 0xFFFFFFFF


def _build_sfnt(tables: dict[str, bytes]) -> bytes:
    tags = sorted(tables)
    n = len(tags)
    es = 1
    while (1 << (es + 1)) <= n:
        es += 1
    search = (1 << es) * 16
    header = struct.pack(">IHHHH", 0x00010000, n, search, es, n * 16 - search)
    offset = 12 + 16 * n
    dir_, body = b"", b""
    for tag in tags:
        data = tables[tag]
        dir_ += tag.encode("latin-1") + struct.pack(
            ">III", _checksum(data), offset + len(body), len(data))
        body += data + b"\0" * (-len(data) % 4)
    return header + dir_ + body


FONT_DIR = Path(__file__).resolve().parent / "fonts"


@lru_cache(maxsize=None)
def load_font(name: str) -> TTFont | None:
    path = FONT_DIR / f"{name}.ttf"
    if not path.exists():
        return None
    try:
        return TTFont(path)
    except (OSError, struct.error, KeyError, IndexError):
        return None
