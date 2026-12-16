"""Standard-library PDF renderer for studio documents.

Layout: A4, title page (band) or compact header per template, heading
hierarchy, wrapped paragraphs with **bold**, bullet/numbered lists,
styled tables (header fill, zebra rows, repeated header on page
breaks), label/value blocks, quotes, a linked table of contents with
page numbers for long documents, PDF bookmarks and "Page X of Y"
footers.

Fonts: bundled Noto Sans (Latin, ₹) plus Noto Sans for Devanagari,
Bengali, Gurmukhi, Gujarati, Odia, Tamil, Telugu, Kannada and Malayalam
(SIL OFL 1.1), embedded as subsets with a ToUnicode map so text stays
searchable/copyable. If the optional `uharfbuzz` package is installed,
Indic text is fully shaped (conjuncts, matras, reph). Without it a
built-in fallback reorders pre-base vowel signs, which keeps text
readable but conjuncts show with a visible virama; the DOCX, PPTX and
HTML outputs always shape Indic text correctly (the viewer shapes it).
"""

from __future__ import annotations

import math
import re
import unicodedata
import zlib
from functools import lru_cache

from .doc import Doc, plain, spans
from .labels import label
from .templates import template_style
from .ttf import TTFont, load_font

try:  # optional: full OpenType shaping for Indic scripts
    import uharfbuzz as _hb  # type: ignore
except Exception:  # pragma: no cover - depends on the environment
    _hb = None

PAGE_W, PAGE_H = 595.28, 841.89
ML, MR, MT, MB = 56.0, 56.0, 62.0, 66.0
CW = PAGE_W - ML - MR

ACCENT = (0.059, 0.463, 0.431)     # #0F766E teal
ACCENT_SOFT = (0.800, 0.925, 0.910)
DARK = (0.110, 0.141, 0.200)       # #1C2433
BODY = (0.200, 0.231, 0.290)
MUTED = (0.392, 0.455, 0.545)      # #64748B
ZEBRA = (0.957, 0.969, 0.980)
RULE = (0.870, 0.894, 0.925)
WHITE = (1, 1, 1)

SANS, SANS_BOLD = "NotoSans-Regular", "NotoSans-Bold"
_SCRIPT_RANGES = (
    (0x0900, 0x097F, "NotoSansDevanagari-Regular"),
    (0xA8E0, 0xA8FF, "NotoSansDevanagari-Regular"),
    (0x0980, 0x09FF, "NotoSansBengali-Regular"),
    (0x0A00, 0x0A7F, "NotoSansGurmukhi-Regular"),
    (0x0A80, 0x0AFF, "NotoSansGujarati-Regular"),
    (0x0B00, 0x0B7F, "NotoSansOriya-Regular"),
    (0x0B80, 0x0BFF, "NotoSansTamil-Regular"),
    (0x0C00, 0x0C7F, "NotoSansTelugu-Regular"),
    (0x0C80, 0x0CFF, "NotoSansKannada-Regular"),
    (0x0D00, 0x0D7F, "NotoSansMalayalam-Regular"),
)
_SCRIPT_FONTS = tuple(dict.fromkeys(name for _a, _b, name in _SCRIPT_RANGES))

_PREBASE = set("\u093f\u09bf\u09c7\u09c8\u0a3f\u0abf\u0b47\u0bc6\u0bc7\u0bc8"
               "\u0d46\u0d47\u0d48")
_SPLIT = {"\u09cb": "\u09c7\u09be", "\u09cc": "\u09c7\u09d7",
          "\u0b48": "\u0b47\u0b56", "\u0b4b": "\u0b47\u0b3e",
          "\u0b4c": "\u0b47\u0b57", "\u0bca": "\u0bc6\u0bbe",
          "\u0bcb": "\u0bc7\u0bbe", "\u0bcc": "\u0bc6\u0bd7",
          "\u0d4a": "\u0d46\u0d3e", "\u0d4b": "\u0d47\u0d3e",
          "\u0d4c": "\u0d46\u0d57"}


def shaping_engine() -> str:
    return "harfbuzz" if _hb is not None else "basic"


def _script_font(ch: str) -> str | None:
    cp = ord(ch)
    for lo, hi, name in _SCRIPT_RANGES:
        if lo <= cp <= hi:
            return name
    return None


