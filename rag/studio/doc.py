"""Document model for the DocuMind document studio.

A document is a title plus a flat list of blocks. Every renderer
(PDF, DOCX, PPTX, XLSX/CSV, Markdown, HTML) consumes this one model,
so the LLM only has to produce JSON (or Markdown, which is parsed into
the same blocks) once.

Block types::

    {"type": "heading", "level": 1-3, "text": str}
    {"type": "paragraph", "text": str}            # may contain **bold** and \n
    {"type": "bullets", "items": [str]}
    {"type": "numbered", "items": [str]}
    {"type": "table", "columns": [str], "rows": [[str]], "caption": str}
    {"type": "kv", "pairs": [[str, str]]}          # label/value rows
    {"type": "quote", "text": str}
    {"type": "pagebreak"}
"""

from __future__ import annotations

import datetime as _dt
import json
import re
from dataclasses import dataclass, field

MAX_BLOCKS = 400
MAX_TEXT = 6000
MAX_ITEMS = 60
MAX_ROWS = 200
MAX_COLS = 12

BLOCK_TYPES = ("heading", "paragraph", "bullets", "numbered", "table",
               "kv", "quote", "pagebreak")


@dataclass
class Doc:
    title: str
    template: str = "report"
    language: str = "en"
    subtitle: str = ""
    author: str = ""
    date: str = ""
    blocks: list[dict] = field(default_factory=list)
    source: str = "ai"          # "ai" or "template" (deterministic)
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"title": self.title, "subtitle": self.subtitle,
                "author": self.author, "date": self.date,
                "template": self.template, "language": self.language,
                "blocks": self.blocks, "source": self.source,
                "notes": self.notes}

    def headings(self, max_level: int = 2) -> list[dict]:
        return [b for b in self.blocks
                if b["type"] == "heading" and b["level"] <= max_level]

    def tables(self) -> list[dict]:
        return [b for b in self.blocks if b["type"] == "table"]


def today() -> str:
    return _dt.date.today().strftime("%d %B %Y")


def _clean(text, limit: int = MAX_TEXT) -> str:
    if text is None:
        return ""
    if not isinstance(text, str):
        text = str(text)
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\t", "    ")
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
    return text.strip()[:limit]


def _items(value) -> list[str]:
    if isinstance(value, str):
        value = [line for line in value.split("\n")]
    if not isinstance(value, list):
        return []
    out = []
    for item in value[:MAX_ITEMS]:
        if isinstance(item, dict):
            item = item.get("text") or " — ".join(
                str(v) for v in item.values() if isinstance(v, (str, int, float)))
        text = _clean(item, 1500)
        text = re.sub(r"^\s*(?:[-*•▪◦]|\d+[.)])\s+", "", text)
        if text:
            out.append(text)
    return out


def _cell(value) -> str:
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return _clean(value, 800)


def normalize_block(raw) -> dict | None:
    if isinstance(raw, str):
        return {"type": "paragraph", "text": _clean(raw)} if raw.strip() else None
    if not isinstance(raw, dict):
        return None
    kind = str(raw.get("type") or "").strip().lower()
    aliases = {"h": "heading", "title": "heading", "section": "heading",
               "p": "paragraph", "text": "paragraph", "para": "paragraph",
               "list": "bullets", "bullet": "bullets", "ul": "bullets",
               "ol": "numbered", "steps": "numbered", "numbers": "numbered",
               "keyvalue": "kv", "details": "kv", "fields": "kv",
               "blockquote": "quote", "callout": "quote", "note": "quote",
               "page_break": "pagebreak", "break": "pagebreak"}
    kind = aliases.get(kind, kind)
    if not kind:
        if "items" in raw:
            kind = "bullets"
        elif "rows" in raw:
            kind = "table"
        elif "pairs" in raw:
            kind = "kv"
        else:
            kind = "paragraph"
    if kind == "heading":
        text = _clean(raw.get("text") or raw.get("title"), 300)
        if not text:
            return None
        try:
            level = int(raw.get("level") or 1)
        except (TypeError, ValueError):
            level = 1
        return {"type": "heading", "level": max(1, min(3, level)), "text": text}
    if kind in ("paragraph", "quote"):
        text = _clean(raw.get("text") or raw.get("content"))
        return {"type": kind, "text": text} if text else None
    if kind in ("bullets", "numbered"):
        items = _items(raw.get("items") if "items" in raw else raw.get("text"))
        return {"type": kind, "items": items} if items else None
    if kind == "table":
        cols = raw.get("columns") or raw.get("headers") or raw.get("header") or []
        rows = raw.get("rows") or raw.get("data") or []
        if not isinstance(rows, list):
            rows = []
        if rows and isinstance(rows[0], dict) and not cols:
            cols = list(rows[0].keys())
        if not isinstance(cols, list):
            cols = []
        cols = [_cell(c) for c in cols][:MAX_COLS]
        clean_rows = []
        for row in rows[:MAX_ROWS]:
            if isinstance(row, dict):
                row = [row.get(c, "") for c in cols]
            if not isinstance(row, list):
                row = [row]
            clean_rows.append([_cell(c) for c in row][:MAX_COLS])
        width = max([len(cols)] + [len(r) for r in clean_rows] + [0])
        if not width or (not clean_rows and not cols):
            return None
        cols = (cols + [""] * width)[:width]
        clean_rows = [(r + [""] * width)[:width] for r in clean_rows]
        return {"type": "table", "columns": cols, "rows": clean_rows,
                "caption": _clean(raw.get("caption"), 200)}
    if kind == "kv":
        pairs = raw.get("pairs") or raw.get("items") or []
        if isinstance(pairs, dict):
            pairs = list(pairs.items())
        out = []
        for pair in pairs[:MAX_ITEMS] if isinstance(pairs, list) else []:
            if isinstance(pair, dict):
                pair = [pair.get("label") or pair.get("key") or "",
                        pair.get("value") or ""]
            if isinstance(pair, (list, tuple)) and len(pair) >= 2:
                k, v = _cell(pair[0]), _cell(pair[1])
                if k or v:
                    out.append([k, v])
        return {"type": "kv", "pairs": out} if out else None
    if kind == "pagebreak":
        return {"type": "pagebreak"}
    text = _clean(raw.get("text") or raw.get("content"))
    return {"type": "paragraph", "text": text} if text else None


