"""P16: the Department's forms, pre-filled from the register.

Runs on a small INVENTED workbook built in a temp folder - no Department data and none of the Department's form files are used.
The in-place tests at the end run only on a machine that has the Department's blank forms; elsewhere they are skipped."""
import io
import json
import re
import sqlite3

import pytest

openpyxl = pytest.importorskip("openpyxl")
pytest.importorskip("docx")

from src.forms import docx_fill as DF
from src.forms import fields as FF

HEAD3 = ["S.No", "Station, District", "Crime No, Date", "Place", "Nature", "Section", "Detected by", "Persons", None, "Contraband", None, "Volume", None, None,
         "Vehicles", "Lat & Long", None]
PA_7B8B = "u/s 7-B r/w 8-B of AP Prohibition Act, 1995"
EA_34 = "u/s 34(a) r/w 34(1)(i) of AP Excise Act, 1968"
IDL, WASH, DPL = "Illicitly Distilled - Liquor", "Fermented Jaggery Wash", "Duty Paid - Liquor"


def _rows():
    rows = []

    def add(station, district, year, month, day, nature, section, accused="", to_arrest="", place=None, desc="seized", litres=5.0, veh=0, items=None):
        n = len(rows) + 1
        rows.append([n, f"{station}\n{district} District", f"{1000 + n}/{year}\n{day:02d}-{month:02d}-{year}", place or "-, -, -, Sampleveedhi, Samplemandal",
                     nature, section, f"SHO, {station}", accused, to_arrest, desc, items or f"{nature} : {litres:.3f} Lts", litres, 0, 0, veh, 16.71 + n * 0.01, 81.10])
    A = lambda i, v="Sampleveedhi": f"A-1 -  Test Accused-{i}, R/o {v} (V), Samplemandal (M).\n\n"  # noqa: E731
    for k in range(4):                                             # ELURU, Sep 2026: four I.D. liquor cases of 5, 6, 7, 8 litres
        add("ELURU", "Eluru", 2026, 9, 3 + k, IDL, PA_7B8B, accused=A(900 + k), litres=5.0 + k)
    add("ELURU", "Eluru", 2026, 9, 20, WASH, PA_7B8B, to_arrest="Un-Known", litres=200.0)                 # not I.D. liquor: never in the proposal
    add("ELURU", "Eluru", 2026, 11, 2, IDL, PA_7B8B, accused=A(950), litres=50.0)                         # outside the period
    add("ELURU", "Eluru", 2026, 9, 25, IDL, PA_7B8B, accused=A(960), litres=10.0, veh=1,                   # a vehicle, and personal details in the free text
        place="1-23, At the house of Ravi Kumar, S/o Somaiah, Otherpalli, Othermandal",
        desc="10 ltrs in white cans on motor cycle bearing No. AP 07 BX 4521, cell 9876543210")
    add("NUZVID", "Eluru", 2026, 9, 5, IDL, PA_7B8B, accused=A(4, "Village1"), litres=99.0)                # another station
    add("KOVVURU", "East Godavari", 2026, 4, 6, DPL, EA_34, to_arrest="Un-Known", litres=2.16)
    return rows


@pytest.fixture(scope="module")
def store(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("forms")
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["TEST DATA (invented for unit tests)"]); ws.append([None]); ws.append(HEAD3); ws.append([None] * 17)
    rows = _rows()
    for r in rows:
        ws.append(r)
    ws.append(["\xa0"] * 6 + ["Total:-"] + ["\xa0"] * 4 + [str(sum(r[11] for r in rows)), "0", "0", "1", "\xa0", "\xa0"])
    xlsx = tmp / "register.xlsx"
    wb.save(xlsx)
    from src.ingest import jurisdiction as J
    from src.register import build as B
    import src.service as S
    old = J.TESTDATA_JURISDICTIONS
    J.TESTDATA_JURISDICTIONS = tmp / "jurisdictions_testdata.json"
    db = tmp / "ufir_register.db"
    B.run(xlsx, db, B.STEPS)
    S.configure(db)
    con = sqlite3.connect(db)
    ids = {r[0]: r[1] for r in con.execute("SELECT s_no, case_id FROM register_cases")}
    con.close()
    yield {"db": db, "S": S, "ids": ids, "si": S.make_user("SI", "ELR"), "hq": S.make_user("HQ")}
    J.TESTDATA_JURISDICTIONS = old
    from src.extract.store import DB_PATH
    S.configure(DB_PATH)


def _con(store):
    return sqlite3.connect(store["db"])


