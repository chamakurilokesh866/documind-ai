"""Office Open XML writers (DOCX here; PPTX in pptx.py, XLSX/CSV in
xlsx.py) using only zipfile.

The files open in Microsoft Office, Google Docs/Slides/Sheets and
LibreOffice. Indic text is stored as Unicode and shaped by the viewer;
complex-script runs use "Nirmala UI" (bundled with Windows) with the
system Noto fonts as fallback elsewhere.
"""

from __future__ import annotations

import datetime as _dt
import io
import re
import zipfile
from xml.sax.saxutils import escape

from .doc import Doc, plain, spans
from .labels import label
from .templates import template_style

ACCENT = "0F766E"
ACCENT_SOFT = "CCECE8"
DARK = "1C2433"
BODY = "333B4A"
MUTED = "64748B"
ZEBRA = "F4F7FA"
RULE = "E2E8F0"
LATIN_FONT = "Calibri"
CS_FONT = "Nirmala UI"

_INVALID_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def x(text: str) -> str:
    return escape(_INVALID_XML.sub("", text or ""), {'"': "&quot;"})


def zip_parts(files: dict[str, str | bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, data if isinstance(data, bytes) else data.encode("utf-8"))
    return buf.getvalue()


def core_xml(doc: Doc) -> str:
    now = _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" '
            'xmlns:dcmitype="http://purl.org/dc/dcmitype/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
            f'<dc:title>{x(plain(doc.title))}</dc:title><dc:creator>{x(doc.author or "DocuMind AI")}</dc:creator>'
            f'<dc:language>{x(doc.language)}</dc:language>'
            f'<dcterms:created xsi:type="dcterms:W3CDTF">{now}</dcterms:created>'
            f'<dcterms:modified xsi:type="dcterms:W3CDTF">{now}</dcterms:modified>'
            '</cp:coreProperties>')


def app_xml(name: str) -> str:
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties" '
            'xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">'
            f'<Application>DocuMind AI Studio ({name})</Application></Properties>')


ROOT_RELS = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
             '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
             '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="{main}"/>'
             '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
             '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>'
             '</Relationships>')

CT_HEAD = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
           '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
           '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
           '<Default Extension="xml" ContentType="application/xml"/>'
           '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
           '<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>')


def rels_xml(items: list[tuple[str, str, str]]) -> str:
    inner = "".join(f'<Relationship Id="{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/{t}" Target="{tg}"/>'
                    for i, t, tg in items)
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{inner}</Relationships>')


def toc_wanted(doc: Doc) -> bool:
    style = template_style(doc.template)
    return bool(style.get("toc")) and len(doc.headings(2)) >= 5


# ======================================================================
# DOCX
# ======================================================================

W_NS = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"')


def _w_run(text: str, *, bold=False, color=None, size=None) -> str:
    props = ""
    if bold:
        props += "<w:b/><w:bCs/>"
    if color:
        props += f'<w:color w:val="{color}"/>'
    if size:
        props += f'<w:sz w:val="{int(size * 2)}"/><w:szCs w:val="{int(size * 2)}"/>'
    rpr = f"<w:rPr>{props}</w:rPr>" if props else ""
    parts = text.split("\n")
    inner = '<w:br/>'.join(f'<w:t xml:space="preserve">{x(p)}</w:t>' for p in parts)
    return f"<w:r>{rpr}{inner}</w:r>"


def _w_runs(text: str, **kw) -> str:
    bold_all = kw.pop("bold", False)
    return "".join(_w_run(t, bold=b or bold_all, **kw) for t, b in spans(text))


def _w_p(content: str, style: str | None = None, ppr_extra: str = "") -> str:
    ppr = (f'<w:pStyle w:val="{style}"/>' if style else "") + ppr_extra
    return f"<w:p>{'<w:pPr>' + ppr + '</w:pPr>' if ppr else ''}{content}</w:p>"


