"""P16: the values for the Department's own forms, taken only from the test register.

Rules (from the P16 brief), enforced here and checked in tests/test_forms.py:
  1. A value is filled only from a register column or a stored fact, and carries that source. Anything else stays BLANK and is
     printed as "[to be filled by officer]". Nothing is invented.
  2. Caste, religion, Aadhaar, date of birth, passport and identification marks are NEVER filled (status "never").
  3. Sections are the ones the officer charged (the register's "Section of law", normalised) - never u-FIR's suggestions.
  4. Values come from the masked store, so pseudonyms and masking (place detail, phone and vehicle numbers) carry over.

Every builder returns {"form", "title", "object_id", "fields": [field, ...], "notes": [...]}; a field is
  {"key", "label", "value", "source", "status": "filled" | "blank" | "never"}.
Table cells are fields too (key "7.accused[1].name"), so one flat list drives the preview, the .docx filler and the counts.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sqlite3

PLACEHOLDER = "[to be filled by officer]"
NEVER_PLACEHOLDER = "[sensitive — officer to fill]"
SENSITIVE = ("caste", "religion", "aadhaar", "aadhar", "birth", "passport", "identification mark", "identifying mark")
IDL = "Illicitly Distilled - Liquor"
ACT_OF = {"PA": "A.P. Prohibition Act, 1995", "EA": "A.P. Excise Act, 1968", "NDPS": "NDPS Act, 1985",
          "ADV": "A.P. Intoxicating Liquors (Prohibition of Advertisements) Act, 1978"}
COL = {"station_district": "Name of the Proh. & Excise Station, District", "crime_no_date": "Crime No, Date & Time", "place": "Place of Offence",
       "nature": "Nature of the Crime", "section": "Section of Law", "detected_by": "Detected by", "arrested": "Name & Address of the Persons - Arrested",
       "to_arrest": "Name & Address of the Persons - To be arrested", "itemised": "Contraband seized - Itemized seizures", "vehicles": "No.of vehicles",
       "lat": "Latitude", "lon": "Longitude"}
FORM_TITLES = {"fir": "First Information Report (under section 173 BNSS)", "chargesheet": "Charge sheet",
               "destruction": "I.D. liquor destruction proposal", "vehicle": "Vehicle confiscation proposal"}


def is_sensitive(label: str) -> bool:
    low = label.lower()
    return any(s in low for s in SENSITIVE) or "d.o.b" in low or "uid" in low.split()


def _f(key: str, label: str, value=None, source: str | None = None, never: bool = False) -> dict:
    """One form field. A value without a source is refused: it would be an unsourced (invented) value."""
    if never or is_sensitive(label):
        return {"key": key, "label": label, "value": None, "source": None, "status": "never"}
    if value in (None, "", [], {}):
        return {"key": key, "label": label, "value": None, "source": None, "status": "blank"}
    if not source:
        raise ValueError(f"field {key}: a filled value needs a source")
    return {"key": key, "label": label, "value": str(value), "source": source, "status": "filled"}


def _src(fact: dict | None = None, col: str | None = None) -> str:
    col = col or (fact["rule"].split(":", 1)[1] if fact else None)
    name = COL.get(col, col)
    return f"register column “{name}”" + (f" · fact {fact['fact_id']}" if fact else "")


def _date(iso: str) -> str:
    return dt.date.fromisoformat(iso[:10]).strftime("%d-%m-%Y")


def load_case(con: sqlite3.Connection, case_id: str) -> dict | None:
    cur = con.execute("SELECT case_id, station_code, station, district, cr_no, date, nature, litres, kgs, vehicles, charge_pattern, split "
                      "FROM register_cases WHERE case_id=?", (case_id,))
    row = cur.fetchone()
    if not row:
        return None
    reg = dict(zip([d[0] for d in cur.description], row))
    facts: dict[str, list] = {}
    for fid, field, vj, nj, rule in con.execute("SELECT fact_id, field, value_json, normalized_json, rule FROM facts WHERE case_id=? ORDER BY fact_id", (case_id,)):
        facts.setdefault(field, []).append({"fact_id": fid, "value": json.loads(vj or "{}"), "normalized": json.loads(nj or "{}"), "rule": rule or "register:?"})
    det = None
    r = con.execute("SELECT text FROM documents WHERE case_id=? AND file='register_text.txt'", (case_id,)).fetchone()
    if r:
        m = re.search(r"^Detected by: (.*)$", r[0], re.M)
        det = (m.group(1).strip() or None) if m else None
    return {"reg": reg, "facts": facts, "detected_by": det}


def charged_sections(case: dict) -> list[dict]:
    """The sections the officer charged, one entry per alternative in the register cell: {"act", "sections", "source"}.
    Built from the normalised charge pattern and the register's section facts only - legal_suggestions is never read."""
    sec = case["facts"].get("section", [])
    rules = case["facts"].get("rule_citation", [])
    out = []
    for part in (case["reg"]["charge_pattern"] or "").split(" · "):
        part = part.strip()
        if not part or part.startswith("+"):
            continue
        short, _, rest = part.partition(" ")
        act = ACT_OF.get(short)
        if not act:
            continue
        ids = [f["fact_id"] for f in sec if f["normalized"].get("act") == act]
        out.append({"act": act, "sections": rest, "source": _src(col="section") + (" · facts " + ", ".join(ids) if ids else "")})
    for f in rules:                                                 # rules and orders: exactly as the register writes them
        out.append({"act": "Rules / orders (as written in the register)", "sections": f["value"]["raw"], "source": _src(f)})
    return out