def normalize_blocks(raw_blocks) -> list[dict]:
    out = []
    for raw in raw_blocks if isinstance(raw_blocks, list) else []:
        block = normalize_block(raw)
        if block:
            out.append(block)
        if len(out) >= MAX_BLOCKS:
            break
    return out


def doc_from_obj(obj: dict, *, template: str, language: str,
                 fallback_title: str) -> Doc:
    """Build a Doc from LLM JSON: {title, subtitle, sections|blocks}."""
    blocks: list[dict] = []
    if isinstance(obj.get("blocks"), list):
        blocks.extend(normalize_blocks(obj["blocks"]))
    sections = obj.get("sections")
    if isinstance(sections, list):
        for sec in sections:
            if not isinstance(sec, dict):
                block = normalize_block(sec)
                if block:
                    blocks.append(block)
                continue
            heading = _clean(sec.get("heading") or sec.get("title"), 300)
            if heading:
                try:
                    level = int(sec.get("level") or 1)
                except (TypeError, ValueError):
                    level = 1
                blocks.append({"type": "heading",
                               "level": max(1, min(3, level)),
                               "text": heading})
            content = sec.get("blocks") or sec.get("content")
            if isinstance(content, str):
                blocks.extend(markdown_to_blocks(content))
            else:
                blocks.extend(normalize_blocks(content))
            for key, kind in (("bullets", "bullets"), ("items", "bullets"),
                              ("paragraphs", "paragraph")):
                if key in sec and kind == "bullets":
                    b = normalize_block({"type": "bullets", "items": sec[key]})
                    if b:
                        blocks.append(b)
                elif key in sec:
                    for p in sec[key] if isinstance(sec[key], list) else [sec[key]]:
                        b = normalize_block({"type": "paragraph", "text": p})
                        if b:
                            blocks.append(b)
            if isinstance(sec.get("table"), dict):
                b = normalize_block({"type": "table", **sec["table"]})
                if b:
                    blocks.append(b)
    title = _clean(obj.get("title"), 200) or fallback_title
    return Doc(title=title, template=template, language=language,
               subtitle=_clean(obj.get("subtitle"), 300),
               author=_clean(obj.get("author"), 120),
               date=_clean(obj.get("date"), 60) or today(),
               blocks=blocks[:MAX_BLOCKS])


# -- Markdown <-> blocks -------------------------------------------------

_TABLE_SEP = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")


def _split_row(line: str) -> list[str]:
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|"):
        line = line[:-1]
    return [c.strip() for c in line.split("|")]