def _docx_table(rows: list[list[str]], header: list[str] | None, kv=False) -> str:
    ncols = max(len(r) for r in ([header] if header else []) + rows)
    total = 9638
    if kv:
        widths = [int(total * 0.3), total - int(total * 0.3)]
    else:
        lens = [4] * ncols
        for r in ([header] if header else []) + rows:
            for c, cell in enumerate(r):
                lens[c] = max(lens[c], min(len(plain(cell)), 60))
        s = sum(lens)
        widths = [max(700, int(total * n / s)) for n in lens]
    grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in widths)
    border = (f'<w:tblBorders><w:top w:val="single" w:sz="4" w:color="{RULE}"/>'
              f'<w:bottom w:val="single" w:sz="4" w:color="{RULE}"/>'
              f'<w:insideH w:val="single" w:sz="4" w:color="{RULE}"/></w:tblBorders>')
    out = [f'<w:tbl><w:tblPr><w:tblW w:w="5000" w:type="pct"/>{border}'
           '<w:tblLayout w:type="fixed"/><w:tblCellMar><w:top w:w="70" w:type="dxa"/>'
           '<w:left w:w="110" w:type="dxa"/><w:bottom w:w="70" w:type="dxa"/>'
           '<w:right w:w="110" w:type="dxa"/></w:tblCellMar>'
           f'<w:tblLook w:val="04A0"/></w:tblPr><w:tblGrid>{grid}</w:tblGrid>']

    def row(cells, *, head=False, zebra=False):
        trpr = "<w:trPr><w:cantSplit/><w:tblHeader/></w:trPr>" if head else "<w:trPr><w:cantSplit/></w:trPr>"
        tcs = []
        for c in range(ncols):
            cell = cells[c] if c < len(cells) else ""
            fill = ACCENT if head else (ZEBRA if zebra else None)
            shd = f'<w:shd w:val="clear" w:color="auto" w:fill="{fill}"/>' if fill else ""
            runs = _w_runs(cell, bold=head or (kv and c == 0),
                           color="FFFFFF" if head else (MUTED if kv and c == 0 else None),
                           size=9.5)
            tcs.append(f'<w:tc><w:tcPr><w:tcW w:w="{widths[c]}" w:type="dxa"/>{shd}</w:tcPr>'
                       f'<w:p><w:pPr><w:spacing w:before="0" w:after="0"/></w:pPr>{runs}</w:p></w:tc>')
        return f"<w:tr>{trpr}{''.join(tcs)}</w:tr>"

    if header:
        out.append(row(header, head=True))
    for i, r in enumerate(rows):
        out.append(row(r, zebra=bool(i % 2) and not kv))
    out.append("</w:tbl>")
    out.append(_w_p("", ppr_extra='<w:spacing w:after="120"/>'))
    return "".join(out)