def sections_text(case: dict) -> tuple[str | None, str | None]:
    cs = charged_sections(case)
    if not cs:
        return None, None
    parts = [(f"{c['sections']} of the {c['act']}" if not c["act"].startswith("Rules") else c["sections"]) for c in cs]
    return "; ".join(parts), _src(col="section")


def accused_rows(case: dict) -> list[dict]:
    rows = []
    for f in case["facts"].get("person", []):
        v = f["value"]
        if v.get("role") != "accused":
            continue
        rows.append({"index": v.get("accused_index"), "name": v.get("name_as_written"), "village": v.get("village"), "mandal": v.get("mandal"),
                     "status": {"arrested": "Arrested", "to_be_arrested": "To be arrested"}.get(v.get("arrest_status"), None), "fact": f})
    return sorted(rows, key=lambda r: (r["status"] != "Arrested", r["index"] or 0))


def seizure_rows(case: dict) -> list[dict]:
    return [{"item": f["value"].get("register_item") or f["value"].get("item"), "quantity": f["value"].get("quantity_as_written"),
             "litres": f["normalized"].get("litres"), "fact": f} for f in case["facts"].get("seizure", [])]


def _one(case: dict, field: str) -> dict | None:
    v = case["facts"].get(field) or []
    return v[0] if v else None


def _contents_draft(case: dict, acc: list, seiz: list, sec_text: str | None) -> str:
    """Item 12: a short factual paragraph from register fields only. Marked as a draft for the officer to complete."""
    reg = case["reg"]
    place = (_one(case, "place") or {}).get("value", {}).get("name")
    s = [f"On {_date(reg['date'])}, " + (f"{case['detected_by']} detected" if case["detected_by"] else "the following was detected:")
         + f" a case of {reg['nature']}" + (f" at {place}" if place else "") + "."]
    if seiz:
        s.append("Seized: " + "; ".join(f"{r['item']} — {r['quantity']}" for r in seiz) + ".")
    if reg["vehicles"]:
        s.append(f"Vehicles seized: {reg['vehicles']}.")
    for r in acc:
        s.append(f"A-{r['index']} {r['name']}, R/o {r['village']} (V), {r['mandal']} (M) — {r['status'].lower()}.")
    s.append(f"Registered as Cr.No. {reg['cr_no']}" + (f" u/s {sec_text}" if sec_text else "") + ".")
    return "[draft — officer to complete] " + " ".join(s)