def _all_forms(store):
    con = _con(store)
    out = [FF.build_fir(con, cid) for cid in store["ids"].values()] + [FF.build_destruction(con, "ELR", "2026-09-01", "2026-09-30")]
    for b in ("build_chargesheet", "build_vehicle"):
        if hasattr(FF, b):
            out += [f for f in (getattr(FF, b)(con, cid) for cid in store["ids"].values()) if f]
    con.close()
    return out


def test_every_filled_field_has_a_source_and_blanks_have_no_value(store):
    for form in _all_forms(store):
        for f in form["fields"]:
            if f["status"] == "filled":
                assert f["value"] and f["source"], (form["form"], f["key"])
            else:
                assert f["value"] is None and f["source"] is None, (form["form"], f["key"])
    with pytest.raises(ValueError):
        FF._f("x", "Some label", "a value with no source")


def test_sensitive_fields_are_never_filled(store):
    for label in ("Caste", "Religion", "Aadhaar No.", "Date of birth", "Date / year of birth", "Passport No.", "Identification marks"):
        f = FF._f("x", label, "a value that seemed available", "some source")
        assert f["status"] == "never" and f["value"] is None
    fir = FF.build_fir(_con(store), store["ids"][1])
    never = [f for f in fir["fields"] if f["status"] == "never"]
    assert {f["key"] for f in never} >= {"6.dob", "6.passport", "6.religion", "7.accused[1].caste", "7.accused[1].religion", "7.accused[1].dob", "7.accused[1].idmarks"}
    text = DF.docx_text(DF.render_rebuilt(fir))
    assert text.count(FF.NEVER_PLACEHOLDER) == len(never)


def test_sections_are_the_charged_ones_never_the_suggestions(store):
    con = _con(store)
    cid = store["ids"][1]
    charged = con.execute("SELECT charge_pattern FROM register_cases WHERE case_id=?", (cid,)).fetchone()[0]
    suggested = {r[0] for r in con.execute("SELECT section FROM legal_suggestions WHERE case_id=?", (cid,))}
    fir = {f["key"]: f for f in FF.build_fir(con, cid)["fields"]}
    assert charged == "PA 7B r/w 8B" and len(suggested) > 2                  # the engine suggests more than the officer charged
    assert fir["2.acts_sections"]["value"] == "7B r/w 8B of the A.P. Prohibition Act, 1995"
    on_form = " ".join(f["value"] for f in fir.values() if f["status"] == "filled")
    for s in suggested - {"7B", "8B"}:
        assert not re.search(rf"\b{re.escape(s)}\b", on_form.replace("7B r/w 8B", "")), s
    import inspect
    assert "legal_suggestions" not in inspect.getsource(FF).replace("legal_suggestions is never read", "")


def test_fir_holds_only_register_values_and_masking_holds(store):
    con = _con(store)
    cid = store["ids"][7]                                                    # the row with a name, a phone and a vehicle number in its free text
    fir = FF.build_fir(con, cid)
    k = {f["key"]: f for f in fir["fields"]}
    assert k["1.ps"]["value"] == "Eluru" and k["1.fir_no"]["value"].endswith("/2026") and k["1.date"]["value"] == "25-09-2026" and k["3.day"]["value"] == "Friday"
    assert k["6.unit"]["value"] == "SHO, ELURU" and k["6.name"]["status"] == "blank"
    assert k["7.accused[1].name"]["value"] == "Test Accused-960" and k["7.accused[1].sno"]["value"] == "A-1 (arrested)"
    assert k["7.accused[1].village"]["value"] == "Otherpalli" or k["7.accused[1].village"]["status"] == "filled"
    assert "10 litres" in k["9.properties"]["value"] and k["9.vehicles"]["value"] == "Vehicles seized: 1" and k["7.accused[1].door"]["status"] == "blank"
    assert k["12.contents"]["value"].startswith("[draft — officer to complete]")
    for layout in (DF.render_rebuilt(fir), DF.render(fir)["docx"]):
        text = DF.docx_text(layout)
        assert not re.search(r"\d{10}", text) and not re.search(r"AP\s?\d{2}\s?[A-Z]{1,2}\s?\d{4}", text)
        assert "S/o" not in text and "Ravi" not in text and "Somaiah" not in text and "1-23" not in text
        assert "Otherpalli" in text and "Othermandal" in text                # village and mandal stay
    unknown = {f["key"]: f for f in FF.build_fir(con, store["ids"][5])["fields"]}
    assert unknown["7.accused[1].name"]["status"] == "blank"                 # "Un-Known" is not turned into a person