_DOCX_STYLES = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles {W_NS}>
<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="{LATIN_FONT}" w:hAnsi="{LATIN_FONT}" w:eastAsia="{LATIN_FONT}" w:cs="{CS_FONT}"/>
<w:color w:val="{BODY}"/><w:sz w:val="21"/><w:szCs w:val="21"/><w:lang w:val="en-IN" w:bidi="hi-IN"/></w:rPr></w:rPrDefault>
<w:pPrDefault><w:pPr><w:spacing w:after="140" w:line="288" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>
<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/></w:style>
<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:qFormat/>
<w:pPr><w:spacing w:after="80" w:line="240" w:lineRule="auto"/></w:pPr><w:rPr><w:b/><w:bCs/><w:color w:val="{DARK}"/><w:sz w:val="52"/><w:szCs w:val="52"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Subtitle"><w:name w:val="Subtitle"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:qFormat/>
<w:pPr><w:spacing w:after="240"/></w:pPr><w:rPr><w:color w:val="{MUTED}"/><w:sz w:val="24"/><w:szCs w:val="24"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:qFormat/>
<w:pPr><w:keepNext/><w:keepLines/><w:pBdr><w:bottom w:val="single" w:sz="6" w:space="4" w:color="{ACCENT_SOFT}"/></w:pBdr><w:spacing w:before="360" w:after="140"/><w:outlineLvl w:val="0"/></w:pPr>
<w:rPr><w:b/><w:bCs/><w:color w:val="{ACCENT}"/><w:sz w:val="32"/><w:szCs w:val="32"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:qFormat/>
<w:pPr><w:keepNext/><w:keepLines/><w:spacing w:before="240" w:after="100"/><w:outlineLvl w:val="1"/></w:pPr>
<w:rPr><w:b/><w:bCs/><w:color w:val="{DARK}"/><w:sz w:val="26"/><w:szCs w:val="26"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading3"><w:name w:val="heading 3"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:qFormat/>
<w:pPr><w:keepNext/><w:spacing w:before="200" w:after="80"/><w:outlineLvl w:val="2"/></w:pPr>
<w:rPr><w:b/><w:bCs/><w:color w:val="{BODY}"/><w:sz w:val="23"/><w:szCs w:val="23"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="TOCHeading"><w:name w:val="TOC Heading"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/>
<w:pPr><w:pBdr><w:bottom w:val="single" w:sz="8" w:space="4" w:color="{ACCENT}"/></w:pBdr><w:spacing w:after="200"/></w:pPr><w:rPr><w:b/><w:color w:val="{DARK}"/><w:sz w:val="36"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="TOC1"><w:name w:val="toc 1"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/>
<w:pPr><w:tabs><w:tab w:val="right" w:leader="dot" w:pos="9628"/></w:tabs><w:spacing w:after="80"/></w:pPr><w:rPr><w:b/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="TOC2"><w:name w:val="toc 2"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/>
<w:pPr><w:tabs><w:tab w:val="right" w:leader="dot" w:pos="9628"/></w:tabs><w:spacing w:after="60"/><w:ind w:left="320"/></w:pPr></w:style>
<w:style w:type="paragraph" w:styleId="ListParagraph"><w:name w:val="List Paragraph"/><w:basedOn w:val="Normal"/><w:qFormat/>
<w:pPr><w:spacing w:after="60"/><w:ind w:left="720"/><w:contextualSpacing/></w:pPr></w:style>
<w:style w:type="paragraph" w:styleId="Quote"><w:name w:val="Quote"/><w:basedOn w:val="Normal"/><w:qFormat/>
<w:pPr><w:pBdr><w:left w:val="single" w:sz="24" w:space="8" w:color="{ACCENT}"/></w:pBdr><w:shd w:val="clear" w:color="auto" w:fill="{ZEBRA}"/><w:spacing w:before="120" w:after="200"/><w:ind w:left="240" w:right="240"/></w:pPr>
<w:rPr><w:color w:val="{DARK}"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Label"><w:name w:val="Cover label"/><w:basedOn w:val="Normal"/>
<w:pPr><w:spacing w:before="1800" w:after="200"/></w:pPr><w:rPr><w:b/><w:caps/><w:color w:val="{ACCENT}"/><w:spacing w:val="20"/><w:sz w:val="20"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Footer"><w:name w:val="footer"/><w:basedOn w:val="Normal"/>
<w:pPr><w:tabs><w:tab w:val="right" w:pos="9638"/></w:tabs><w:spacing w:after="0"/></w:pPr><w:rPr><w:color w:val="{MUTED}"/><w:sz w:val="17"/></w:rPr></w:style>
<w:style w:type="table" w:default="1" w:styleId="TableNormal"><w:name w:val="Normal Table"/><w:tblPr><w:tblInd w:w="0" w:type="dxa"/>
<w:tblCellMar><w:top w:w="0" w:type="dxa"/><w:left w:w="108" w:type="dxa"/><w:bottom w:w="0" w:type="dxa"/><w:right w:w="108" w:type="dxa"/></w:tblCellMar></w:tblPr></w:style>
</w:styles>"""


def _docx_numbering(num_lists: int) -> str:
    abstract = (
        '<w:abstractNum w:abstractNumId="0"><w:multiLevelType w:val="hybridMultilevel"/>'
        '<w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="bullet"/><w:lvlText w:val="•"/>'
        f'<w:lvlJc w:val="left"/><w:pPr><w:ind w:left="720" w:hanging="360"/></w:pPr><w:rPr><w:color w:val="{ACCENT}"/></w:rPr></w:lvl>'
        '</w:abstractNum>'
        '<w:abstractNum w:abstractNumId="1"><w:multiLevelType w:val="hybridMultilevel"/>'
        '<w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="decimal"/><w:lvlText w:val="%1."/>'
        f'<w:lvlJc w:val="left"/><w:pPr><w:ind w:left="720" w:hanging="360"/></w:pPr><w:rPr><w:b/><w:color w:val="{ACCENT}"/></w:rPr></w:lvl>'
        '</w:abstractNum>')
    nums = '<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num>'
    for k in range(num_lists):
        nums += (f'<w:num w:numId="{k + 2}"><w:abstractNumId w:val="1"/>'
                 '<w:lvlOverride w:ilvl="0"><w:startOverride w:val="1"/></w:lvlOverride></w:num>')
    return (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            f'<w:numbering {W_NS}>{abstract}{nums}</w:numbering>')


def render_docx(doc: Doc) -> bytes:
    style = template_style(doc.template)
    body: list[str] = []
    header_kind = style["header"]
    if style.get("cover"):
        body.append(_w_p(_w_run(style["label"]), "Label"))
        body.append(_w_p(_w_runs(doc.title), "Title"))
        if doc.subtitle:
            body.append(_w_p(_w_runs(doc.subtitle), "Subtitle"))
        for v in (doc.author, doc.date):
            if v:
                body.append(_w_p(_w_run(v, color=DARK, size=12)))
        body.append(_w_p(_w_run(label(doc.language, "prepared"), color=MUTED, size=9),
                         ppr_extra='<w:spacing w:before="2400"/>'))
        body.append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')
    elif header_kind != "letter":
        color = ACCENT if header_kind == "invoice" else None
        body.append(_w_p(_w_runs(doc.title, color=color), "Title"))
        meta = doc.subtitle if header_kind in ("resume", "invoice") else \
            " · ".join(v for v in (doc.subtitle, doc.date) if v)
        border = (f'<w:pBdr><w:bottom w:val="single" w:sz="12" w:space="6" '
                  f'w:color="{ACCENT}"/></w:pBdr>')
        body.append(_w_p(_w_runs(meta) if meta else "", "Subtitle", border))
    if toc_wanted(doc):
        body.append(_w_p(_w_run(label(doc.language, "contents")), "TOCHeading"))
        entries = []
        for n, h in enumerate(doc.headings(2), 1):
            entries.append(
                f'<w:p><w:pPr><w:pStyle w:val="TOC{h["level"]}"/></w:pPr>'
                f'<w:hyperlink w:anchor="_Toc{n:04d}" w:history="1">'
                f'{_w_run(plain(h["text"]))}</w:hyperlink></w:p>')
        if entries:
            entries[0] = entries[0].replace(
                "<w:hyperlink",
                '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
                '<w:r><w:instrText xml:space="preserve"> TOC \\o "1-2" \\h \\z \\u </w:instrText></w:r>'
                '<w:r><w:fldChar w:fldCharType="separate"/></w:r><w:hyperlink', 1)
            entries[-1] = entries[-1].replace(
                "</w:p>", '<w:r><w:fldChar w:fldCharType="end"/></w:r></w:p>')
        body.extend(entries)
        body.append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')
    toc_n = 0
    num_lists = 0
    for b in doc.blocks:
        t = b["type"]
        if t == "heading":
            bm = ""
            if b["level"] <= 2:
                toc_n += 1
                bm = (f'<w:bookmarkStart w:id="{toc_n}" w:name="_Toc{toc_n:04d}"/>'
                      f'<w:bookmarkEnd w:id="{toc_n}"/>')
            body.append(f'<w:p><w:pPr><w:pStyle w:val="Heading{b["level"]}"/></w:pPr>'
                        f'{bm}{_w_runs(b["text"])}</w:p>')
        elif t == "paragraph":
            body.append(_w_p(_w_runs(b["text"])))
        elif t == "quote":
            body.append(_w_p(_w_runs(b["text"]), "Quote"))
        elif t in ("bullets", "numbered"):
            if t == "numbered":
                num_lists += 1
                num_id = num_lists + 1
            else:
                num_id = 1
            for item in b["items"]:
                body.append(_w_p(_w_runs(item), "ListParagraph",
                                 f'<w:numPr><w:ilvl w:val="0"/><w:numId w:val="{num_id}"/></w:numPr>'))
            body.append(_w_p("", ppr_extra='<w:spacing w:after="60"/>'))
        elif t == "table":
            header = b["columns"] if any(c.strip() for c in b["columns"]) else None
            body.append(_docx_table(b["rows"], header))
            if b.get("caption"):
                body.append(_w_p(_w_run(b["caption"], color=MUTED, size=9)))
        elif t == "kv":
            body.append(_docx_table([list(p) for p in b["pairs"]], None, kv=True))
        elif t == "pagebreak":
            body.append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')
    title_pg = '<w:titlePg/>' if style.get("cover") else ""
    sect = ('<w:sectPr><w:footerReference w:type="default" r:id="rId4"/>'
            '<w:pgSz w:w="11906" w:h="16838"/>'
            '<w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134" '
            f'w:header="567" w:footer="567" w:gutter="0"/>{title_pg}</w:sectPr>')
    document = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                f'<w:document {W_NS}><w:body>{"".join(body)}{sect}</w:body></w:document>')
    left = "" if style["header"] == "letter" else x(plain(doc.title)[:80])
    page_label = label(doc.language, "page", n="\x01", total="\x02")
    pre, _, rest = page_label.partition("\x01")
    mid, _, post = rest.partition("\x02")
    footer = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<w:ftr {W_NS}>'
              f'<w:p><w:pPr><w:pStyle w:val="Footer"/><w:pBdr><w:top w:val="single" w:sz="4" w:space="6" w:color="{RULE}"/></w:pBdr></w:pPr>'
              f'<w:r><w:t xml:space="preserve">{left}</w:t></w:r><w:r><w:tab/></w:r>'
              f'<w:r><w:t xml:space="preserve">{x(pre)}</w:t></w:r>'
              '<w:fldSimple w:instr=" PAGE "><w:r><w:t>1</w:t></w:r></w:fldSimple>'
              f'<w:r><w:t xml:space="preserve">{x(mid)}</w:t></w:r>'
              '<w:fldSimple w:instr=" NUMPAGES "><w:r><w:t>1</w:t></w:r></w:fldSimple>'
              f'<w:r><w:t xml:space="preserve">{x(post)}</w:t></w:r></w:p></w:ftr>')
    rels = rels_xml([("rId1", "styles", "styles.xml"), ("rId2", "numbering", "numbering.xml"),
                     ("rId3", "settings", "settings.xml"), ("rId4", "footer", "footer1.xml")])
    settings = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<w:settings {W_NS}>'
                '<w:defaultTabStop w:val="720"/><w:characterSpacingControl w:val="doNotCompress"/>'
                '<w:compat><w:compatSetting w:name="compatibilityMode" w:uri="http://schemas.microsoft.com/office/word" w:val="15"/></w:compat>'
                '</w:settings>')
    ct = (CT_HEAD +
          '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
          '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
          '<Override PartName="/word/numbering.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.numbering+xml"/>'
          '<Override PartName="/word/settings.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.settings+xml"/>'
          '<Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>'
          '</Types>')
    return zip_parts({
        "[Content_Types].xml": ct,
        "_rels/.rels": ROOT_RELS.format(main="word/document.xml"),
        "docProps/core.xml": core_xml(doc),
        "docProps/app.xml": app_xml("Word"),
        "word/document.xml": document,
        "word/styles.xml": _DOCX_STYLES,
        "word/numbering.xml": _docx_numbering(num_lists),
        "word/settings.xml": settings,
        "word/footer1.xml": footer,
        "word/_rels/document.xml.rels": rels,
    })