ACCUSED_SLOTS = 2          # the Department's FIR has two accused blocks; further accused go on the continuation sheet


def _accused_block(i: int, r: dict | None, full: bool) -> list[dict]:
    """One accused in the Department's layout. Only the pseudonym, village, mandal and arrest status exist in the register;
    caste, religion, date of birth and identification marks are never filled; the rest is for the officer."""
    k, lab = f"7.accused[{i}]", f"7. Accused {i} — "
    src = r and _src(r["fact"])
    F = [_f(f"{k}.sno", lab + "S.No", r and (f"A-{r['index']}" + (f" ({r['status'].lower()})" if r["status"] else "")), src),
         _f(f"{k}.name", lab + "name", r and r["name"], src)]
    if full:
        F += [_f(f"{k}.alias", lab + "aliases"), _f(f"{k}.guardian", lab + "guardian name"), _f(f"{k}.gender", lab + "gender"),
              _f(f"{k}.dob", lab + "date of birth", never=True), _f(f"{k}.age", lab + "age"), _f(f"{k}.nationality", lab + "nationality"),
              _f(f"{k}.religion", lab + "religion", never=True), _f(f"{k}.caste", lab + "caste", never=True), _f(f"{k}.qualification", lab + "qualification"),
              _f(f"{k}.occupation", lab + "occupation"), _f(f"{k}.idmarks", lab + "identification marks", never=True),
              _f(f"{k}.door", lab + "door / flat no. (withheld in the test data)"), _f(f"{k}.street", lab + "street name (withheld in the test data)"),
              _f(f"{k}.location", lab + "location")]
    F += [_f(f"{k}.village", lab + "village", r and r["village"], src), _f(f"{k}.mandal", lab + "mandal", r and r["mandal"], src)]
    if full:
        F += [_f(f"{k}.district", lab + "district"), _f(f"{k}.state", lab + "state"), _f(f"{k}.pin", lab + "PIN code"), _f(f"{k}.phone_off", lab + "phone (office)"),
              _f(f"{k}.phone_res", lab + "phone (residence)"), _f(f"{k}.mobile", lab + "mobile"), _f(f"{k}.email", lab + "e-mail")]
    return F