def test_destruction_proposal_is_idl_only_in_period_and_totals_add_up(store):
    con = _con(store)
    d = FF.build_destruction(con, "ELR", "2026-09-01", "2026-09-30")
    k = {f["key"]: f for f in d["fields"]}
    rows = [float(f["value"]) for f in d["fields"] if re.fullmatch(r"row\[\d+\]\.litres", f["key"])]
    assert rows == [5.0, 6.0, 7.0, 8.0, 10.0]                               # not the wash case, not November, not Nuzvid
    assert float(k["total.litres"]["value"]) == sum(rows) == float(k["letter.total_litres"]["value"]) and k["letter.n_cases"]["value"] == "5"
    assert k["row[1].samples"]["status"] == "blank" and k["row[1].remaining"]["status"] == "blank"
    assert k["row[1].section"]["value"].startswith("7B r/w 8B")
    empty = FF.build_destruction(con, "ELR", "2025-01-01", "2025-01-31")
    assert empty["n_rows"] == 0 and {f["key"]: f for f in empty["fields"]}["total.litres"]["status"] == "blank"


def test_no_leftover_text_from_earlier_drafts(store):
    for form in _all_forms(store):
        for data in (DF.render_rebuilt(form), DF.render(form)["docx"]):
            text = DF.docx_text(data)
            for f in form["fields"]:                                         # a value from the register may itself be a weekday or a place:
                if f["status"] == "filled":                                  # the check is on everything that is NOT a filled value
                    text = text.replace(f["value"], "")
            for word in DF.LEFTOVERS:
                assert word not in text, (form["form"], word)


def test_service_scope_audit_and_vehicle_form(store):
    S, si, hq = store["S"], store["si"], store["hq"]
    assert "fir" in S.case_forms(si, store["ids"][1])["forms"]
    assert "vehicle" not in S.case_forms(si, store["ids"][1])["forms"]       # no vehicle in this case
    if hasattr(FF, "build_vehicle"):
        assert "vehicle" in S.case_forms(si, store["ids"][7])["forms"]
        assert "error" in S.form_preview(si, "vehicle", case_id=store["ids"][1])
    assert S.case_forms(si, store["ids"][8]).get("restricted")               # Nuzvid's case
    assert S.form_preview(si, "fir", case_id=store["ids"][8]).get("restricted")
    assert S.generate_form(si, "destruction", station="NZD", start="2026-09-01", end="2026-09-30").get("restricted")
    con = _con(store)
    before = con.execute("SELECT MAX(seq) FROM audit_log").fetchone()[0]
    assert S.form_preview(si, "fir", case_id=store["ids"][1])["counts"]["filled"] > 10
    assert con.execute("SELECT MAX(seq) FROM audit_log").fetchone()[0] == before          # a preview logs nothing
    out = S.generate_form(si, "destruction", station="ELR", start="2026-09-01", end="2026-09-30")
    assert out["audit_seq"] == before + 1 and out["docx"][:2] == b"PK" and out["filename"].endswith(".docx")
    out2 = S.generate_form(si, "fir", case_id=store["ids"][7])
    assert out2["audit_seq"] == before + 2
    rows = con.execute("SELECT object_type, object_id, action, after_json, before_json, case_id FROM audit_log WHERE seq > ? ORDER BY seq", (before,)).fetchall()
    assert [r[0] for r in rows] == ["department_form"] * 2 and rows[0][1] == "destruction:ELR:2026-09-01:2026-09-30" and rows[0][2] == "generate"
    for r in rows:                                                           # counts only - no content in the log
        after = json.loads(r[3])
        assert set(after) <= {"form", "layout", "fields", "filled", "blank", "never", "cases"} and r[4] in (None, "null")
        assert "Test Accused" not in r[3] and "Otherpalli" not in r[3]
    assert json.loads(rows[0][3])["cases"] == 5 and S.verify_audit(hq)["ok"]
    con.close()


def test_forms_need_the_register_store():
    import src.service as S
    if not S.is_register():
        assert S.case_forms(S.make_user("HQ"), "MTM_2021_002")["forms"] == []


# ---------------------------------------------------------------- in place, on the Department's own blank forms (skipped where they are absent)
def _dept(form_name):
    spec = json.loads((DF.MAPS / f"{form_name}.json").read_text(encoding="utf-8"))
    tpl = DF.find_template(spec["template"])
    if not tpl:
        pytest.skip("the Department's blank forms are not on this machine")
    return spec, tpl


