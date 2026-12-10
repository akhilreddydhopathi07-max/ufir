"""P20: the six remaining Department forms, built exactly as the P16 forms are (src/forms/fields.py).

Only what the register holds is filled, each value with its source column. Never filled, whatever the source: caste, religion,
age or date of birth, Aadhaar, identification marks, phone numbers, a relative's name, and the narrative of how the detection
was made. u-FIR does not decide who is arrested or who gets a notice: the officer chooses the accused the form is for."""
from __future__ import annotations

import sqlite3

from .fields import BNSS_FROM, CRPC_NOTE, _date, _f, _one, _property_line, _src, accused_rows, load_case, sections_text, seizure_rows

TITLES = {"notice35": "Notice for appearance (s.35(3) BNSS)", "grounds47": "Information of grounds of arrest (s.47(1) BNSS)",
          "intimation48": "Intimation of arrest (s.48(1) BNSS)", "remand": "Remand report", "advice": "Letter of advice — forwarding material object to an expert",
          "casediary": "Case diary, part I"}
PER_ACCUSED = ("notice35", "grounds47", "intimation48", "remand")
NEEDS_ARREST = ("grounds47", "intimation48", "remand")          # offered only for an accused in the register's "arrested" column
NEEDS_TO_ARREST = ("notice35",)                                  # P20b: the notice only for an accused in the "to be arrested" column
DRAFT_MARK = "[draft, officer to complete]"                      # printed after every narrative sentence u-FIR puts register values into


def offered(form: str, status: str | None) -> bool:
    """May this per-accused form be made for an accused entry with this status ("Arrested" / "To be arrested")?"""
    if form in NEEDS_ARREST:
        return status == "Arrested"
    if form in NEEDS_TO_ARREST:
        return status == "To be arrested"
    return True
PER_CASE = ("advice", "casediary")
ALL = PER_CASE + PER_ACCUSED
ARREST_SECTIONS_NOTE = ("the form's heading cites s.23 Prohibition Act / s.59 Excise Act (how an arrest is to be made); both still refer to the CrPC — "
                        "for legal-cell review")


def _accused(case: dict, index: int | None) -> dict | None:
    rows = accused_rows(case)
    return next((r for r in rows if r["index"] == index), None) if index is not None else (rows[0] if rows else None)


def accused_options(con: sqlite3.Connection, case_id: str) -> list[dict]:
    """The accused entries of a case, as the register writes them: [{"index", "name", "arrested"}]."""
    case = load_case(con, case_id)
    return [{"index": r["index"], "name": r["name"], "arrested": r["status"] == "Arrested", "status": r["status"]} for r in accused_rows(case)] if case else []


def _address(a: dict) -> tuple[str | None, str | None]:
    if not (a.get("village") or a.get("mandal")):
        return None, None
    return f"{a.get('village')} (V), {a.get('mandal')} (M)", _src(a["fact"])


def _base(con, case_id):
    case = load_case(con, case_id)
    if not case:
        return None
    reg = case["reg"]
    sec, sec_src = sections_text(case)
    prop, p_src = _property_line(seizure_rows(case))
    pl = _one(case, "place")
    nat = _one(case, "offence_type")
    return {"case": case, "reg": reg, "offence": reg["nature"], "offence_src": _src(nat) if nat else _src(col="nature"), "sec": sec, "sec_src": sec_src, "prop": prop, "p_src": p_src, "place": pl and pl["value"].get("name"), "place_src": pl and _src(pl),
            "st": _one(case, "station"), "d": _one(case, "district"), "cr": _one(case, "cr_no"), "dt": _one(case, "date")}


def _form(form: str, case_id: str, fields: list, notes: list, accused_index: int | None = None) -> dict:
    oid = case_id if accused_index is None else f"{case_id}:A{accused_index}"
    return {"form": form, "title": TITLES[form], "object_id": oid, "case_id": case_id, "accused_index": accused_index, "fields": fields, "notes": notes}


