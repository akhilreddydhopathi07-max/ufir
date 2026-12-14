"""Custom Department forms: a station (or HQ) designs its own form once, then u-FIR pre-fills it for any case in scope.

A template is a name, the stations it is for (none = every station) and a list of fields. Each field either takes its value
from a field of the First Information Report that u-FIR already pre-fills for the case (the same builder, the same sources,
the same role scope as the Department forms tab), or is written by the officer ("text"). A template may also carry a Word
file (.docx) with {{placeholders}}: generating fills the placeholders in the station's own layout; without one, u-FIR lays the
form out as a two-column table.

Templates live in data/custom_forms/ (UFIR_CUSTOM_FORMS_DIR to move it); nothing here touches the register or any existing
store. Every saved template and every generated form writes ONE entry to the existing audit log: names and counts only."""
from __future__ import annotations

import datetime as dt
import io
import json
import os
import re
import secrets
from pathlib import Path

from .. import service as S
from ..audit import log as audit

ROOT = Path(__file__).resolve().parents[2]
MAX_DOCX = 5 * 1024 * 1024
PLACEHOLDER = re.compile(r"\{\{\s*([A-Za-z0-9_.\[\]\-]+)\s*\}\}")
MARK = "u-FIR custom form (station template) - pre-filled from the register for the officer to check; not an official Department form until approved"
# A placeholder written in plain words finds its FIR field (the FIR builder's own keys work as they are, too).
ALIASES = {
    "district": "1.district", "station": "1.ps", "ps": "1.ps", "police_station": "1.ps", "fir_no": "1.fir_no", "cr_no": "1.fir_no", "crime_no": "1.fir_no",
    "date": "1.date", "fir_date": "1.date", "sections": "2.acts_sections", "acts_sections": "2.acts_sections", "acts": "2.acts_sections",
    "day": "3.day", "occurrence_date": "3.date_from", "place": "5.place", "place_of_offence": "5.place", "detecting_officer": "6.unit", "detected_by": "6.unit",
    "accused_name": "7.accused[1].name", "accused": "7.accused[1].name", "accused_1": "7.accused[1].name", "accused_status": "7.accused[1].sno",
}


def _dir() -> Path:
    d = Path(os.environ.get("UFIR_CUSTOM_FORMS_DIR") or ROOT / "data" / "custom_forms")
    (d / "templates").mkdir(parents=True, exist_ok=True)
    return d


def _load() -> list[dict]:
    f = _dir() / "forms.json"
    if not f.is_file():
        return []
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def _save(rows: list[dict]) -> None:
    f = _dir() / "forms.json"
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(f)


def _now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", (s or "").lower()).strip("_")[:40] or "field"


def _log(user, object_type: str, object_id: str, action: str, after: dict, case_id: str | None = None, scope: list[str] | None = None) -> int:
    con = S._con()
    seq = audit.append(con, {"actor_type": "officer", "actor_id": user.user_id, "role": user.role, "jurisdiction": user.jurisdiction,
                             "event_type": "officer_action", "object_type": object_type, "object_id": object_id, "case_id": case_id,
                             "scope_stations": sorted(scope if scope is not None else user.stations), "action": action, "before": None, "after": after, "reason": ""})
    con.close()
    return seq


def _visible(user, t: dict) -> bool:
    return not t.get("archived") and (not t.get("stations") or bool(set(t["stations"]) & set(user.stations)))


def _may_edit(user, t: dict) -> bool:
    return user.role == "HQ" or t.get("created_by") == user.user_id or (bool(t.get("stations")) and set(t["stations"]) <= set(user.stations))


def _public(t: dict) -> dict:
    return {k: t.get(k) for k in ("id", "name", "description", "stations", "fields", "created_by", "created_at", "updated_at")} | {"has_docx": bool(t.get("docx"))}


# ------------------------------------------------------------------------------------------------ reads (write nothing)
def catalog(user) -> dict:
    """The FIR fields a custom field may take its value from: key and label, from the FIR builder for a case in the caller's scope.
    Fields u-FIR never fills (religion, caste, passport...) are left out, as are the second and later accused."""
    items = S.list_cases(user, limit=1)["items"]
    if not items:
        return {"fields": []}
    pv = S.form_preview(user, "fir", case_id=items[0]["case_id"])
    out = [{"key": f["key"], "label": f["label"]} for f in pv.get("fields", [])
           if f.get("status") != "never" and not re.search(r"accused\[(?:[2-9]|\d\d+)\]", f["key"])]
    return {"fields": out, "aliases": ALIASES}


def list_templates(user) -> dict:
    return {"templates": [_public(t) | {"can_edit": _may_edit(user, t)} for t in _load() if _visible(user, t)]}


def _get(user, tpl_id: str) -> dict | None:
    return next((t for t in _load() if t["id"] == tpl_id and _visible(user, t)), None)