def build_fir(con: sqlite3.Connection, case_id: str) -> dict | None:
    """The Department's FIR under s.173 BNSS, in its own item order (see data/forms/maps/fir.json for where each value goes)."""
    case = load_case(con, case_id)
    if not case:
        return None
    reg = case["reg"]
    d, st, cr, dtf, pl = (_one(case, k) for k in ("district", "station", "cr_no", "date", "place"))
    day = dt.date.fromisoformat(reg["date"][:10])
    sec_text, sec_src = sections_text(case)
    acc, seiz = accused_rows(case), seizure_rows(case)
    vc = _one(case, "vehicle_count")
    F = [_f("1.district", "1. District", reg["district"], _src(d)), _f("1.ps", "1. P&E Station", reg["station"], _src(st)),
         _f("1.fir_no", "1. FIR No. & Year", reg["cr_no"], _src(cr)), _f("1.date", "1. Date", _date(reg["date"]), _src(dtf)), _f("1.time", "1. Time"),
         _f("2.acts_sections", "2. Acts & Sections (as charged by the officer)", sec_text, sec_src),
         _f("3.day", "3(a). Occurrence of offence — Day", day.strftime("%A"), _src(dtf) + " (weekday of the register date)"),
         _f("3.date_from", "3(a). Date & Time from", _date(reg["date"]), _src(dtf) + " (the register holds one date; officer to confirm)"),
         _f("3.date_to", "3(a). Date & Time to"), _f("3.info_received", "3(b). Information received at P&E Station — date & time"),
         _f("3.gd", "3(c). GD Entry Ref. No."), _f("3.gd_time", "3(c). GD entry — date & time"),
         _f("4.type", "4. Type of information"),
         _f("5.direction", "5(a). Direction and distance from P&E Station"),
         _f("5.place", "5(b). Place of occurrence — address", pl and pl["value"].get("name"), pl and _src(pl)),
         _f("5.outside", "5(c). If outside the limit of this Station — P&E Station name"), _f("5.outside_district", "5(c). If outside the limit — district"),
         _f("6.name", "6(a). Complainant / informant / detecting officer — name"), _f("6.guardian", "6(b). Guardian name"),
         _f("6.dob", "6(c). Date of birth", never=True), _f("6.nationality", "6(d). Nationality"), _f("6.passport", "6(e). Passport no., date and place of issue", never=True),
         _f("6.gender", "6. Gender"), _f("6.religion", "6. Religion", never=True),
         _f("6.unit", "6(f). Occupation — detecting officer / unit", case["detected_by"], _src(col="detected_by")),
         _f("6.address", "6(g). Address"), _f("6.jurisdiction", "6. Jurisdiction"), _f("6.mobile", "6. Mobile no.")]
    for i in range(1, max(len(acc), 1) + 1):
        F += _accused_block(i, acc[i - 1] if i <= len(acc) else None, full=i <= ACCUSED_SLOTS)
    F.append(_f("8.delay", "8. Reasons for delay in reporting, if any"))
    F.append(_f("9.properties", "9. Particulars of properties involved", "; ".join(f"{n}) {r['item']} — {r['quantity']}" for n, r in enumerate(seiz, 1)) or None,
                seiz and ("register column “Contraband seized - Itemized seizures” · facts " + ", ".join(r["fact"]["fact_id"] for r in seiz))))
    F.append(_f("9.vehicles", "9. Vehicles seized (number; type and registration number are masked in the test data)",
                f"Vehicles seized: {reg['vehicles']}" if reg["vehicles"] else None, _src(vc, "vehicles")))
    F += [_f("10.value", "10. Total value of the properties involved"), _f("10.value_liquor", "10. Value — from liquor / substances"),
          _f("10.value_vehicles", "10. Value — from vehicles"), _f("11.inquest", "11. Inquest report / U.D. case no., if any"),
          _f("12.contents", "12. First information contents", _contents_draft(case, acc, seiz, sec_text),
             "built from register columns: " + ", ".join(f"“{COL[c]}”" for c in ("crime_no_date", "detected_by", "nature", "place", "itemised", "vehicles", "arrested", "to_arrest", "section"))),
          _f("15.dispatch", "15. Date and time of dispatch to the court")]
    return {"form": "fir", "title": FORM_TITLES["fir"], "object_id": case_id, "case_id": case_id, "fields": F, "notes": []}