def build_notice35(con: sqlite3.Connection, case_id: str, accused_index: int | None = None) -> dict | None:
    b = _base(con, case_id)
    a = b and _accused(b["case"], accused_index)
    if not a or not offered("notice35", a["status"]):
        return None
    reg, addr = b["reg"], _address(a)
    F = [_f("n.cr_no", "FIR / Cr. No.", reg["cr_no"], _src(b["cr"])), _f("n.date", "FIR date", _date(reg["date"]), _src(b["dt"])),
         _f("n.station", "Prohibition & Excise Station", reg["station"], _src(b["st"])), _f("n.issue_date", "Notice issued date"),
         _f("n.name", "Noticee — name (as written in the register)", a["name"], _src(a["fact"])), _f("n.relative", "Noticee — S/o", never=True),
         _f("n.age", "Noticee — age", never=True), _f("n.caste", "Noticee — caste", never=True), _f("n.occupation", "Noticee — occupation"),
         _f("n.address", "Noticee — R/o", *addr), _f("n.phone", "Noticee — phone / WhatsApp number", never=True), _f("n.email", "Noticee — e-mail ID"),
         _f("n.sections", "Sections — as charged by the officer", b["sec"], b["sec_src"]), _f("n.appear_time", "Time to appear"), _f("n.appear_date", "Date to appear")]
    return _form("notice35", case_id, F, [], a["index"])


def build_grounds47(con: sqlite3.Connection, case_id: str, accused_index: int | None = None) -> dict | None:
    b = _base(con, case_id)
    a = b and _accused(b["case"], accused_index)
    if not a or a["status"] != "Arrested":
        return None
    reg, addr = b["reg"], _address(a)
    F = [_f("g.station", "Prohibition & Excise Station", reg["station"], _src(b["st"])), _f("g.district", "District", reg["district"], _src(b["d"])), _f("g.date", "Date of this information"),
         _f("g.name", "Arrestee — name (as written in the register)", a["name"], _src(a["fact"])), _f("g.relative", "Arrestee — S/o", never=True),
         _f("g.age", "Arrestee — age", never=True), _f("g.occupation", "Arrestee — occupation"), _f("g.address", "Arrestee — R/o", *addr),
         _f("g.offence_date", "Date of the offence", _date(reg["date"]), _src(b["dt"])),
         _f("g.narrative", "How the detection was made (time, officer, place, manner) — the officer writes this", never=True),
         _f("g.offence", "Offence — the register's offence type", b["offence"], b["offence_src"]),
         _f("g.property", "Contraband — as itemised in the register", b["prop"], b["p_src"]), _f("g.sections", "Sections — as charged by the officer", b["sec"], b["sec_src"])]
    return _form("grounds47", case_id, F, [ARREST_SECTIONS_NOTE], a["index"])


def build_intimation48(con: sqlite3.Connection, case_id: str, accused_index: int | None = None) -> dict | None:
    b = _base(con, case_id)
    a = b and _accused(b["case"], accused_index)
    if not a or a["status"] != "Arrested":
        return None
    reg, addr = b["reg"], _address(a)
    F = [_f("i.place_issue", "Place of issue"), _f("i.date", "Date of this intimation"),
         _f("i.rel_name", "Person intimated — name", never=True), _f("i.rel_relative", "Person intimated — S/o", never=True), _f("i.rel_age", "Person intimated — age", never=True),
         _f("i.rel_caste", "Person intimated — caste", never=True), _f("i.rel_occupation", "Person intimated — occupation"), _f("i.rel_address", "Person intimated — R/o"),
         _f("i.name", "Arrested person — name (as written in the register)", a["name"], _src(a["fact"])), _f("i.relative", "Arrested person — S/o", never=True),
         _f("i.age", "Arrested person — age", never=True), _f("i.caste", "Arrested person — caste", never=True), _f("i.occupation", "Arrested person — occupation"),
         _f("i.address", "Arrested person — R/o", *addr), _f("i.arrest_date", "Date of arrest"), _f("i.arrest_time", "Time of arrest"), _f("i.arrest_place", "Place of arrest"),
         _f("i.offence", "Offence — the register's offence type", b["offence"], b["offence_src"]),
         _f("i.property", "Contraband — as itemised in the register", b["prop"], b["p_src"]), _f("i.sections", "Sections — as charged by the officer", b["sec"], b["sec_src"]),
         _f("i.relationship", "Relationship of the person intimated to the arrested person"), _f("i.phone", "Phone number called", never=True),
         _f("i.station", "Prohibition & Excise Station", reg["station"], _src(b["st"])), _f("i.district", "District", reg["district"], _src(b["d"]))]
    return _form("intimation48", case_id, F, [], a["index"])