def _is_virama(ch: str) -> bool:
    return "VIRAMA" in unicodedata.name(ch, "") or ch in "\u0d3b\u0d3c"


def _is_consonant(ch: str) -> bool:
    return unicodedata.category(ch) == "Lo" and "LETTER" in unicodedata.name(ch, "") \
        and _script_font(ch) is not None


def reorder_indic(text: str) -> str:
    """Basic visual reordering (no OpenType engine): pre-base matras move
    before their consonant cluster; two-part vowels are split."""
    text = "".join(_SPLIT.get(c, c) for c in text)
    chars = list(text)
    i = 0
    while i < len(chars):
        if chars[i] in _PREBASE and i > 0:
            j = i - 1
            if "NUKTA" in unicodedata.name(chars[j], "") and j > 0:
                j -= 1
            if _is_consonant(chars[j]):
                while j >= 2 and _is_virama(chars[j - 1]) and _is_consonant(chars[j - 2]):
                    j -= 2
                matra = chars.pop(i)
                chars.insert(j, matra)
        i += 1
    return "".join(chars)


@lru_cache(maxsize=8)
def _hb_font(name: str):
    font = load_font(name)
    if font is None or _hb is None:
        return None
    face = _hb.Face(_hb.Blob(font.data))
    return _hb.Font(face)


@lru_cache(maxsize=50_000)
def shape(name: str, text: str) -> tuple:
    """((gid, advance, xoff, yoff, unicode_text), ...) in font units."""
    font = load_font(name)
    if font is None:
        return ()
    if _hb is not None and name in _SCRIPT_FONTS:
        hbf = _hb_font(name)
        buf = _hb.Buffer()
        buf.add_codepoints([ord(c) for c in text])
        buf.guess_segment_properties()
        _hb.shape(hbf, buf, {})
        infos, pos = buf.glyph_infos, buf.glyph_positions
        clusters = sorted({info.cluster for info in infos})
        bounds = {c: (clusters[k + 1] if k + 1 < len(clusters) else len(text))
                  for k, c in enumerate(clusters)}
        seen: set[int] = set()
        out = []
        for info, p in zip(infos, pos):
            c = info.cluster
            utext = "" if c in seen else text[c: bounds[c]]
            seen.add(c)
            out.append((info.codepoint, p.x_advance, p.x_offset, p.y_offset, utext))
        return tuple(out)
    if name in _SCRIPT_FONTS:
        text = reorder_indic(text)
    out = []
    for ch in text:
        gid = font.gid(ch)
        out.append((gid, font.advance(gid), 0, 0, ch))
    return tuple(out)


def itemize(text: str, bold: bool) -> list[tuple[str, bool, str]]:
    """Split text into (font, fake_bold, text) runs by script."""
    base = SANS_BOLD if bold else SANS
    runs: list[list] = []
    for ch in text:
        name = _script_font(ch)
        if name is None:
            cur = runs[-1][0] if runs else None
            if cur in _SCRIPT_FONTS and (ch.isspace() or unicodedata.category(ch)[0] in "PNZ") \
                    and load_font(cur) and load_font(cur).has(ch) and not ch.isdigit():
                name = cur
            else:
                name = base
                f = load_font(base)
                if f is not None and not f.has(ch) and not ch.isspace():
                    for alt in _SCRIPT_FONTS:
                        af = load_font(alt)
                        if af is not None and af.has(ch):
                            name = alt
                            break
                    else:
                        ch = "?" if unicodedata.category(ch)[0] != "M" else ""
                        if not ch:
                            continue
        if runs and runs[-1][0] == name:
            runs[-1][2] += ch
        else:
            runs.append([name, bold and name in _SCRIPT_FONTS, ch])
    return [(n, fb, t) for n, fb, t in runs]


class Token:
    __slots__ = ("segs", "width", "space", "text")

    def __init__(self, text: str, bold: bool, size: float):
        self.text = text
        self.space = text.isspace()
        self.segs = []
        width = 0.0
        for name, fake, run in itemize(text, bold):
            glyphs = shape(name, run)
            upm = load_font(name).units_per_em
            w = sum(g[1] for g in glyphs) * size / upm
            self.segs.append((name, fake, glyphs, w))
            width += w
        self.width = width


