"""XLSX and CSV writers for the tables in a studio document."""

from __future__ import annotations

import csv
import io
import re

from .doc import Doc, plain
from .ooxml import (ACCENT, BODY, CT_HEAD, LATIN_FONT, ROOT_RELS, RULE,
                    ZEBRA, app_xml, core_xml, rels_xml, x, zip_parts)

_NUM = re.compile(r"^-?(?:₹\s?)?(?:\d{1,3}(?:,\d{2,3})+|\d+)(?:\.\d+)?$")


def _number(text: str):
    t = plain(text).strip()
    if not _NUM.match(t) or (len(t) > 1 and t.startswith("0") and not t.startswith("0.")):
        return None
    t = t.replace("₹", "").replace(",", "").strip()
    if len(t.replace(".", "").replace("-", "")) > 15:
        return None
    try:
        return float(t) if "." in t else int(t)
    except ValueError:
        return None


def _col(n: int) -> str:
    s = ""
    n += 1
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def sheet_tables(doc: Doc) -> list[tuple[str, list[str], list[list[str]]]]:
    out = []
    last_heading = ""
    for b in doc.blocks:
        if b["type"] == "heading":
            last_heading = plain(b["text"])
        elif b["type"] == "table":
            name = b.get("caption") or last_heading or f"Table {len(out) + 1}"
            out.append((name, [plain(c) for c in b["columns"]],
                        [[plain(c) for c in r] for r in b["rows"]]))
        elif b["type"] == "kv":
            name = last_heading or "Details"
            out.append((name, ["Field", "Value"],
                        [[plain(k), plain(v)] for k, v in b["pairs"]]))
    if not out:
        rows = []
        section = plain(doc.title)
        for b in doc.blocks:
            t = b["type"]
            if t == "heading":
                section = plain(b["text"])
            elif t in ("paragraph", "quote"):
                rows.append([section, plain(b["text"])])
            elif t in ("bullets", "numbered"):
                rows.extend([section, plain(i)] for i in b["items"])
        out.append(("Content", ["Section", "Content"], rows))
    return out


_STYLES = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
           '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
           '<numFmts count="1"><numFmt numFmtId="164" formatCode="#,##0.##"/></numFmts>'
           f'<fonts count="2"><font><sz val="11"/><color rgb="FF{BODY}"/><name val="{LATIN_FONT}"/><family val="2"/></font>'
           f'<font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="{LATIN_FONT}"/><family val="2"/></font></fonts>'
           '<fills count="4"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>'
           f'<fill><patternFill patternType="solid"><fgColor rgb="FF{ACCENT}"/><bgColor indexed="64"/></patternFill></fill>'
           f'<fill><patternFill patternType="solid"><fgColor rgb="FF{ZEBRA}"/><bgColor indexed="64"/></patternFill></fill></fills>'
           '<borders count="2"><border><left/><right/><top/><bottom/><diagonal/></border>'
           f'<border><left/><right/><top/><bottom style="thin"><color rgb="FF{RULE}"/></bottom><diagonal/></border></borders>'
           '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
           '<cellXfs count="6"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
           '<xf numFmtId="0" fontId="1" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf>'
           '<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf>'
           '<xf numFmtId="0" fontId="0" fillId="3" borderId="1" xfId="0" applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf>'
           '<xf numFmtId="164" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1"/>'
           '<xf numFmtId="164" fontId="0" fillId="3" borderId="1" xfId="0" applyNumberFormat="1" applyFill="1" applyBorder="1"/>'
           '</cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
           '</styleSheet>')