def _values(user, t: dict, case_id: str, overrides: dict | None = None) -> dict:
    if not user.sees(case_id):
        return S.restricted(S._district_of_case(case_id), user)
    pv = S.form_preview(user, "fir", case_id=case_id)
    if "fields" not in pv:
        return pv
    fir = {f["key"]: f for f in pv["fields"]}
    rows = []
    for f in t["fields"]:
        src = f.get("source") or "text"
        hit = fir.get(src) if src != "text" else None
        val = hit.get("value") if hit else (f.get("default") or None)
        source = (hit or {}).get("source") if hit else ("officer" if src == "text" else None)
        if overrides and f["id"] in overrides and str(overrides[f["id"]]).strip():
            val, source = str(overrides[f["id"]]).strip()[:2000], "officer (edited before generating)"
        rows.append({"id": f["id"], "label": f["label"], "source_key": src, "value": val, "source": source, "status": "filled" if val else "blank"})
    filled = sum(1 for r in rows if r["value"])
    return {"template": _public(t), "case_id": case_id, "fields": rows, "counts": {"fields": len(rows), "filled": filled, "blank": len(rows) - filled}}


def preview(user, tpl_id: str, case_id: str) -> dict:
    t = _get(user, tpl_id)
    if not t:
        return {"error": "not found"}
    return _values(user, t, case_id)


# ------------------------------------------------------------------------------------------------ actions (one audit entry each)
def _clean_fields(fields, catalog_keys: set[str]) -> list[dict] | str:
    if not isinstance(fields, list) or not fields:
        return "a form needs at least one field"
    if len(fields) > 120:
        return "a form may hold at most 120 fields"
    out, seen = [], set()
    for f in fields:
        if not isinstance(f, dict) or not str(f.get("label", "")).strip():
            return "every field needs a label"
        fid = _slug(f.get("id") or f["label"])
        while fid in seen:
            fid += "_2"
        seen.add(fid)
        src = str(f.get("source") or "text")
        if src != "text" and src not in catalog_keys:
            return f"unknown source field: {src}"
        out.append({"id": fid, "label": str(f["label"]).strip()[:200], "source": src, "default": str(f.get("default") or "")[:500]})
    return out


def _clean_stations(user, stations) -> list[str] | str:
    """None or empty means every station for HQ, and the officer's own stations for everyone else."""
    st = sorted({str(s) for s in (stations or [])})
    if not st and user.role != "HQ":
        return sorted(user.stations)
    bad = [s for s in st if s not in user.stations]
    if bad:
        return f"stations outside your jurisdiction: {', '.join(bad)}"
    return st


def save(user, body: dict, tpl_id: str | None = None) -> dict:
    """Create (tpl_id None) or update a template. One audit entry: name, number of fields and stations."""
    name = str(body.get("name") or "").strip()[:160]
    if not name:
        return {"error": "a form needs a name"}
    keys = {f["key"] for f in catalog(user)["fields"]}
    fields = _clean_fields(body.get("fields"), keys)
    if isinstance(fields, str):
        return {"error": fields}
    stations = _clean_stations(user, body.get("stations"))
    if isinstance(stations, str):
        return {"error": stations}
    rows = _load()
    if tpl_id:
        t = next((x for x in rows if x["id"] == tpl_id and _visible(user, x)), None)
        if not t:
            return {"error": "not found"}
        if not _may_edit(user, t):
            return {"error": "only the station that made this form, or HQ, may change it"}
        t.update({"name": name, "description": str(body.get("description") or "")[:500], "fields": fields, "stations": stations, "updated_at": _now()})
        action = "update"
    else:
        t = {"id": f"{_slug(name)[:24]}-{secrets.token_hex(3)}", "name": name, "description": str(body.get("description") or "")[:500], "fields": fields,
             "stations": stations, "docx": None, "created_by": user.user_id, "created_at": _now(), "updated_at": _now(), "archived": False}
        rows.append(t)
        action = "create"
    _save(rows)
    seq = _log(user, "custom_form_template", t["id"], action, {"form": t["name"], "fields": len(fields), "stations": len(stations), "docx": bool(t.get("docx"))},
               scope=stations or None)
    return {"template": _public(t) | {"can_edit": True}, "audit_seq": seq}


def archive(user, tpl_id: str) -> dict:
    rows = _load()
    t = next((x for x in rows if x["id"] == tpl_id and _visible(user, x)), None)
    if not t:
        return {"error": "not found"}
    if not _may_edit(user, t):
        return {"error": "only the station that made this form, or HQ, may remove it"}
    t["archived"], t["updated_at"] = True, _now()                 # kept on disk (and in the log); only hidden from the list
    _save(rows)
    return {"id": tpl_id, "archived": True, "audit_seq": _log(user, "custom_form_template", tpl_id, "archive", {"form": t["name"]}, scope=t.get("stations") or None)}


def _docx_text_parts(doc):
    """Every paragraph of a document: body, tables (nested too), headers and footers."""
    def walk(container):
        for p in container.paragraphs:
            yield p
        for tb in getattr(container, "tables", []):
            for row in tb.rows:
                for cell in row.cells:
                    yield from walk(cell)
    yield from walk(doc)
    for sec in doc.sections:
        for part in (sec.header, sec.footer):
            yield from walk(part)