def build_remand(con: sqlite3.Connection, case_id: str, accused_index: int | None = None) -> dict | None:
    b = _base(con, case_id)
    a = b and _accused(b["case"], accused_index)
    if not a or a["status"] != "Arrested":
        return None
    reg, addr = b["reg"], _address(a)
    F = [_f("r.court_place", "Court — place"), _f("r.cr_no", "Crime No.", reg["cr_no"], _src(b["cr"])), _f("r.date", "Date", _date(reg["date"]), _src(b["dt"])),
         _f("r.complainant", "Complainant"), _f("r.name", "Accused — name (as written in the register)", a["name"], _src(a["fact"])),
         _f("r.relative", "Accused — S/o", never=True), _f("r.age", "Accused — age", never=True), _f("r.caste", "Accused — caste", never=True),
         _f("r.address", "Accused — R/o", *addr), _f("r.sections", "Sections — as charged by the officer", b["sec"], b["sec_src"]),
         _f("r.station", "Prohibition & Excise Station", reg["station"], _src(b["st"])), _f("r.place", "Scene of offence", b["place"], b["place_src"]),
         _f("r.property", "Contraband — as itemised in the register", b["prop"], b["p_src"]), _f("r.time", "Time of detection"),
         _f("r.narrative", "How the detection, seizure and sampling were made — the officer writes this", never=True),
         _f("r.history", "Previous history of the accused"), _f("r.medical", "Medical examination"), _f("r.days", "Days of judicial remand sought"),
         _f("r.punishment", "Imprisonment and fine for the offence")]
    notes = [CRPC_NOTE] if reg["date"] >= BNSS_FROM else []
    return _form("remand", case_id, F, notes, a["index"])


def build_advice(con: sqlite3.Connection, case_id: str, accused_index: int | None = None) -> dict | None:
    b = _base(con, case_id)
    if not b:
        return None
    reg = b["reg"]
    F = [_f("a.station", "Station name", reg["station"], _src(b["st"])), _f("a.cr_no", "Cr. No.", reg["cr_no"], _src(b["cr"])),
         _f("a.sections", "Section of law under which the case was charged", b["sec"], b["sec_src"]), _f("a.affected", "Name of the person (or) animal affected"),
         _f("a.deaths", "Number of deaths, if any"), _f("a.history", "Brief history of the case — the officer writes this", never=True), _f("a.samples", "Samples taken (quantity and kind)"),
         _f("a.articles", "List of articles forwarded for examination"), _f("a.examination", "Exact nature of examination required"),
         _f("a.returned", "Whether any article is to be returned after examination"), _f("a.messenger", "Mode of packing; through whom and how the parcel is sent"),
         _f("a.seal", "Sample seal used"), _f("a.date", "Date")]
    return _form("advice", case_id, F, [])


def build_casediary(con: sqlite3.Connection, case_id: str, accused_index: int | None = None) -> dict | None:
    b = _base(con, case_id)
    if not b:
        return None
    reg = b["reg"]
    rows = accused_rows(b["case"])
    acc = "; ".join(f"A-{r['index']} {r['name']}, R/o {r['village']} (V), {r['mandal']} (M)" for r in rows) or None
    a_src = ("register columns “Name & Address of the Persons - Arrested / To be arrested” · facts " + ", ".join(r["fact"]["fact_id"] for r in rows)) if rows else None
    F = [_f("c.station", "Prohibition & Excise Station", reg["station"], _src(b["st"])), _f("c.district", "District", reg["district"], _src(b["d"])),
         _f("c.cr_no", "Cr. No.", reg["cr_no"], _src(b["cr"])), _f("c.date", "Date", _date(reg["date"]), _src(b["dt"])), _f("c.time", "Time"),
         _f("c.place", "Place of offence", b["place"], b["place_src"]), _f("c.sections", "Under section — as charged by the officer", b["sec"], b["sec_src"]),
         _f("c.complainant", "Complainant"), _f("c.accused", "Accused", acc, a_src), _f("c.property", "Property seized — as itemised in the register", b["prop"], b["p_src"]),
         _f("c.sample", "Sample taken from the property"), _f("c.witnesses", "Names of witnesses"), _f("c.cd_date", "C.D. dated"),
         _f("c.brief", "Brief facts of the case — the officer writes this", never=True), _f("c.court", "Court before which the accused is produced")]
    return _form("casediary", case_id, F, [])


BUILDERS = {"notice35": build_notice35, "grounds47": build_grounds47, "intimation48": build_intimation48, "remand": build_remand, "advice": build_advice,
            "casediary": build_casediary}