def build_destruction(con: sqlite3.Connection, station_code: str, start: str, end: str) -> dict:
    """I.D. liquor destruction proposal for one station and period: covering letter values + the statement rows.
    Only Illicitly Distilled Liquor cases; litres are the I.D. liquor item of each case; the total is the sum of the rows."""
    rows = []
    cur = con.execute("SELECT case_id FROM register_cases WHERE station_code=? AND nature=? AND date>=? AND date<=? ORDER BY date, case_id",
                      (station_code, IDL, start, end))
    for (cid,) in cur.fetchall():
        case = load_case(con, cid)
        idl = [r for r in seizure_rows(case) if r["item"] == IDL and r["litres"] is not None]
        if not idl:
            continue
        sec_text, _ = sections_text(case)
        rows.append({"case": case, "litres": round(sum(r["litres"] for r in idl), 3), "facts": [r["fact"] for r in idl], "sections": sec_text})
    F = []
    st = con.execute("SELECT station, district FROM register_cases WHERE station_code=? LIMIT 1", (station_code,)).fetchone()
    agg = "computed from the statement rows below"
    F += [_f("letter.district", "District", st and st[1], _src(col="station_district")), _f("letter.station", "Prohibition & Excise Station", st and st[0], _src(col="station_district")),
          _f("letter.period_from", "Period — from", _date(start), "period chosen on screen"), _f("letter.period_to", "Period — to", _date(end), "period chosen on screen"),
          _f("letter.n_cases", "Number of I.D. liquor cases", len(rows) if rows else None, agg),
          _f("letter.total_litres", "Total I.D. liquor seized (litres)", f"{sum(r['litres'] for r in rows):.3f}" if rows else None, agg),
          _f("letter.ref", "Reference (Ref:)"), _f("letter.to", "Deputy Commissioner, Prohibition & Excise — place"),
          _f("letter.dpeo", "Copy to the DPEO — place")]
    for i, r in enumerate(rows, 1):
        reg = r["case"]["reg"]
        fsrc = "register columns “Contraband seized - Itemized seizures” · facts " + ", ".join(f["fact_id"] for f in r["facts"])
        F += [_f(f"row[{i}].sl", f"Row {i} — Sl.No.", i, "row order (by date)"),
              _f(f"row[{i}].cr_no_date", f"Row {i} — Cr.No. & date", f"{reg['cr_no']}, dt. {_date(reg['date'])}", _src(_one(r["case"], "cr_no"))),
              _f(f"row[{i}].section", f"Row {i} — Section of law", r["sections"], _src(col="section")),
              _f(f"row[{i}].litres", f"Row {i} — Quantity of seized I.D. liquor in litres", f"{r['litres']:.3f}", fsrc),
              _f(f"row[{i}].samples", f"Row {i} — Samples drawn"), _f(f"row[{i}].remaining", f"Row {i} — Remaining quantity for destruction")]
    F.append(_f("total.litres", "Total (litres)", f"{sum(r['litres'] for r in rows):.3f}" if rows else None, agg))
    F += [_f("total.samples", "Total — samples drawn"), _f("total.remaining", "Total — remaining I.D. liquor")]
    return {"form": "destruction", "title": FORM_TITLES["destruction"], "object_id": f"{station_code}:{start}:{end}", "station_code": station_code,
            "start": start, "end": end, "n_rows": len(rows), "case_ids": [r["case"]["reg"]["case_id"] for r in rows], "fields": F, "notes": []}


CRPC_NOTE = "template cites CrPC; BNSS in force from 1 July 2024 — for legal-cell review"
BNSS_FROM = "2024-07-01"


def _accused_line(acc: list) -> tuple[str | None, str | None]:
    if not acc:
        return None, None
    return ("; ".join(f"A-{r['index']} {r['name']}, R/o {r['village']} (V), {r['mandal']} (M)" for r in acc),
            "register columns “Name & Address of the Persons - Arrested / To be arrested” · facts " + ", ".join(r["fact"]["fact_id"] for r in acc))


def _property_line(seiz: list) -> tuple[str | None, str | None]:
    if not seiz:
        return None, None
    return ("; ".join(f"{r['quantity']} of {r['item']}" for r in seiz),
            "register column “Contraband seized - Itemized seizures” · facts " + ", ".join(r["fact"]["fact_id"] for r in seiz))