def upload(user, data: bytes, filename: str, stations=None) -> dict:
    """A station's own Word form with {{placeholders}} becomes a template: one field per placeholder, matched to the FIR field
    of the same name where there is one (otherwise the officer writes it). The file is kept with the template. One audit entry."""
    from docx import Document
    if not (filename or "").lower().endswith(".docx"):
        return {"error": "upload a Word file (.docx) with {{placeholders}}, for example {{fir_no}}, {{station}}, {{accused_name}}"}
    if len(data) > MAX_DOCX:
        return {"error": "the file is larger than 5 MB"}
    try:
        doc = Document(io.BytesIO(data))
    except Exception:  # noqa: BLE001 - any parse failure means "not a Word file we can read"
        return {"error": "this file could not be read as a Word document"}
    names: list[str] = []
    for p in _docx_text_parts(doc):
        for m in PLACEHOLDER.findall(p.text):
            if m not in names:
                names.append(m)
    if not names:
        return {"error": "no {{placeholders}} were found in the file; write one where each value should go, for example {{fir_no}}"}
    keys = {f["key"] for f in catalog(user)["fields"]}
    fields = []
    for n in names[:120]:
        src = n if n in keys else ALIASES.get(_slug(n), "text")
        fields.append({"id": n, "label": n.replace("_", " ").replace(".", " ").strip().capitalize(), "source": src if src in keys or src == "text" else "text"})
    st = _clean_stations(user, stations)
    if isinstance(st, str):
        return {"error": st}
    name = Path(filename).stem.replace("_", " ").strip()[:160] or "Uploaded form"
    tid = f"{_slug(name)[:24]}-{secrets.token_hex(3)}"
    (_dir() / "templates" / f"{tid}.docx").write_bytes(data)
    rows = _load()
    t = {"id": tid, "name": name, "description": f"Uploaded from {Path(filename).name}", "fields": [{**f, "id": f["id"], "default": ""} for f in fields],
         "stations": st, "docx": f"{tid}.docx", "created_by": user.user_id, "created_at": _now(), "updated_at": _now(), "archived": False}
    rows.append(t)
    _save(rows)
    seq = _log(user, "custom_form_template", tid, "upload", {"form": name, "fields": len(fields), "stations": len(st), "docx": True,
               "matched": sum(1 for f in fields if f["source"] != "text")}, scope=st or None)
    return {"template": _public(t) | {"can_edit": True}, "matched": sum(1 for f in fields if f["source"] != "text"), "audit_seq": seq}


def _fill_docx(path: Path, values: dict) -> bytes:
    from docx import Document
    doc = Document(str(path))
    for p in _docx_text_parts(doc):
        if "{{" not in p.text:
            continue
        text = PLACEHOLDER.sub(lambda m: str(values.get(m.group(1)) or "________"), p.text)
        runs = p.runs
        if runs:
            runs[0].text = text
            for r in runs[1:]:
                r.text = ""
        else:
            p.add_run(text)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _table_docx(t: dict, case_id: str, rows: list[dict], store_label: str) -> bytes:
    from docx import Document
    from docx.shared import Pt
    doc = Document()
    doc.styles["Normal"].font.size = Pt(11)
    sec = doc.sections[0]
    sec.header.paragraphs[0].text = MARK
    sec.footer.paragraphs[0].text = (store_label + " · " if store_label else "") + MARK
    doc.add_heading(t["name"], 0)
    if t.get("description"):
        doc.add_paragraph(t["description"])
    doc.add_paragraph(f"Case: {case_id}")
    tb = doc.add_table(rows=1, cols=2)
    tb.style = "Table Grid"
    tb.rows[0].cells[0].text, tb.rows[0].cells[1].text = "Field", "Value"
    for r in rows:
        c = tb.add_row().cells
        c[0].text, c[1].text = r["label"], str(r["value"] or "")
    doc.add_paragraph("")
    doc.add_paragraph("Signature of the officer: ____________________        Date: ____________")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def generate(user, tpl_id: str, case_id: str, overrides: dict | None = None) -> dict:
    """The custom form for one case as .docx. One audit entry: template, case, counts only - never any value."""
    t = _get(user, tpl_id)
    if not t:
        return {"error": "not found"}
    v = _values(user, t, case_id, overrides)
    if "fields" not in v:
        return v
    vals = {r["id"]: r["value"] for r in v["fields"]}
    path = _dir() / "templates" / t["docx"] if t.get("docx") else None
    layout = "station_template" if path and path.is_file() else "table"
    data = _fill_docx(path, vals) if layout == "station_template" else _table_docx(t, case_id, v["fields"], S._STORE.get("label", ""))
    c = v["counts"]
    seq = _log(user, "custom_form", f"{tpl_id}:{case_id}", "generate", {"form": t["name"], "layout": layout, **c,
               "edited": sum(1 for r in v["fields"] if (r["source"] or "").startswith("officer (edited"))},
               case_id=case_id, scope=[S.station_code_from_case_id(case_id)])
    return {"docx": data, "filename": f"{_slug(t['name'])}_{case_id}.docx", "layout": layout, "counts": c, "audit_seq": seq}