def render_xlsx(doc: Doc) -> bytes:
    used: set[str] = set()
    sheets = []
    for n, (name, cols, rows) in enumerate(sheet_tables(doc), 1):
        clean = re.sub(r"[\[\]:*?/\\']", " ", plain(name)).strip()[:28] or f"Sheet{n}"
        base, k = clean, 2
        while clean.lower() in used:
            clean = f"{base[:25]} {k}"
            k += 1
        used.add(clean.lower())
        ncols = max([len(cols)] + [len(r) for r in rows] + [1])
        widths = [10.0] * ncols
        for r in [cols] + rows:
            for c, v in enumerate(r):
                widths[c] = min(60.0, max(widths[c], len(v) * 1.15 + 2))
        xml_rows = []
        for ri, r in enumerate([cols] + rows, 1):
            cells = []
            for c in range(ncols):
                v = r[c] if c < len(r) else ""
                ref = f"{_col(c)}{ri}"
                if ri == 1:
                    cells.append(f'<c r="{ref}" t="inlineStr" s="1"><is><t xml:space="preserve">{x(v)}</t></is></c>')
                    continue
                num = _number(v)
                style = 3 if ri % 2 else 2
                if num is not None:
                    cells.append(f'<c r="{ref}" s="{style + 2}"><v>{num}</v></c>')
                elif v:
                    cells.append(f'<c r="{ref}" t="inlineStr" s="{style}"><is><t xml:space="preserve">{x(v)}</t></is></c>')
                else:
                    cells.append(f'<c r="{ref}" s="{style}"/>')
            xml_rows.append(f'<row r="{ri}">{"".join(cells)}</row>')
        last = f"{_col(ncols - 1)}{len(rows) + 1}"
        cols_xml = "".join(f'<col min="{c + 1}" max="{c + 1}" width="{w:.1f}" customWidth="1"/>'
                           for c, w in enumerate(widths))
        selected = ' tabSelected="1"' if n == 1 else ""
        sheet = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                 '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
                 f'<dimension ref="A1:{last}"/>'
                 f'<sheetViews><sheetView workbookViewId="0"{selected}>'
                 '<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'
                 '<sheetFormatPr defaultRowHeight="18"/>'
                 f'<cols>{cols_xml}</cols><sheetData>{"".join(xml_rows)}</sheetData>'
                 + (f'<autoFilter ref="A1:{last}"/>' if rows else "") +
                 '<pageMargins left="0.7" right="0.7" top="0.75" bottom="0.75" header="0.3" footer="0.3"/>'
                 '</worksheet>')
        sheets.append((clean, sheet))
    sheet_xml = "".join(f'<sheet name="{x(n)}" sheetId="{i}" r:id="rId{i}"/>'
                        for i, (n, _s) in enumerate(sheets, 1))
    workbook = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
                f'<bookViews><workbookView/></bookViews><sheets>{sheet_xml}</sheets></workbook>')
    wb_rels = rels_xml([(f"rId{i}", "worksheet", f"worksheets/sheet{i}.xml")
                        for i in range(1, len(sheets) + 1)]
                       + [(f"rId{len(sheets) + 1}", "styles", "styles.xml")])
    ct = CT_HEAD + (
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        + "".join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                  for i in range(1, len(sheets) + 1)) + "</Types>")
    files = {
        "[Content_Types].xml": ct,
        "_rels/.rels": ROOT_RELS.format(main="xl/workbook.xml"),
        "docProps/core.xml": core_xml(doc),
        "docProps/app.xml": app_xml("Excel"),
        "xl/workbook.xml": workbook,
        "xl/_rels/workbook.xml.rels": wb_rels,
        "xl/styles.xml": _STYLES,
    }
    for i, (_n, sheet) in enumerate(sheets, 1):
        files[f"xl/worksheets/sheet{i}.xml"] = sheet
    return zip_parts(files)


def render_csv(doc: Doc) -> bytes:
    """UTF-8 CSV with a BOM (so Excel shows Indian scripts correctly)."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\r\n")
    tables = sheet_tables(doc)
    for n, (name, cols, rows) in enumerate(tables):
        if len(tables) > 1:
            if n:
                writer.writerow([])
            writer.writerow([f"# {name}"])
        writer.writerow(cols)
        writer.writerows(rows)
    return ("\ufeff" + buf.getvalue()).encode("utf-8")