def _split_long(text: str, bold: bool, size: float, max_w: float) -> list[Token]:
    parts, cur = [], ""
    for ch in text:
        if cur and unicodedata.category(ch)[0] != "M" and \
                Token(cur + ch, bold, size).width > max_w:
            parts.append(Token(cur, bold, size))
            cur = ch
        else:
            cur += ch
    if cur:
        parts.append(Token(cur, bold, size))
    return parts


def wrap(span_list, size: float, max_w: float) -> list[tuple[list, float]]:
    """Wrap (text, bold) spans into lines: [([(x, Token)], width)]."""
    lines: list[tuple[list, float]] = []
    cur: list = []
    x = 0.0

    def push():
        nonlocal cur, x
        while cur and cur[-1][1].space:
            x -= cur[-1][1].width
            cur.pop()
        lines.append((cur, x))
        cur, x = [], 0.0

    for text, bold in span_list:
        for n, part in enumerate(text.split("\n")):
            if n:
                push()
            for piece in re.findall(r"\s+|\S+", part):
                if piece.isspace():
                    piece = " "
                    if not cur:
                        continue
                tok = Token(piece, bold, size)
                if tok.space:
                    cur.append((x, tok))
                    x += tok.width
                    continue
                if x + tok.width > max_w and cur:
                    push()
                if tok.width > max_w:
                    for sub in _split_long(piece, bold, size, max_w):
                        if x + sub.width > max_w and cur:
                            push()
                        cur.append((x, sub))
                        x += sub.width
                    continue
                cur.append((x, tok))
                x += tok.width
    if cur or not lines:
        push()
    return lines


def _hex_utf16(text: str) -> str:
    return "<FEFF" + text.encode("utf-16-be").hex().upper() + ">"


def _num(v: float) -> str:
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return s if s not in ("-0", "") else "0"


class _Page:
    def __init__(self):
        self.ops: list[str] = []
        self.links: list[tuple] = []   # (rect, target_page_index, y)


