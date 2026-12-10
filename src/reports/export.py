"""Masked CSV and Excel for a list (src/reports/lists.py). No new dependency: the .xlsx is written with the standard library.

Every text cell is passed through the store's number masking again (phone and vehicle numbers), and a cell that begins with
= + - or @ is written as text so that a spreadsheet never runs it as a formula."""
from __future__ import annotations

import csv
import io
import re
import zipfile
from xml.sax.saxutils import escape

from ..register.mask import mask_free_text

FOOTER = "Department test data: accused pseudonymised, personal details masked"
FOOTER_TE = "శాఖ పరీక్షా డేటా: నిందితుల పేర్లు మారుపేర్లతో, వ్యక్తిగత వివరాలు దాచబడ్డాయి"
PAIRS = {"review": ("For review. A list is never a conclusion.", "సమీక్ష కోసం. జాబితా ఎప్పుడూ నిర్ధారణ కాదు."), "scope": ("Scope: ", "పరిధి: ")}
REVIEW, REVIEW_TE = PAIRS["review"]
XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
_BAD = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def clean(v):
    """A cell as it is written: numbers stay numbers; text is masked again and can never be read as a formula."""
    if v is None:
        return ""
    if isinstance(v, bool):
        return "yes" if v else ""
    if isinstance(v, (int, float)):
        return v
    s = _BAD.sub(" ", mask_free_text(str(v)))
    return "'" + s if s[:1] in ("=", "+", "-", "@") else s


def table(lst: dict, lang: str = "en", register: bool = True) -> list[list]:
    head = [[lst["title"]], [PAIRS["scope"][lang == "te"] + str(lst.get("scope") or "") + (f" · {lst['as_of']}" if lst.get("as_of") else "")]]
    if register:
        head.append([FOOTER_TE if lang == "te" else FOOTER])
    head.append([(REVIEW_TE if lang == "te" else REVIEW) + (" " + lst["note"] if lst.get("note") else "")])
    return head + [[]] + [list(lst["columns"])] + [[clean(v) for v in r] for r in lst["rows"]]


def to_csv(rows: list[list]) -> bytes:
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\r\n").writerows(rows)
    return ("﻿" + buf.getvalue()).encode("utf-8")          # the mark lets Excel read Telugu


def _col(i: int) -> str:
    s = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def to_xlsx(rows: list[list], sheet: str = "list") -> bytes:
    out = []
    for ri, row in enumerate(rows, 1):
        cells = []
        for ci, v in enumerate(row):
            ref = f"{_col(ci)}{ri}"
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                cells.append(f'<c r="{ref}"><v>{v}</v></c>')
            elif v != "":
                cells.append(f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{escape(str(v))}</t></is></c>')
        out.append(f'<row r="{ri}">{"".join(cells)}</row>')
    ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    pkg = "http://schemas.openxmlformats.org/package/2006"
    files = {
        "[Content_Types].xml": f'<Types xmlns="{pkg}/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                               '<Default Extension="xml" ContentType="application/xml"/>'
                               '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                               '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>',
        "_rels/.rels": f'<Relationships xmlns="{pkg}/relationships"><Relationship Id="rId1" Type="{rel}/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        "xl/workbook.xml": f'<workbook xmlns="{ns}" xmlns:r="{rel}"><sheets><sheet name="{escape(sheet[:31])}" sheetId="1" r:id="rId1"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": f'<Relationships xmlns="{pkg}/relationships"><Relationship Id="rId1" Type="{rel}/worksheet" Target="worksheets/sheet1.xml"/></Relationships>',
        "xl/worksheets/sheet1.xml": f'<worksheet xmlns="{ns}"><sheetData>{"".join(out)}</sheetData></worksheet>',
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, body in files.items():
            z.writestr(name, '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' + body)
    return buf.getvalue()


def render(lst: dict, fmt: str = "csv", lang: str = "en", register: bool = True) -> dict:
    rows = table(lst, lang, register)
    data = to_xlsx(rows, lst["name"]) if fmt == "xlsx" else to_csv(rows)
    return {"data": data, "filename": f"ufir_{lst['name']}.{'xlsx' if fmt == 'xlsx' else 'csv'}", "mime": XLSX_MIME if fmt == "xlsx" else "text/csv", "rows": len(lst["rows"]),
            "columns": len(lst["columns"])}
