"""Self-contained HTML renderer (print-ready: "Save as PDF" in any
browser shapes every Indian script perfectly) plus the format
dispatcher used by the studio service."""

from __future__ import annotations

import html as _html
import re

from .doc import Doc, plain, spans, to_markdown
from .labels import label
from .templates import FORMATS, template_style

_CSS = """
:root{--accent:#0F766E;--soft:#CCECE8;--ink:#1C2433;--body:#333B4A;--muted:#64748B;--zebra:#F4F7FA;--rule:#E2E8F0}
*{box-sizing:border-box}
body{margin:0;background:#F3F4F6;color:var(--body);font:16px/1.65 "Noto Sans","Nirmala UI","Segoe UI",system-ui,-apple-system,"Noto Sans Devanagari","Noto Sans Telugu","Noto Sans Tamil",sans-serif}
.page{max-width:820px;margin:32px auto;background:#fff;padding:56px 64px;border-radius:14px;box-shadow:0 1px 3px rgba(0,0,0,.06),0 10px 30px rgba(0,0,0,.05)}
.cover{background:var(--accent);color:#fff;margin:-56px -64px 40px;padding:72px 64px 56px;border-radius:14px 14px 0 0}
.cover .label{font-size:12px;letter-spacing:.14em;font-weight:700;opacity:.85;text-transform:uppercase}
.cover h1{color:#fff;font-size:40px;line-height:1.15;margin:18px 0 10px;border:0}
.cover p{margin:4px 0;opacity:.92}
.head{border-bottom:2px solid var(--accent);margin-bottom:24px;padding-bottom:10px}
.head h1{font-size:32px;line-height:1.2;margin:0 0 4px;color:var(--ink)}
.head.invoice h1{color:var(--accent)}
.head p{margin:0;color:var(--muted)}
h2{color:var(--accent);font-size:24px;margin:34px 0 10px;padding-bottom:6px;border-bottom:1px solid var(--soft)}
h3{color:var(--ink);font-size:19px;margin:24px 0 8px}
h4{color:var(--body);font-size:16.5px;margin:18px 0 6px}
p{margin:0 0 12px}
ul,ol{margin:0 0 14px;padding-left:26px}li{margin:4px 0}li::marker{color:var(--accent);font-weight:700}
blockquote{margin:14px 0;padding:12px 18px;background:var(--zebra);border-left:4px solid var(--accent);color:var(--ink)}
table{width:100%;border-collapse:collapse;margin:8px 0 18px;font-size:14.5px}
th{background:var(--accent);color:#fff;text-align:left;padding:9px 11px;font-weight:600}
td{padding:8px 11px;border-bottom:1px solid var(--rule);vertical-align:top}
tbody tr:nth-child(even) td{background:var(--zebra)}
table.kv td:first-child{width:30%;color:var(--muted);font-weight:600}
.caption{color:var(--muted);font-size:13px;margin-top:-10px}
nav.toc{background:var(--zebra);border-radius:10px;padding:16px 22px;margin:0 0 28px}
nav.toc h2{border:0;margin:0 0 8px;font-size:18px;color:var(--ink)}
nav.toc ol{margin:0;padding-left:20px}nav.toc a{color:var(--body);text-decoration:none}nav.toc a:hover{color:var(--accent)}
nav.toc .l2{margin-left:18px;list-style:circle}
footer{margin-top:36px;padding-top:12px;border-top:1px solid var(--rule);color:var(--muted);font-size:13px}
.pb{break-after:page}
@media print{body{background:#fff}.page{box-shadow:none;margin:0;max-width:none;padding:0;border-radius:0}
.cover{margin:0 0 28px;border-radius:0;-webkit-print-color-adjust:exact;print-color-adjust:exact}
th,tbody tr:nth-child(even) td,blockquote,nav.toc{-webkit-print-color-adjust:exact;print-color-adjust:exact}
h2,h3,h4{break-after:avoid}tr{break-inside:avoid}@page{size:A4;margin:18mm 16mm}}
@media (max-width:700px){.page{margin:0;border-radius:0;padding:28px 20px}.cover{margin:-28px -20px 28px;padding:40px 20px;border-radius:0}.cover h1{font-size:30px}}
"""


def _inline(text: str) -> str:
    out = []
    for t, bold in spans(text):
        t = _html.escape(t).replace("\n", "<br>")
        out.append(f"<strong>{t}</strong>" if bold else t)
    return "".join(out)


