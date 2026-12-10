"""P16: fill the Department's own blank .docx in place, so the layout stays theirs.

The blank form is opened read-only from the Formats folder and the result is written to memory - the Department's file is
never changed and never copied into the repository. What goes where is a field map (data/forms/maps/<form>.json):

  "slots": [{"p": 11, "t": ":  {1.district}"}, {"tbl": 0, "r": 0, "c": 1, "cp": 0, "t": ":  {7.accused[1].sno}"}, ...]
      the paragraph (body paragraph index, or table / row / cell / paragraph-in-cell) gets the text "t"; each {key} is the
      field's value, or the yellow "[to be filled by officer]" when the register is silent. Rewriting the paragraph is also how
      leftovers from earlier drafts are removed ("S/o", "Sub-Inspector", a sample case row). A slot may instead give
      "sub": [[regex, replacement], ...] - the Department's own wording is kept and values go into its gaps.
  "rows":  [{"tbl": 1, "template_row": 2, "prefix": "row", "cols": ["sl", ...]}]
      one table row per record, cloned from the form's own example row, which is then removed.
Filled fields that have no slot in the form (a third accused, say) go on a continuation sheet at the end.
"""
from __future__ import annotations

import copy
import io
import re
from pathlib import Path

from .fields import printable

_TOKEN = re.compile(r"\{([^{}]+)\}")
ABSENT = "—"


def _segments(text: str, F: dict, used: set) -> list[tuple[str, bool]]:
    out, pos = [], 0
    for m in _TOKEN.finditer(text):
        if m.start() > pos:
            out.append((text[pos:m.start()], False))
        f = F.get(m.group(1))
        if f is None:
            out.append((ABSENT, False))
        else:
            used.add(f["key"])
            out.append((printable(f), f["status"] != "filled"))
        pos = m.end()
    if pos < len(text):
        out.append((text[pos:], False))
    return out


def set_par(par, segs: list[tuple[str, bool]], small_pt: float | None = None):
    """Replace the paragraph's text, keeping the font of its first run. Values the officer must fill are highlighted."""
    from docx.enum.text import WD_COLOR_INDEX
    from docx.oxml.ns import qn
    runs = par._p.findall(qn("w:r"))
    rpr = next((copy.deepcopy(r.find(qn("w:rPr"))) for r in runs if r.find(qn("w:rPr")) is not None), None)
    for r in runs:
        par._p.remove(r)
    for text, hl in segs:
        if not text:
            continue
        run = par.add_run(text)
        if rpr is not None:
            old = run._r.find(qn("w:rPr"))
            if old is not None:
                run._r.remove(old)
            run._r.insert(0, copy.deepcopy(rpr))
        if hl:
            run.font.highlight_color = WD_COLOR_INDEX.YELLOW
            if small_pt:                                              # narrow slots: keep the placeholder on one line
                from docx.shared import Pt
                run.font.size = Pt(small_pt)


def _cells(row, table):
    from docx.table import _Cell
    return [_Cell(tc, table) for tc in row._tr.tc_lst]


def fill_in_place(template: Path, spec: dict, form: dict, store_label: str = "") -> bytes:
    from docx import Document
    from docx.shared import Pt
    doc = Document(str(template))
    F = {f["key"]: f for f in form["fields"]}
    used: set = set()
    pars, tables = list(doc.paragraphs), list(doc.tables)
    targets = []
    for s in spec.get("slots", []):                                   # resolve every target before anything is changed
        if "tbl" in s:
            t = tables[s["tbl"]]
            par = _cells(t.rows[s["r"]], t)[s["c"]].paragraphs[s.get("cp", 0)]
        else:
            par = pars[s["p"]]
        text = s.get("t")
        if text is None:                                              # "sub": keep the Department's wording, put values into its gaps
            text = par.text
            for pat, rep in s.get("sub", []):
                text, n = re.subn(pat, lambda m, rep=rep: rep, text, count=1)
                if not n:
                    raise ValueError(f"field map {spec.get('form')}: pattern {pat!r} not found in the form (the blank form changed?)")
        if s.get("append"):                                           # value after the form's own label
            text = text.rstrip(" -") + "  " + s["append"]
        if s.get("dots"):                                             # every dotted gap in the line is for the officer
            text = re.sub(r"(?:…[….]*|\.{4,}|_{3,})", " {%s} " % s["dots"], text)
        targets.append((par, text))
    small = spec.get("placeholder_pt")
    for par, text in targets:
        set_par(par, _segments(text, F, used), small)
    for rs in spec.get("rows", []):
        t = tables[rs["tbl"]]
        tpl = t.rows[rs["template_row"]]._tr
        ns = sorted({int(m.group(1)) for k in F for m in [re.match(rf"^{re.escape(rs['prefix'])}\[(\d+)\]\.", k)] if m})
        from docx.table import _Row
        for n in ns:
            tr = copy.deepcopy(tpl)
            tpl.addprevious(tr)
            for cell, col in zip(_cells(_Row(tr, t), t), rs["cols"]):
                for extra in cell.paragraphs[1:]:
                    extra._p.getparent().remove(extra._p)
                set_par(cell.paragraphs[0], _segments("{%s[%d].%s}" % (rs["prefix"], n, col), F, used))
        tpl.getparent().remove(tpl)
    rest = [f for f in form["fields"] if f["status"] == "filled" and f["key"] not in used and not f["key"].startswith(tuple(spec.get("not_printed", [])))]
    if rest:
        doc.add_page_break()
        doc.add_paragraph().add_run("Continuation sheet — further particulars from the register").bold = True
        t = doc.add_table(rows=0, cols=2)
        try:
            t.style = "Table Grid"
        except Exception:                                             # the Department's file may not define that style
            pass
        for f in rest:
            c = t.add_row().cells
            c[0].paragraphs[0].add_run(f["label"])
            c[1].paragraphs[0].add_run(f["value"])
    for note in form.get("notes", []):
        doc.add_paragraph().add_run("Note: " + note).italic = True
    from .docx_fill import FOOTER
    fp = doc.sections[-1].footer.paragraphs
    run = (fp[0] if fp else doc.sections[-1].footer.add_paragraph()).add_run("  " + " · ".join(x for x in (store_label, FOOTER) if x))
    run.font.size = Pt(7)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
