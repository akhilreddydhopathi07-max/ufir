"""P16: write a form as .docx.

Two ways, chosen per form:
  * IN PLACE - the Department's own blank .docx is opened from the Formats folder (read in place, never copied into the
    repository) and filled through a field map in data/forms/maps/<form>.json, so the layout stays theirs;
  * REBUILT  - when the Department's file is not on this machine (tests, a fresh clone) or a form is too fragile to fill in
    place, the form is rebuilt with the same title, item numbers and order.
The result says which way was used ("layout": "department" | "rebuilt").

Blank fields print as a yellow-highlighted "[to be filled by officer]"; sensitive fields are never filled.
"""
from __future__ import annotations

import io
import json
import os
import re
from pathlib import Path

from .fields import NEVER_PLACEHOLDER, PLACEHOLDER, printable

ROOT = Path(__file__).resolve().parents[2]
MAPS = ROOT / "data" / "forms" / "maps"
FOOTER = "Pre-filled by u-FIR from the register. Yellow = to be filled by the officer. The officer decides; nothing here is final."
LEFTOVERS = ("Machilipatnam", "Pulsar", "plastic cans", "Thursday")          # text left in the blank forms from earlier case drafts
HEADINGS = {"fir": ["FIRST INFORMATION REPORT", "(Under Section 173 B.N.S.S.)"],
            "chargesheet": ["CHARGE SHEET"],
            "destruction": ["PROPOSALS FOR DESTRUCTION OF I.D. LIQUOR", "Statement of I.D. liquor cases"],
            "vehicle": ["PROPOSAL FOR CONFISCATION OF VEHICLE"]}
_ROW = re.compile(r"^(.*)\[(\d+)\]\.(\w+)$")


def forms_roots() -> list[Path]:
    """Folders that may hold the Department's blank forms on this machine. Never inside the repository."""
    home = Path.home()
    cands = [os.environ.get("UFIR_FORMS_DIR"), home / "Downloads" / "Datasets for u-FIR" / "Formats", home / "Desktop" / "Datasets for u-FIR" / "formats",
             home / "Downloads" / "Datasets for u-FIR", home / "Desktop" / "Datasets for u-FIR", home / "mnt" / "formats", home / "mnt" / "Datasets for u-FIR"]
    return [Path(c) for c in cands if c and Path(c).is_dir()]


def find_template(name: str) -> Path | None:
    """The blank form by file name, in a forms folder or one level below it (the zip unpacks into sub-folders)."""
    for root in forms_roots():
        for cand in [root / name, *root.glob(f"*/{name}"), *root.glob(f"*/*/{name}")]:
            if cand.is_file():
                return cand
    return None


def forms_dir() -> Path | None:
    r = forms_roots()
    return r[0] if r else None


def _highlight(run):
    from docx.enum.text import WD_COLOR_INDEX
    run.font.highlight_color = WD_COLOR_INDEX.YELLOW


def _put(par, text: str, status: str, bold_label: str | None = None):
    if bold_label:
        par.add_run(bold_label).bold = True
    run = par.add_run(text)
    if status != "filled":
        _highlight(run)
    return run


def _groups(fields: list[dict]):
    """Consecutive table cells (key 'x[1].name') become one table; everything else is a single line."""
    out, cur = [], None
    for f in fields:
        m = _ROW.match(f["key"])
        if m:
            if cur is None or cur["prefix"] != m.group(1):
                cur = {"prefix": m.group(1), "rows": {}, "cols": []}
                out.append(cur)
            cur["rows"].setdefault(int(m.group(2)), {})[m.group(3)] = f
            if m.group(3) not in cur["cols"]:
                cur["cols"].append(m.group(3))
        else:
            cur = None
            out.append(f)
    return out


def render_rebuilt(form: dict, store_label: str = "") -> bytes:
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt
    doc = Document()
    doc.styles["Normal"].font.size = Pt(11)
    for i, h in enumerate(HEADINGS.get(form["form"], [form["title"]])):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(h)
        r.bold = True
        r.font.size = Pt(14 if i == 0 else 11)
    for g in _groups(form["fields"]):
        if "prefix" not in g:
            _put(doc.add_paragraph(), printable(g), g["status"], bold_label=g["label"] + ": ")
            continue
        cols = g["cols"]
        first = g["rows"][min(g["rows"])]
        t = doc.add_table(rows=1, cols=len(cols))
        t.style = "Table Grid"
        for j, c in enumerate(cols):
            label = first[c]["label"].split(" — ", 1)[-1] if c in first else c
            t.rows[0].cells[j].paragraphs[0].add_run(label[:1].upper() + label[1:]).bold = True
        for n in sorted(g["rows"]):
            cells = t.add_row().cells
            for j, c in enumerate(cols):
                f = g["rows"][n].get(c)
                if f:
                    _put(cells[j].paragraphs[0], printable(f), f["status"])
        doc.add_paragraph()
    for note in form.get("notes", []):
        r = doc.add_paragraph().add_run("Note: " + note)
        r.italic = True
    fp = doc.sections[0].footer.paragraphs[0]
    fp.add_run(" · ".join(x for x in (store_label, FOOTER) if x)).font.size = Pt(8)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def render(form: dict, store_label: str = "") -> dict:
    """-> {"docx": bytes, "layout": "department" | "rebuilt", "template": file name or None}"""
    mp = MAPS / f"{form['form']}.json"
    if mp.exists():
        spec = json.loads(mp.read_text(encoding="utf-8"))
        tpl = find_template(spec["template"])
        if tpl:
            from .inplace import fill_in_place
            return {"docx": fill_in_place(tpl, spec, form, store_label), "layout": "department", "template": spec["template"]}
    return {"docx": render_rebuilt(form, store_label), "layout": "rebuilt", "template": None}


def docx_text(data: bytes) -> str:
    """All visible text of a .docx (body, tables, headers, footers) - used by the tests and the leftover check."""
    from docx import Document
    doc = Document(io.BytesIO(data))
    out = []

    def walk(container):
        for p in container.paragraphs:
            out.append(p.text)
        for t in container.tables:
            for row in t.rows:
                for cell in row.cells:
                    walk(cell)
    walk(doc)
    for s in doc.sections:
        walk(s.header)
        walk(s.footer)
    return "\n".join(out)
