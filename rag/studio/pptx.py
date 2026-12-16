"""PPTX (16:9 slides) writer, standard library only."""

from __future__ import annotations

import re

from .doc import Doc, plain, spans
from .labels import label
from .ooxml import (ACCENT, ACCENT_SOFT, BODY, CS_FONT, CT_HEAD, DARK,
                    LATIN_FONT, MUTED, ROOT_RELS, RULE, ZEBRA, app_xml,
                    core_xml, rels_xml, x, zip_parts)
from .templates import template_style

P_NS = ('xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"')
SW, SH = 12192000, 6858000

_THEME = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="DocuMind">
<a:themeElements><a:clrScheme name="DocuMind">
<a:dk1><a:srgbClr val="{DARK}"/></a:dk1><a:lt1><a:srgbClr val="FFFFFF"/></a:lt1>
<a:dk2><a:srgbClr val="{BODY}"/></a:dk2><a:lt2><a:srgbClr val="{ZEBRA}"/></a:lt2>
<a:accent1><a:srgbClr val="{ACCENT}"/></a:accent1><a:accent2><a:srgbClr val="2563EB"/></a:accent2>
<a:accent3><a:srgbClr val="F59E0B"/></a:accent3><a:accent4><a:srgbClr val="DB2777"/></a:accent4>
<a:accent5><a:srgbClr val="7C3AED"/></a:accent5><a:accent6><a:srgbClr val="059669"/></a:accent6>
<a:hlink><a:srgbClr val="{ACCENT}"/></a:hlink><a:folHlink><a:srgbClr val="{MUTED}"/></a:folHlink></a:clrScheme>
<a:fontScheme name="DocuMind"><a:majorFont><a:latin typeface="{LATIN_FONT}"/><a:ea typeface=""/><a:cs typeface="{CS_FONT}"/></a:majorFont>
<a:minorFont><a:latin typeface="{LATIN_FONT}"/><a:ea typeface=""/><a:cs typeface="{CS_FONT}"/></a:minorFont></a:fontScheme>
<a:fmtScheme name="DocuMind"><a:fillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:fillStyleLst>
<a:lnStyleLst><a:ln w="6350"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln><a:ln w="12700"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln><a:ln w="19050"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln></a:lnStyleLst>
<a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle></a:effectStyleLst>
<a:bgFillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:bgFillStyleLst>
</a:fmtScheme></a:themeElements><a:objectDefaults/><a:extraClrSchemeLst/></a:theme>"""

_GRP = ('<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/>'
        '<a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>')

_MASTER = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<p:sldMaster {P_NS}>'
           '<p:cSld><p:bg><p:bgPr><a:solidFill><a:srgbClr val="FFFFFF"/></a:solidFill><a:effectLst/></p:bgPr></p:bg>'
           f'<p:spTree>{_GRP}</p:spTree></p:cSld>'
           '<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" '
           'accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>'
           '<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst>'
           '<p:txStyles><p:titleStyle/><p:bodyStyle/><p:otherStyle/></p:txStyles></p:sldMaster>')
_LAYOUT = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<p:sldLayout {P_NS} type="blank" preserve="1">'
           f'<p:cSld name="Blank"><p:spTree>{_GRP}</p:spTree></p:cSld>'
           '<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>')


def _a_run(text, size, color, bold=False):
    b = ' b="1"' if bold else ""
    return (f'<a:r><a:rPr lang="en-IN" sz="{int(size * 100)}"{b} dirty="0">'
            f'<a:solidFill><a:srgbClr val="{color}"/></a:solidFill>'
            f'<a:latin typeface="{LATIN_FONT}"/><a:cs typeface="{CS_FONT}"/></a:rPr>'
            f'<a:t>{x(text)}</a:t></a:r>')


def _a_runs(text, size, color, bold=False):
    return "".join(_a_run(t.replace("\n", " "), size, color, bold or b)
                   for t, b in spans(text))


def _a_para(text, size, color, *, bold=False, bullet=None, align="l", space_before=0):
    ppr = f'<a:pPr algn="{align}"'
    if bullet:
        ppr += ' marL="342900" indent="-342900"'
    ppr += ">"
    if space_before:
        ppr += f'<a:spcBef><a:spcPts val="{int(space_before * 100)}"/></a:spcBef>'
    if bullet:
        ppr += (f'<a:buClr><a:srgbClr val="{ACCENT}"/></a:buClr>'
                f'<a:buFont typeface="Arial"/><a:buChar char="{x(bullet)}"/>')
    else:
        ppr += "<a:buNone/>"
    ppr += "</a:pPr>"
    return f"<a:p>{ppr}{_a_runs(text, size, color, bold)}</a:p>"


class _Slide:
    def __init__(self):
        self.shapes: list[str] = []
        self.next_id = 1

    def _id(self) -> int:
        self.next_id += 1
        return self.next_id

    def rect(self, x0, y0, w, h, fill):
        sid = self._id()
        self.shapes.append(
            f'<p:sp><p:nvSpPr><p:cNvPr id="{sid}" name="Shape {sid}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
            f'<p:spPr><a:xfrm><a:off x="{int(x0)}" y="{int(y0)}"/><a:ext cx="{int(w)}" cy="{int(h)}"/></a:xfrm>'
            f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:solidFill><a:srgbClr val="{fill}"/></a:solidFill>'
            '<a:ln><a:noFill/></a:ln></p:spPr></p:sp>')

    def text(self, x0, y0, w, h, paragraphs: list[str], anchor="t"):
        sid = self._id()
        self.shapes.append(
            f'<p:sp><p:nvSpPr><p:cNvPr id="{sid}" name="Text {sid}"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
            f'<p:spPr><a:xfrm><a:off x="{int(x0)}" y="{int(y0)}"/><a:ext cx="{int(w)}" cy="{int(h)}"/></a:xfrm>'
            '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></p:spPr>'
            f'<p:txBody><a:bodyPr wrap="square" lIns="0" tIns="0" rIns="0" bIns="0" anchor="{anchor}"><a:normAutofit/></a:bodyPr>'
            f'<a:lstStyle/>{"".join(paragraphs)}</p:txBody></p:sp>')

    def table(self, x0, y0, w, header, rows):
        sid = self._id()
        ncols = max(len(r) for r in ([header] if header else []) + rows)
        lens = [4] * ncols
        for r in ([header] if header else []) + rows:
            for c, cell in enumerate(r):
                lens[c] = max(lens[c], min(len(plain(cell)), 40))
        widths = [int(w * n / sum(lens)) for n in lens]
        row_h = 420000

        def tc(text, head, zebra):
            fill = ACCENT if head else (ZEBRA if zebra else "FFFFFF")
            color = "FFFFFF" if head else BODY
            return (f'<a:tc><a:txBody><a:bodyPr/><a:lstStyle/><a:p>{_a_runs(text, 13, color, bold=head)}</a:p></a:txBody>'
                    f'<a:tcPr marL="91440" marR="91440" marT="45720" marB="45720" anchor="ctr">'
                    f'<a:lnB w="6350"><a:solidFill><a:srgbClr val="{RULE}"/></a:solidFill></a:lnB>'
                    f'<a:solidFill><a:srgbClr val="{fill}"/></a:solidFill></a:tcPr></a:tc>')

        trs = []
        if header:
            trs.append(f'<a:tr h="{row_h}">' + "".join(tc(c, True, False) for c in header) + "</a:tr>")
        for i, r in enumerate(rows):
            cells = (r + [""] * ncols)[:ncols]
            trs.append(f'<a:tr h="{row_h}">' + "".join(tc(c, False, i % 2 == 1) for c in cells) + "</a:tr>")
        grid = "".join(f'<a:gridCol w="{cw}"/>' for cw in widths)
        self.shapes.append(
            f'<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="{sid}" name="Table {sid}"/>'
            '<p:cNvGraphicFramePr><a:graphicFrameLocks noGrp="1"/></p:cNvGraphicFramePr><p:nvPr/></p:nvGraphicFramePr>'
            f'<p:xfrm><a:off x="{int(x0)}" y="{int(y0)}"/><a:ext cx="{int(sum(widths))}" cy="{row_h * len(trs)}"/></p:xfrm>'
            '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/table">'
            f'<a:tbl><a:tblPr firstRow="1" bandRow="1"/><a:tblGrid>{grid}</a:tblGrid>{"".join(trs)}</a:tbl>'
            '</a:graphicData></a:graphic></p:graphicFrame>')

    def xml(self) -> str:
        return (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<p:sld {P_NS}>'
                f'<p:cSld><p:spTree>{_GRP}{"".join(self.shapes)}</p:spTree></p:cSld>'
                '<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>')


def _short(text: str, limit: int = 190) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    if len(plain(text)) <= limit:
        return text
    cut = plain(text)[:limit]
    if " " in cut[limit // 2:]:
        cut = cut[: cut.rfind(" ")]
    return cut.rstrip(",;:") + "…"


def _slide_points(blocks: list[dict]) -> tuple[list[tuple[str, bool]], list[dict]]:
    points: list[tuple[str, bool]] = []
    tables: list[dict] = []
    for b in blocks:
        t = b["type"]
        if t == "heading":
            points.append((plain(b["text"]), True))
        elif t in ("paragraph", "quote"):
            sentences = re.split(r"(?<=[.!?।])\s+", b["text"].replace("\n", " "))
            for k in range(0, min(len(sentences), 6), 2):
                chunk = " ".join(sentences[k:k + 2]).strip()
                if chunk:
                    points.append((_short(chunk), False))
        elif t in ("bullets", "numbered"):
            points.extend((_short(i), False) for i in b["items"])
        elif t == "kv":
            points.extend((_short(f"**{k}:** {v}"), False) for k, v in b["pairs"])
        elif t == "table":
            tables.append(b)
    return points, tables


def build_slides(doc: Doc) -> list[_Slide]:
    slides: list[_Slide] = []
    margin = 640080
    lang = doc.language
    doc_title = plain(doc.title)

    def content_slide(title, note=""):
        s = _Slide()
        s.rect(0, 0, SW, 91440, ACCENT)
        s.text(margin, 380000, SW - 2 * margin, 820000,
               [_a_para(title, 30 if len(title) < 60 else 24, DARK, bold=True)], anchor="b")
        s.rect(margin, 1260000, 914400, 45720, ACCENT)
        foot = doc_title[:90] + (f"  ·  {note}" if note else "")
        s.text(margin, SH - 420000, SW - 2 * margin, 260000, [_a_para(foot, 10, MUTED)])
        slides.append(s)
        return s

    s = _Slide()
    s.rect(0, 0, SW, SH, ACCENT)
    s.text(margin, 900000, SW - 2 * margin, 1050000,
           [_a_para(template_style(doc.template)["label"].upper(), 14, ACCENT_SOFT, bold=True)],
           anchor="b")
    s.rect(margin, 2100000, 1300000, 60000, ACCENT_SOFT)
    s.text(margin, 2350000, SW - 2 * margin, 2000000,
           [_a_para(doc.title, 44 if len(doc_title) < 50 else 34, "FFFFFF", bold=True)])
    sub = [_a_para(v, 20, "E6F7F4") for v in (doc.subtitle, doc.author, doc.date) if v]
    if sub:
        s.text(margin, 4550000, SW - 2 * margin, 1400000, sub)
    slides.append(s)

    sections: list[tuple[str, list[dict]]] = []
    current: tuple[str, list[dict]] | None = None
    for b in doc.blocks:
        if b["type"] == "heading" and b["level"] == 1:
            current = (plain(b["text"]), [])
            sections.append(current)
        else:
            if current is None:
                current = (doc_title, [])
                sections.append(current)
            current[1].append(b)
    named = [t for t, _ in sections if t != doc_title]
    if len(named) >= 3:
        agenda = content_slide(label(lang, "agenda"))
        items = named[:10]
        agenda.text(margin, 1500000, SW - 2 * margin, SH - 2200000,
                    [_a_para(f"{n}.  {t}", 20 if len(items) <= 6 else 16, BODY,
                             space_before=8) for n, t in enumerate(items, 1)])
    for title, blocks in sections:
        points, tables = _slide_points(blocks)
        chunks = [points[k:k + 6] for k in range(0, len(points), 6)]
        for n, chunk in enumerate(chunks):
            s = content_slide(title + (" (cont.)" if n else ""))
            size = 16 if sum(len(t) for t, _ in chunk) > 520 else 20
            paras = [_a_para(t, size + (1 if h else 0), DARK if h else BODY, bold=h,
                             bullet=None if h else "•", space_before=10) for t, h in chunk]
            s.text(margin, 1500000, SW - 2 * margin, SH - 2100000, paras)
        for tb in tables:
            s = content_slide(tb.get("caption") or title, label(lang, "table"))
            header = tb["columns"] if any(c.strip() for c in tb["columns"]) else None
            rows = [[_short(c, 60) for c in r] for r in tb["rows"][:9]]
            if rows or header:
                s.table(margin, 1500000, SW - 2 * margin, header, rows)
    s = _Slide()
    s.rect(0, 0, SW, SH, DARK)
    s.text(margin, 2200000, SW - 2 * margin, 1200000,
           [_a_para(label(lang, "thanks"), 44, "FFFFFF", bold=True)], anchor="b")
    s.rect(margin, 3500000, 1300000, 60000, ACCENT)
    s.text(margin, 3750000, SW - 2 * margin, 900000, [_a_para(doc_title, 18, "CBD5E1")])
    slides.append(s)
    return slides


def render_pptx(doc: Doc) -> bytes:
    slides = build_slides(doc)
    files: dict[str, str | bytes] = {}
    pres_rels = [("rId1", "slideMaster", "slideMasters/slideMaster1.xml"),
                 ("rId2", "theme", "theme/theme1.xml"),
                 ("rId3", "presProps", "presProps.xml"),
                 ("rId4", "viewProps", "viewProps.xml"),
                 ("rId5", "tableStyles", "tableStyles.xml")]
    sld_ids = []
    ct = CT_HEAD + (
        '<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>'
        '<Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>'
        '<Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>'
        '<Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>'
        '<Override PartName="/ppt/presProps.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presProps+xml"/>'
        '<Override PartName="/ppt/viewProps.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.viewProps+xml"/>'
        '<Override PartName="/ppt/tableStyles.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.tableStyles+xml"/>')
    for n, slide in enumerate(slides, 1):
        rid = f"rId{n + 10}"
        pres_rels.append((rid, "slide", f"slides/slide{n}.xml"))
        sld_ids.append(f'<p:sldId id="{255 + n}" r:id="{rid}"/>')
        files[f"ppt/slides/slide{n}.xml"] = slide.xml()
        files[f"ppt/slides/_rels/slide{n}.xml.rels"] = rels_xml(
            [("rId1", "slideLayout", "../slideLayouts/slideLayout1.xml")])
        ct += (f'<Override PartName="/ppt/slides/slide{n}.xml" '
               'ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>')
    ct += "</Types>"
    presentation = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<p:presentation {P_NS} saveSubsetFonts="1">'
                    '<p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>'
                    f'<p:sldIdLst>{"".join(sld_ids)}</p:sldIdLst>'
                    f'<p:sldSz cx="{SW}" cy="{SH}"/><p:notesSz cx="6858000" cy="9144000"/>'
                    '</p:presentation>')
    head = {
        "[Content_Types].xml": ct,
        "_rels/.rels": ROOT_RELS.format(main="ppt/presentation.xml"),
        "docProps/core.xml": core_xml(doc),
        "docProps/app.xml": app_xml("PowerPoint"),
        "ppt/presentation.xml": presentation,
        "ppt/_rels/presentation.xml.rels": rels_xml(pres_rels),
        "ppt/slideMasters/slideMaster1.xml": _MASTER,
        "ppt/slideMasters/_rels/slideMaster1.xml.rels": rels_xml(
            [("rId1", "slideLayout", "../slideLayouts/slideLayout1.xml"),
             ("rId2", "theme", "../theme/theme1.xml")]),
        "ppt/slideLayouts/slideLayout1.xml": _LAYOUT,
        "ppt/slideLayouts/_rels/slideLayout1.xml.rels": rels_xml(
            [("rId1", "slideMaster", "../slideMasters/slideMaster1.xml")]),
        "ppt/theme/theme1.xml": _THEME,
        "ppt/presProps.xml": (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                              f'<p:presentationPr {P_NS}/>'),
        "ppt/viewProps.xml": (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                              f'<p:viewPr {P_NS}><p:normalViewPr/><p:gridSpacing cx="76200" cy="76200"/></p:viewPr>'),
        "ppt/tableStyles.xml": ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                                '<a:tblStyleLst xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
                                'def="{5C22544A-7EE6-4342-B048-85BDC9FD1C3A}"/>'),
    }
    head.update(files)
    return zip_parts(head)