def markdown_to_blocks(text: str) -> list[dict]:
    """Parse LLM Markdown (headings, lists, tables, quotes) into blocks."""
    lines = _clean(text, 200_000).split("\n")
    blocks: list[dict] = []
    para: list[str] = []

    def flush():
        if para:
            joined = "\n".join(para).strip()
            if joined:
                blocks.append({"type": "paragraph", "text": joined})
            para.clear()

    i = 0
    while i < len(lines):
        line = lines[i]
        s = line.strip()
        if not s or s.startswith("```"):
            flush()
            i += 1
            continue
        m = re.match(r"^(#{1,6})\s+(.*)$", s)
        if m:
            flush()
            level = min(3, max(1, len(m.group(1)) - (1 if len(m.group(1)) > 1 else 0)))
            blocks.append({"type": "heading", "level": level,
                           "text": m.group(2).strip().strip("#").strip()})
            i += 1
            continue
        if s.startswith("|") and i + 1 < len(lines) and _TABLE_SEP.match(lines[i + 1]):
            flush()
            cols = _split_row(s)
            rows = []
            i += 2
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(_split_row(lines[i]))
                i += 1
            b = normalize_block({"type": "table", "columns": cols, "rows": rows})
            if b:
                blocks.append(b)
            continue
        if re.match(r"^[-*•]\s+", s) or re.match(r"^\d+[.)]\s+", s):
            flush()
            kind = "numbered" if re.match(r"^\d+[.)]\s+", s) else "bullets"
            items = []
            while i < len(lines):
                t = lines[i].strip()
                if kind == "bullets" and re.match(r"^[-*•]\s+", t):
                    items.append(re.sub(r"^[-*•]\s+", "", t))
                elif kind == "numbered" and re.match(r"^\d+[.)]\s+", t):
                    items.append(re.sub(r"^\d+[.)]\s+", "", t))
                elif t and items and lines[i].startswith("  "):
                    items[-1] += " " + t
                else:
                    break
                i += 1
            blocks.append({"type": kind, "items": _items(items)})
            continue
        if s.startswith(">"):
            flush()
            quote = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                quote.append(lines[i].strip()[1:].strip())
                i += 1
            blocks.append({"type": "quote", "text": " ".join(quote)})
            continue
        if re.match(r"^(-{3,}|\*{3,}|_{3,})$", s):
            flush()
            i += 1
            continue
        para.append(s)
        i += 1
    flush()
    return [b for b in blocks if b.get("text") or b.get("items") or b.get("rows") or b.get("columns")]


def spans(text: str) -> list[tuple[str, bool]]:
    """Split inline Markdown into (text, bold) runs; other marks dropped."""
    text = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r"\1 (\2)", text)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    out: list[tuple[str, bool]] = []
    pieces = re.split(r"(\*\*.+?\*\*|__.+?__)", text)
    for piece in pieces:
        if not piece:
            continue
        if (piece.startswith("**") and piece.endswith("**") and len(piece) > 4) or \
                (piece.startswith("__") and piece.endswith("__") and len(piece) > 4):
            out.append((piece[2:-2], True))
        else:
            piece = re.sub(r"(?<![\w*])\*(?!\s)([^*\n]+?)(?<!\s)\*(?![\w*])", r"\1", piece)
            out.append((piece, False))
    return out or [("", False)]


def plain(text: str) -> str:
    return "".join(t for t, _b in spans(text))


def to_markdown(doc: Doc) -> str:
    lines = [f"# {doc.title}", ""]
    meta = " · ".join(x for x in (doc.subtitle, doc.author, doc.date) if x)
    if meta:
        lines += [f"_{meta}_", ""]
    for b in doc.blocks:
        t = b["type"]
        if t == "heading":
            lines += ["#" * (b["level"] + 1) + " " + b["text"], ""]
        elif t == "paragraph":
            lines += [b["text"].replace("\n", "  \n"), ""]
        elif t == "quote":
            lines += ["> " + b["text"].replace("\n", "\n> "), ""]
        elif t == "bullets":
            lines += [f"- {x}" for x in b["items"]] + [""]
        elif t == "numbered":
            lines += [f"{n}. {x}" for n, x in enumerate(b["items"], 1)] + [""]
        elif t == "table":
            esc = lambda c: c.replace("|", "\\|").replace("\n", " ")
            lines.append("| " + " | ".join(esc(c) or " " for c in b["columns"]) + " |")
            lines.append("|" + "|".join(" --- " for _ in b["columns"]) + "|")
            for row in b["rows"]:
                lines.append("| " + " | ".join(esc(c) for c in row) + " |")
            if b.get("caption"):
                lines += ["", f"_{b['caption']}_"]
            lines.append("")
        elif t == "kv":
            lines += [f"**{k}:** {v}  " for k, v in b["pairs"]] + [""]
        elif t == "pagebreak":
            lines += ["---", ""]
    return "\n".join(lines).rstrip() + "\n"


def parse_json_object(text: str) -> dict | None:
    """First JSON object in an LLM reply (tolerates code fences/prose)."""
    if not isinstance(text, str):
        return None
    t = re.sub(r"^```(?:json)?\s*|\s*```\s*$", "", text.strip(), flags=re.I)
    try:
        obj = json.loads(t)
        return obj if isinstance(obj, dict) else None
    except ValueError:
        pass
    start = t.find("{")
    while start != -1:
        depth, in_str, esc = 0, False, False
        for j in range(start, len(t)):
            ch = t[j]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
                continue
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    candidate = t[start: j + 1]
                    try:
                        obj = json.loads(candidate)
                        if isinstance(obj, dict):
                            return obj
                    except ValueError:
                        candidate = re.sub(r",\s*([}\]])", r"\1", candidate)
                        try:
                            obj = json.loads(candidate)
                            if isinstance(obj, dict):
                                return obj
                        except ValueError:
                            pass
                    break
        start = t.find("{", start + 1)
    return None


def slug(text: str, default: str = "document") -> str:
    s = re.sub(r"[^\w]+", "-", (text or "").lower(), flags=re.UNICODE).strip("-")
    s = re.sub(r"-{2,}", "-", s)[:60].strip("-")
    return s or default