def render_html(doc: Doc) -> bytes:
    style = template_style(doc.template)
    lang = doc.language if re.fullmatch(r"[a-z]{2}", doc.language or "") else "en"
    parts = [f'<!DOCTYPE html><html lang="{lang}"><head><meta charset="utf-8">'
             '<meta name="viewport" content="width=device-width, initial-scale=1">'
             f'<title>{_html.escape(plain(doc.title))}</title><style>{_CSS}</style></head>'
             '<body><main class="page">']
    meta = [v for v in (doc.subtitle, doc.author, doc.date) if v]
    if style.get("cover"):
        parts.append(f'<header class="cover"><div class="label">{_html.escape(style["label"])}</div>'
                     f'<h1>{_inline(doc.title)}</h1>'
                     + "".join(f"<p>{_inline(v)}</p>" for v in meta) + "</header>")
    elif style["header"] != "letter":
        cls = "head invoice" if style["header"] == "invoice" else "head"
        sub = doc.subtitle if style["header"] in ("resume", "invoice") else \
            " · ".join(v for v in (doc.subtitle, doc.date) if v)
        parts.append(f'<header class="{cls}"><h1>{_inline(doc.title)}</h1>'
                     + (f"<p>{_inline(sub)}</p>" if sub else "") + "</header>")
    heads = doc.headings(2)
    if style.get("toc") and len(heads) >= 5:
        items = "".join(f'<li class="l{h["level"]}"><a href="#s{n}">{_html.escape(plain(h["text"]))}</a></li>'
                        for n, h in enumerate(heads, 1))
        parts.append(f'<nav class="toc"><h2>{_html.escape(label(doc.language, "contents"))}</h2><ol>{items}</ol></nav>')
    n = 0
    for b in doc.blocks:
        t = b["type"]
        if t == "heading":
            anchor = ""
            if b["level"] <= 2:
                n += 1
                anchor = f' id="s{n}"'
            tag = f"h{b['level'] + 1}"
            parts.append(f"<{tag}{anchor}>{_inline(b['text'])}</{tag}>")
        elif t == "paragraph":
            parts.append(f"<p>{_inline(b['text'])}</p>")
        elif t == "quote":
            parts.append(f"<blockquote>{_inline(b['text'])}</blockquote>")
        elif t in ("bullets", "numbered"):
            tag = "ol" if t == "numbered" else "ul"
            parts.append(f"<{tag}>" + "".join(f"<li>{_inline(i)}</li>" for i in b["items"]) + f"</{tag}>")
        elif t == "table":
            head = ""
            if any(c.strip() for c in b["columns"]):
                head = "<thead><tr>" + "".join(f"<th>{_inline(c)}</th>" for c in b["columns"]) + "</tr></thead>"
            rows = "".join("<tr>" + "".join(f"<td>{_inline(c)}</td>" for c in r) + "</tr>" for r in b["rows"])
            parts.append(f"<table>{head}<tbody>{rows}</tbody></table>")
            if b.get("caption"):
                parts.append(f'<p class="caption">{_inline(b["caption"])}</p>')
        elif t == "kv":
            rows = "".join(f"<tr><td>{_inline(k)}</td><td>{_inline(v)}</td></tr>" for k, v in b["pairs"])
            parts.append(f'<table class="kv"><tbody>{rows}</tbody></table>')
        elif t == "pagebreak":
            parts.append('<div class="pb"></div>')
    parts.append(f"<footer>{_html.escape(label(doc.language, 'prepared'))}</footer></main></body></html>")
    return "".join(parts).encode("utf-8")


def render(doc: Doc, fmt: str) -> bytes:
    """Render a Doc as one of FORMATS (pdf, docx, pptx, xlsx, csv, md, html)."""
    if fmt == "pdf":
        from .pdf import render_pdf
        return render_pdf(doc)
    if fmt == "docx":
        from .ooxml import render_docx
        return render_docx(doc)
    if fmt == "pptx":
        from .pptx import render_pptx
        return render_pptx(doc)
    if fmt == "xlsx":
        from .xlsx import render_xlsx
        return render_xlsx(doc)
    if fmt == "csv":
        from .xlsx import render_csv
        return render_csv(doc)
    if fmt == "md":
        return to_markdown(doc).encode("utf-8")
    if fmt == "html":
        return render_html(doc)
    raise ValueError(f"Unknown format: {fmt}")


__all__ = ["render", "render_html", "FORMATS"]