def build_chargesheet(con: sqlite3.Connection, case_id: str) -> dict | None:
    """The Department's charge sheet: header, Cr.No., station, sections charged, place, accused, quantity and liquor type.
    Court, C.C. no., witnesses, chemical examination and destruction details are not in the register and stay blank."""
    case = load_case(con, case_id)
    if not case:
        return None
    reg = case["reg"]
    st, cr, pl = (_one(case, k) for k in ("station", "cr_no", "place"))
    sec_text, sec_src = sections_text(case)
    acc, a_src = _accused_line(accused_rows(case))
    prop, p_src = _property_line(seizure_rows(case))
    F = [_f("cs.court_place", "Court — place"), _f("cs.cc_no", "C.C. No."), _f("cs.cr_no", "Cr. No.", reg["cr_no"], _src(cr)),
         _f("cs.station", "Prohibition & Excise Station", reg["station"], _src(st)),
         _f("cs.sections", "Sections charged (U/s) — as charged by the officer", sec_text, sec_src),
         _f("cs.accused", "Accused", acc, a_src), _f("cs.place", "Place of offence", pl and pl["value"].get("name"), pl and _src(pl)),
         _f("cs.property", "Quantity and type of liquor / contraband", prop, p_src),
         _f("cs.liable", "Liable for punishment u/s", sec_text, sec_src),
         _f("cs.examiner", "Chemical examination — examiner, sample no., result, C.E. no. and date"),
         _f("cs.destruction", "Destruction — Deputy Commissioner, date, order no. and date"),
         _f("cs.material", "Material objects — sample bottle and examiner")]
    F += [_f(f"cs.witness[{i}]", f"Witness {i} (L.W.{i}) — name and designation") for i in range(1, 5)]
    notes = [CRPC_NOTE] if reg["date"] >= BNSS_FROM else []
    return {"form": "chargesheet", "title": FORM_TITLES["chargesheet"], "object_id": case_id, "case_id": case_id, "fields": F, "notes": notes}


def build_vehicle(con: sqlite3.Connection, case_id: str) -> dict | None:
    """Vehicle confiscation proposal and report items 1-10, only for a case with at least one vehicle. The register holds the
    number of vehicles; type, colour and registration number are not in it (and vehicle numbers are masked), so they stay blank."""
    case = load_case(con, case_id)
    if not case or not (case["reg"]["vehicles"] or 0) > 0:
        return None
    reg = case["reg"]
    d, st, cr, dtf = (_one(case, k) for k in ("district", "station", "cr_no", "date"))
    vc = _one(case, "vehicle_count")
    sec_text, sec_src = sections_text(case)
    racc, rseiz = accused_rows(case), seizure_rows(case)
    acc, a_src = _accused_line(racc)
    prop, p_src = _property_line(rseiz)
    F = [_f("v.district", "District", reg["district"], _src(d)), _f("v.conf_section", "Section under which confiscation is proposed"),
         _f("v.station", "Prohibition & Excise Station", reg["station"], _src(st)), _f("v.accused", "Accused", acc, a_src),
         _f("v.cr_no", "1. Reference no. (Cr. No.)", reg["cr_no"], _src(cr)), _f("v.sections", "1. Section of law — as charged by the officer", sec_text, sec_src),
         _f("v.date", "2. Date of detection of the case", _date(reg["date"]), _src(dtf)), _f("v.time", "2. Time of detection"),
         _f("v.submitted", "3. Date of submission of report"),
         _f("v.detected_by", "4. Details of the detecting officer", case["detected_by"], _src(col="detected_by")), _f("v.io", "4. Investigation officer"),
         _f("v.property", "6. Property seized", prop, p_src), _f("v.value", "6. Approximate value"),
         _f("v.n_vehicles", "6. Vehicles seized — number", reg["vehicles"], _src(vc, "vehicles")),
         _f("v.vehicle_details", "6. Vehicle — type, colour and registration number"),
         _f("v.kept", "7. Whether the seized property is kept in the contraband room"), _f("v.records", "8. Records / documents seized"),
         _f("v.witness", "9. Name and address of the witness"),
         _f("v.brief", "10. Brief facts of the case", _contents_draft(case, racc, rseiz, sec_text),
            "built from register columns: " + ", ".join(f"“{COL[c]}”" for c in ("crime_no_date", "detected_by", "nature", "place", "itemised", "vehicles", "arrested", "to_arrest", "section")))]
    return {"form": "vehicle", "title": FORM_TITLES["vehicle"], "object_id": case_id, "case_id": case_id, "fields": F, "notes": []}


def counts(form: dict) -> dict:
    c = {"fields": len(form["fields"]), "filled": 0, "blank": 0, "never": 0}
    for f in form["fields"]:
        c[f["status"]] += 1
    return c


def printable(f: dict) -> str:
    return f["value"] if f["status"] == "filled" else (NEVER_PLACEHOLDER if f["status"] == "never" else PLACEHOLDER)