class PDFRenderer:
    def __init__(self, doc: Doc):
        self.doc = doc
        self.style = template_style(doc.template)
        self.pages: list[_Page] = []
        self.page: _Page | None = None
        self.y = 0.0
        self.used: dict[str, dict[int, str]] = {}
        self.font_ids: dict[str, str] = {}
        self.headings: list[tuple[str, int, int, float]] = []
        self.cover = False

    # -- primitives ------------------------------------------------------
    def new_page(self):
        self.page = _Page()
        self.pages.append(self.page)
        self.y = PAGE_H - MT

    def ensure(self, height: float):
        if self.page is None or self.y - height < MB:
            self.new_page()

    def rect(self, x, y, w, h, fill=None, stroke=None, lw=0.6):
        ops = ["q"]
        if fill:
            ops.append("%s %s %s rg" % tuple(_num(c) for c in fill))
        if stroke:
            ops.append("%s %s %s RG %s w" % (*(_num(c) for c in stroke), _num(lw)))
        ops.append(f"{_num(x)} {_num(y)} {_num(w)} {_num(h)} re")
        ops.append("B" if fill and stroke else "f" if fill else "S")
        ops.append("Q")
        self.page.ops.append(" ".join(ops))

    def line(self, x1, y1, x2, y2, color=RULE, lw=0.6):
        self.page.ops.append(
            "q %s %s %s RG %s w %s %s m %s %s l S Q" % (
                *(_num(c) for c in color), _num(lw), _num(x1), _num(y1),
                _num(x2), _num(y2)))

    def _fid(self, name: str) -> str:
        if name not in self.font_ids:
            self.font_ids[name] = f"F{len(self.font_ids) + 1}"
            self.used[name] = {}
        return self.font_ids[name]

    def draw_token(self, tok: Token, x: float, y: float, size: float, color):
        for name, fake, glyphs, w in tok.segs:
            if not glyphs:
                continue
            font = load_font(name)
            upm = font.units_per_em
            fid = self._fid(name)
            umap = self.used[name]
            for g in glyphs:
                if g[4] and not umap.get(g[0]):
                    umap[g[0]] = g[4]
                else:
                    umap.setdefault(g[0], "")
            col = " ".join(_num(c) for c in color)
            mode = f"2 Tr {_num(size * 0.03)} w {col} RG " if fake else "0 Tr "
            simple = all(g[2] == 0 and g[3] == 0 and g[1] == font.advance(g[0])
                         for g in glyphs)
            if simple:
                hexs = "".join(f"{g[0]:04X}" for g in glyphs)
                self.page.ops.append(
                    f"q BT {mode}/{fid} {_num(size)} Tf {col} rg "
                    f"{_num(x)} {_num(y)} Td <{hexs}> Tj ET Q")
            else:
                parts = [f"q BT {mode}/{fid} {_num(size)} Tf {col} rg"]
                cx = x
                for gid, adv, xo, yo, _t in glyphs:
                    gx = cx + xo * size / upm
                    gy = y + yo * size / upm
                    parts.append(f"1 0 0 1 {_num(gx)} {_num(gy)} Tm <{gid:04X}> Tj")
                    cx += adv * size / upm
                parts.append("ET Q")
                self.page.ops.append(" ".join(parts))
            x += w

    def draw_lines(self, lines, x, size, leading, color, align="left", width=CW,
                   flow=True):
        for toks, w in lines:
            if flow:
                self.ensure(leading)
            base = self.y - size
            off = {"left": 0, "right": width - w, "center": (width - w) / 2}[align]
            for tx, tok in toks:
                if not tok.space:
                    self.draw_token(tok, x + off + tx, base, size, color)
            self.y -= leading

    def text(self, text, *, size=10.5, leading=None, color=BODY, bold=False,
             x=ML, width=CW, align="left", markdown=True, flow=True):
        leading = leading or size * 1.48
        sp = spans(text) if markdown else [(text, False)]
        if bold:
            sp = [(t, True) for t, _b in sp]
        self.draw_lines(wrap(sp, size, width), x, size, leading, color, align,
                        width, flow)

    # -- page furniture ---------------------------------------------------
    def cover_page(self):
        self.new_page()
        self.cover = True
        band_h = 330
        self.rect(0, PAGE_H - band_h, PAGE_W, band_h, fill=ACCENT)
        self.rect(0, PAGE_H - band_h - 6, PAGE_W, 6, fill=ACCENT_SOFT)
        self.y = PAGE_H - 70
        self.text(self.style["label"].upper(), size=10, color=ACCENT_SOFT,
                  bold=True, markdown=False)
        lines = wrap([(self.doc.title, True)], 30, CW)
        self.y = PAGE_H - band_h + 60 + len(lines) * 38 + \
            (len(wrap([(self.doc.subtitle, False)], 13, CW)) * 19 if self.doc.subtitle else 0)
        self.y = min(self.y, PAGE_H - 110)
        self.draw_lines(lines, ML, 30, 38, WHITE)
        if self.doc.subtitle:
            self.y -= 4
            self.text(self.doc.subtitle, size=13, color=(0.9, 0.97, 0.96))
        self.y = PAGE_H - band_h - 56
        for value in (self.doc.author, self.doc.date):
            if value:
                self.text(value, size=12, color=DARK)
        self.y = MB + 30
        self.text(label(self.doc.language, "prepared"), size=9, color=MUTED,
                  markdown=False)

    def header_block(self):
        kind = self.style["header"]
        self.new_page()
        if kind == "letter":
            return
        if kind == "resume":
            self.text(self.doc.title, size=24, bold=True, color=DARK, leading=30)
            if self.doc.subtitle:
                self.text(self.doc.subtitle, size=10.5, color=MUTED)
            self.y -= 6
            self.line(ML, self.y, PAGE_W - MR, self.y, ACCENT, 1.6)
            self.y -= 14
            return
        if kind == "invoice":
            self.rect(0, PAGE_H - 8, PAGE_W, 8, fill=ACCENT)
            self.text(self.doc.title, size=24, bold=True, color=ACCENT, leading=30)
            if self.doc.subtitle:
                self.text(self.doc.subtitle, size=10, color=MUTED)
            self.y -= 8
            self.line(ML, self.y, PAGE_W - MR, self.y, RULE, 1)
            self.y -= 16
            return
        self.rect(0, PAGE_H - 8, PAGE_W, 8, fill=ACCENT)
        self.text(self.doc.title, size=21, bold=True, color=DARK, leading=27)
        meta = " · ".join(v for v in (self.doc.subtitle, self.doc.date) if v)
        if meta:
            self.text(meta, size=10, color=MUTED, markdown=False)
        self.y -= 6
        self.line(ML, self.y, PAGE_W - MR, self.y, ACCENT, 1.2)
        self.y -= 16

    # -- blocks -------------------------------------------------------------
    def heading(self, b):
        size = {1: 16.0, 2: 13.0, 3: 11.5}[b["level"]]
        color = {1: ACCENT, 2: DARK, 3: BODY}[b["level"]]
        before = {1: 14, 2: 10, 3: 7}[b["level"]]
        lines = wrap([(plain(b["text"]), True)], size, CW)
        need = before + len(lines) * size * 1.3 + 46
        if self.y - need < MB:
            self.new_page()
        elif self.y < PAGE_H - MT - 1:
            self.y -= before
        self.headings.append((plain(b["text"]), b["level"],
                              len(self.pages) - 1, self.y))
        self.draw_lines(lines, ML, size, size * 1.3, color)
        if b["level"] == 1:
            self.y -= 2
            self.line(ML, self.y, PAGE_W - MR, self.y, ACCENT_SOFT, 1)
            self.y -= 8
        else:
            self.y -= 4

    def paragraph(self, b):
        self.text(b["text"])
        self.y -= 6

    def quote(self, b):
        lines = wrap(spans(b["text"]), 10.5, CW - 28)
        h = len(lines) * 15.5 + 14
        self.ensure(min(h, 200))
        top = self.y
        if h <= self.y - MB:
            self.rect(ML, top - h, CW, h, fill=ZEBRA)
            self.rect(ML, top - h, 3, h, fill=ACCENT)
        self.y -= 7
        self.draw_lines(lines, ML + 16, 10.5, 15.5, DARK)
        self.y -= 13

    def listing(self, b):
        numbered = b["type"] == "numbered"
        for n, item in enumerate(b["items"], 1):
            marker = f"{n}." if numbered else "•"
            lines = wrap(spans(item), 10.5, CW - 22)
            self.ensure(15.5)
            mt = Token(marker, numbered, 10.5)
            self.draw_token(mt, ML + 6 if numbered else ML + 8, self.y - 10.5,
                            10.5, ACCENT)
            self.draw_lines(lines, ML + 22, 10.5, 15.5, BODY)
            self.y -= 2.5
        self.y -= 5

    def _col_widths(self, rows, size, ncols, avail):
        nat = [8.0] * ncols
        mins = [8.0] * ncols
        for row in rows:
            for c, cell in enumerate(row[:ncols]):
                txt = plain(cell)
                nat[c] = max(nat[c], min(Token(txt, False, size).width, 260))
                for word in txt.split()[:40]:
                    mins[c] = max(mins[c], min(Token(word, False, size).width, 120))
        pad = 12
        nat = [n + pad for n in nat]
        mins = [m + pad for m in mins]
        if sum(nat) <= avail:
            extra = avail - sum(nat)
            return [n + extra * n / sum(nat) for n in nat]
        if sum(mins) >= avail:
            return [avail * m / sum(mins) for m in mins]
        room = avail - sum(mins)
        flex = [n - m for n, m in zip(nat, mins)]
        tot = sum(flex) or 1
        return [m + room * f / tot for m, f in zip(mins, flex)]

    def table(self, b, kv=False):
        size, lead, pad = 9.5, 13.0, 6.0
        if kv:
            cols = None
            rows = [[k, v] for k, v in b["pairs"]]
            widths = [CW * 0.32, CW * 0.68]
        else:
            cols = b["columns"]
            rows = b["rows"]
            n = len(cols)
            widths = self._col_widths(([cols] if any(cols) else []) + rows, size, n, CW)
        header = cols if cols and any(c.strip() for c in cols) else None

        def layout(row, bold_all=False):
            cells = []
            for c, cell in enumerate(row):
                sp = spans(cell)
                if bold_all or (kv and c == 0):
                    sp = [(t, True) for t, _b in sp]
                cells.append(wrap(sp, size, widths[c] - 2 * pad))
            h = max(len(cl) for cl in cells) * lead + 2 * pad - 3
            return cells, h

        def draw_row(cells, h, fill, color, bold_first=False):
            x = ML
            top = self.y
            if fill:
                self.rect(ML, top - h, sum(widths), h, fill=fill)
            for c, lines in enumerate(cells):
                self.y = top - pad + 1
                col = color if not (kv and c == 0) else MUTED
                for toks, _w in lines:
                    base = self.y - size
                    for tx, tok in toks:
                        if not tok.space:
                            self.draw_token(tok, x + pad + tx, base, size, col)
                    self.y -= lead
                x += widths[c]
            self.y = top - h
            self.line(ML, self.y, ML + sum(widths), self.y, RULE, 0.6)

        head = layout(header, True) if header else None
        self.ensure((head[1] if head else 0) + 30)
        if head:
            draw_row(head[0], head[1], ACCENT, WHITE)
        for i, row in enumerate(rows):
            cells, h = layout(row)
            if self.y - h < MB:
                self.new_page()
                if head:
                    draw_row(head[0], head[1], ACCENT, WHITE)
            draw_row(cells, h, ZEBRA if (i % 2 and not kv) else None, BODY)
        if b.get("caption"):
            self.y -= 4
            self.text(b["caption"], size=9, color=MUTED)
        self.y -= 12

    def render_blocks(self):
        for b in self.doc.blocks:
            t = b["type"]
            if t == "heading":
                self.heading(b)
            elif t == "paragraph":
                self.paragraph(b)
            elif t == "quote":
                self.quote(b)
            elif t in ("bullets", "numbered"):
                self.listing(b)
            elif t == "table":
                self.table(b)
            elif t == "kv":
                self.table(b, kv=True)
            elif t == "pagebreak":
                self.new_page()

    # -- TOC + footers ------------------------------------------------------
    def toc_entries(self):
        return [b for b in self.doc.blocks if b["type"] == "heading" and b["level"] <= 2]

    def wants_toc(self) -> bool:
        return bool(self.style.get("toc")) and len(self.toc_entries()) >= 5

    def fill_toc(self, first: int, count: int):
        saved = (self.page, self.y)
        idx = first
        self.page = self.pages[idx]
        self.y = PAGE_H - MT
        self.text(label(self.doc.language, "contents"), size=18, bold=True,
                  color=DARK, leading=24, markdown=False)
        self.y -= 4
        self.line(ML, self.y, PAGE_W - MR, self.y, ACCENT, 1.2)
        self.y -= 14
        for text, level, page_idx, ypos in self.headings:
            if level > 2:
                continue
            if self.y - 20 < MB and idx + 1 < first + count:
                idx += 1
                self.page = self.pages[idx]
                self.y = PAGE_H - MT
            indent = 0 if level == 1 else 16
            size = 11 if level == 1 else 10
            num = Token(str(page_idx + 1), level == 1, size)
            lines = wrap([(text, level == 1)], size, CW - indent - 40)
            toks, w = lines[0]
            base = self.y - size
            for tx, tok in toks:
                if not tok.space:
                    self.draw_token(tok, ML + indent + tx, base, size,
                                    DARK if level == 1 else BODY)
            dots_x1 = ML + indent + w + 6
            dots_x2 = PAGE_W - MR - num.width - 6
            if dots_x2 > dots_x1:
                self.page.ops.append(
                    "q 0.7 0.74 0.8 RG 0.8 w [1 2.5] 0 d %s %s m %s %s l S Q" % (
                        _num(dots_x1), _num(base + 1), _num(dots_x2), _num(base + 1)))
            self.draw_token(num, PAGE_W - MR - num.width, base, size, MUTED)
            self.page.links.append(((ML, base - 4, PAGE_W - MR, base + size + 2),
                                    page_idx, ypos))
            self.y -= 20 if level == 1 else 17
        self.page, self.y = saved

    def footers(self):
        total = len(self.pages)
        title = plain(self.doc.title)
        if len(title) > 70:
            title = title[:67] + "…"
        for i, page in enumerate(self.pages):
            if i == 0 and self.cover:
                continue
            self.page = page
            self.line(ML, MB - 22, PAGE_W - MR, MB - 22, RULE, 0.6)
            self.y = MB - 28
            if self.style["header"] != "letter":
                self.text(title, size=8.5, color=MUTED, markdown=False,
                          width=CW * 0.7, flow=False)
            self.y = MB - 28
            self.text(label(self.doc.language, "page", n=i + 1, total=total),
                      size=8.5, color=MUTED, align="right", markdown=False,
                      flow=False)

    # -- assembly ------------------------------------------------------------
    def render(self) -> bytes:
        if self.style.get("cover"):
            self.cover_page()
        toc_first = toc_count = 0
        if self.wants_toc():
            per_page = int((PAGE_H - MT - MB - 50) // 19)
            toc_count = max(1, math.ceil(len(self.toc_entries()) / per_page))
            toc_first = len(self.pages)
            for _ in range(toc_count):
                self.new_page()
        if self.style.get("cover"):
            self.new_page()
        else:
            self.header_block()
        self.render_blocks()
        if toc_count:
            self.fill_toc(toc_first, toc_count)
        self.footers()
        return self._serialize()

    def _font_objects(self, name: str, umap: dict[int, str], alloc) -> int:
        font: TTFont = load_font(name)
        scale = 1000.0 / font.units_per_em
        gids = sorted(umap)
        sub = font.subset(set(gids))
        objs = {}
        file_id, desc_id, cid_id, tu_id, type0_id = (alloc() for _ in range(5))
        comp = zlib.compress(sub, 6)
        objs[file_id] = (f"<< /Length {len(comp)} /Length1 {len(sub)} "
                         f"/Filter /FlateDecode >>").encode(), comp
        base = "DMAAAA+" + re.sub(r"[^A-Za-z0-9-]", "", name)
        bbox = " ".join(str(int(v * scale)) for v in font.bbox)
        objs[desc_id] = (f"<< /Type /FontDescriptor /FontName /{base} /Flags 4 "
                         f"/FontBBox [{bbox}] /ItalicAngle 0 "
                         f"/Ascent {int(font.ascent * scale)} "
                         f"/Descent {int(font.descent * scale)} "
                         f"/CapHeight {int(font.cap_height * scale)} /StemV 80 "
                         f"/FontFile2 {file_id} 0 R >>").encode(), None
        widths = " ".join(f"{g} [{int(round(font.advance(g) * scale))}]" for g in gids)
        objs[cid_id] = (f"<< /Type /Font /Subtype /CIDFontType2 /BaseFont /{base} "
                        f"/CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) "
                        f"/Supplement 0 >> /FontDescriptor {desc_id} 0 R "
                        f"/DW 0 /W [{widths}] /CIDToGIDMap /Identity >>").encode(), None
        entries = [(g, t) for g, t in sorted(umap.items()) if t]
        cmap_lines = ["/CIDInit /ProcSet findresource begin", "12 dict begin",
                      "begincmap", "/CIDSystemInfo << /Registry (Adobe) "
                      "/Ordering (UCS) /Supplement 0 >> def",
                      "/CMapName /Adobe-Identity-UCS def", "/CMapType 2 def",
                      "1 begincodespacerange", "<0000> <FFFF>", "endcodespacerange"]
        for k in range(0, len(entries), 100):
            chunk = entries[k: k + 100]
            cmap_lines.append(f"{len(chunk)} beginbfchar")
            for g, t in chunk:
                cmap_lines.append(f"<{g:04X}> <{t.encode('utf-16-be').hex().upper()}>")
            cmap_lines.append("endbfchar")
        cmap_lines += ["endcmap", "CMapName currentdict /CMap defineresource pop",
                       "end", "end"]
        cm = zlib.compress("\n".join(cmap_lines).encode(), 6)
        objs[tu_id] = (f"<< /Length {len(cm)} /Filter /FlateDecode >>").encode(), cm
        objs[type0_id] = (f"<< /Type /Font /Subtype /Type0 /BaseFont /{base} "
                          f"/Encoding /Identity-H /DescendantFonts [{cid_id} 0 R] "
                          f"/ToUnicode {tu_id} 0 R >>").encode(), None
        self._objs.update(objs)
        return type0_id

    def _serialize(self) -> bytes:
        self._objs: dict[int, tuple[bytes, bytes | None]] = {}
        counter = [2]

        def alloc():
            counter[0] += 1
            return counter[0]

        catalog_id, pages_id = 1, 2
        page_ids = [alloc() for _ in self.pages]
        content_ids = [alloc() for _ in self.pages]
        font_refs = {}
        for name, fid in self.font_ids.items():
            font_refs[fid] = self._font_objects(name, self.used[name], alloc)
        fonts = " ".join(f"/{fid} {oid} 0 R" for fid, oid in font_refs.items())
        for i, page in enumerate(self.pages):
            stream = zlib.compress("\n".join(page.ops).encode("latin-1"), 6)
            self._objs[content_ids[i]] = (
                f"<< /Length {len(stream)} /Filter /FlateDecode >>".encode(), stream)
            annots = []
            for rect, target, ypos in page.links:
                aid = alloc()
                r = " ".join(_num(v) for v in rect)
                self._objs[aid] = (
                    f"<< /Type /Annot /Subtype /Link /Rect [{r}] /Border [0 0 0] "
                    f"/Dest [{page_ids[target]} 0 R /XYZ 0 {_num(ypos + 20)} 0] >>"
                    .encode(), None)
                annots.append(f"{aid} 0 R")
            annot_txt = f" /Annots [{' '.join(annots)}]" if annots else ""
            self._objs[page_ids[i]] = (
                f"<< /Type /Page /Parent {pages_id} 0 R /MediaBox [0 0 "
                f"{_num(PAGE_W)} {_num(PAGE_H)}] /Resources << /Font << {fonts} >> >> "
                f"/Contents {content_ids[i]} 0 R{annot_txt} >>".encode(), None)
        outline_ref = ""
        marks = [h for h in self.headings if h[1] <= 2]
        if marks:
            root = alloc()
            ids = [alloc() for _ in marks]
            for k, (text, _lvl, pidx, ypos) in enumerate(marks):
                links = ""
                if k > 0:
                    links += f" /Prev {ids[k - 1]} 0 R"
                if k + 1 < len(ids):
                    links += f" /Next {ids[k + 1]} 0 R"
                self._objs[ids[k]] = (
                    f"<< /Title {_hex_utf16(text[:120])} /Parent {root} 0 R{links} "
                    f"/Dest [{page_ids[pidx]} 0 R /XYZ 0 {_num(ypos + 20)} 0] >>"
                    .encode(), None)
            self._objs[root] = (
                f"<< /Type /Outlines /First {ids[0]} 0 R /Last {ids[-1]} 0 R "
                f"/Count {len(ids)} >>".encode(), None)
            outline_ref = f" /Outlines {root} 0 R /PageMode /UseOutlines"
        info_id = alloc()
        self._objs[info_id] = (
            f"<< /Title {_hex_utf16(plain(self.doc.title)[:200])} "
            f"/Author {_hex_utf16(self.doc.author or 'DocuMind AI')} "
            f"/Producer (DocuMind AI Studio) /Creator (DocuMind AI) >>".encode(), None)
        lang = self.doc.language if re.fullmatch(r"[a-z]{2}", self.doc.language or "") else "en"
        self._objs[catalog_id] = (
            f"<< /Type /Catalog /Pages {pages_id} 0 R /Lang ({lang}){outline_ref} >>"
            .encode(), None)
        kids = " ".join(f"{p} 0 R" for p in page_ids)
        self._objs[pages_id] = (
            f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode(), None)
        out = bytearray(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
        offsets = {}
        for oid in sorted(self._objs):
            head, stream = self._objs[oid]
            offsets[oid] = len(out)
            out += f"{oid} 0 obj\n".encode() + head
            if stream is not None:
                out += b"\nstream\n" + stream + b"\nendstream"
            out += b"\nendobj\n"
        xref = len(out)
        size = max(self._objs) + 1
        out += f"xref\n0 {size}\n0000000000 65535 f \n".encode()
        for oid in range(1, size):
            out += (f"{offsets[oid]:010d} 00000 n \n" if oid in offsets
                    else "0000000000 65535 f \n").encode()
        out += (f"trailer\n<< /Size {size} /Root {catalog_id} 0 R /Info {info_id} 0 R >>\n"
                f"startxref\n{xref}\n%%EOF\n").encode()
        return bytes(out)


def render_pdf(doc: Doc) -> bytes:
    return PDFRenderer(doc).render()