def test_field_maps_point_only_at_fields_the_builders_make(store):
    con = _con(store)
    forms = {"fir": FF.build_fir(con, store["ids"][7]), "destruction": FF.build_destruction(con, "ELR", "2026-09-01", "2026-09-30"),
             "chargesheet": FF.build_chargesheet(con, store["ids"][7]), "vehicle": FF.build_vehicle(con, store["ids"][7])}
    for name, form in forms.items():
        spec = json.loads((DF.MAPS / f"{name}.json").read_text(encoding="utf-8"))
        keys = {f["key"] for f in form["fields"]}
        texts = [x for s in spec["slots"] for x in [s.get("t", ""), s.get("append", ""), *[r for _, r in s.get("sub", [])]]]
        tokens = {t for x in texts for t in re.findall(r"\{([^{}]+)\}", x)} | {s["dots"] for s in spec["slots"] if s.get("dots")}
        assert {t for t in tokens if "accused[2]" not in t} <= keys, (name, sorted(tokens - keys)[:5])   # a second accused may be absent


@pytest.mark.parametrize("name", ["fir", "destruction", "chargesheet", "vehicle"])
def test_in_place_keeps_the_departments_layout_and_drops_leftovers(store, name):
    spec, tpl = _dept(name)
    from docx import Document
    con = _con(store)
    form = {"fir": lambda: FF.build_fir(con, store["ids"][7]), "destruction": lambda: FF.build_destruction(con, "ELR", "2026-09-01", "2026-09-30"),
            "chargesheet": lambda: FF.build_chargesheet(con, store["ids"][7]), "vehicle": lambda: FF.build_vehicle(con, store["ids"][7])}[name]()
    before = tpl.read_bytes()
    out = DF.render(form, "test")
    assert out["layout"] == "department" and tpl.read_bytes() == before                     # their file is never changed
    blank, filled = Document(str(tpl)), Document(io.BytesIO(out["docx"]))
    assert len(filled.tables) >= len(blank.tables) and blank.paragraphs[0].text == filled.paragraphs[0].text   # same title, same tables
    text = DF.docx_text(out["docx"])
    for f in form["fields"]:
        if f["status"] == "filled" and not f["key"].startswith("letter.period"):
            assert f["value"] in text, f["key"]                                             # every filled value is on the form
    rest = text
    for f in form["fields"]:
        if f["status"] == "filled":
            rest = rest.replace(f["value"], "")
    for junk in ("145/2019", "824 Ltrs", "792.5", "Polythin", "Sub-Inspector", "S/o", "(to be arrested)") + DF.LEFTOVERS:
        assert junk not in rest, junk
    assert text.count(FF.PLACEHOLDER) >= sum(f["status"] == "blank" for f in form["fields"]) - 2
    if name == "chargesheet":                                                               # CrPC wording kept, with the visible note
        assert "Cr P C" in text and FF.CRPC_NOTE in text and "Machilipatnam" not in text
    if name == "destruction":
        rows = [float(f["value"]) for f in form["fields"] if re.fullmatch(r"row\[\d+\]\.litres", f["key"])]
        assert f"{sum(rows):.3f} Ltrs" in text and len(filled.tables[1].rows) == len(blank.tables[1].rows) - 1 + len(rows)


def test_charge_sheet_and_vehicle_form_use_charged_sections_and_the_vehicle_form_needs_a_vehicle(store):
    con = _con(store)
    cs = {f["key"]: f for f in FF.build_chargesheet(con, store["ids"][7])["fields"]}
    assert cs["cs.sections"]["value"] == cs["cs.liable"]["value"] == "7B r/w 8B of the A.P. Prohibition Act, 1995"
    assert cs["cs.cc_no"]["status"] == cs["cs.court_place"]["status"] == cs["cs.witness[1]"]["status"] == "blank"
    assert "10 litres" in cs["cs.property"]["value"] and "Test Accused-960" in cs["cs.accused"]["value"]
    assert FF.build_vehicle(con, store["ids"][1]) is None                                   # no vehicle, no form
    v = {f["key"]: f for f in FF.build_vehicle(con, store["ids"][7])["fields"]}
    assert v["v.n_vehicles"]["value"] == "1" and v["v.vehicle_details"]["status"] == "blank" and v["v.sections"]["value"].startswith("7B r/w 8B")
    old = FF.build_chargesheet(con, store["ids"][1])                                        # every invented case is after 1 July 2024
    assert old["notes"] == [FF.CRPC_NOTE]
