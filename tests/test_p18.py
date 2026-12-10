"""P18: review lists and register checks (src/insights, UI v2 "Review lists").

Everything here runs on INVENTED rows: Case objects built in the test, and a small invented workbook imported into a temp store.
No Department data is used."""
import datetime as dt
import hashlib
import os
import re
import sqlite3

import pytest

from src.insights import coords, habitual, leads, pending, quantity, registry, substance
from src.insights.data import Accused, Case, derived_path

IDL, WASH, DPL = "Illicitly Distilled - Liquor", "Fermented Jaggery Wash", "Duty Paid - Liquor"
D = dt.date


def case(cid, date, nature=IDL, persons=(), todo=(), placeholder=0, lat=16.5, lon=81.0, desc="", litres=None, items=None, locality="Sampleveedhi, Samplemandal"):
    c = Case(cid, cid.split("_")[0], "Station " + cid.split("_")[0], "District A", cid, date, nature, litres=litres, lat=lat, lon=lon, locality=locality,
             items=items if items is not None else [{"item": nature, "quantity": litres or 1.0, "unit": "Lts"}], description=desc)
    c.accused = ([Accused(cid, p, "arrested", False) for p in persons] + [Accused(cid, p, "to_be_arrested", False) for p in todo]
                 + [Accused(cid, None, "to_be_arrested", True) for _ in range(placeholder)])
    return c


# ------------------------------------------------------------------------------------------------ registry
def test_each_feature_has_a_switch(monkeypatch):
    assert {"pending", "leads", "habitual", "quantity", "substance", "coords", "health"} <= set(registry.active())          # P19 adds more
    monkeypatch.setenv("UFIR_FEATURES_OFF", "leads, quantity")
    assert not registry.enabled("leads") and not registry.enabled("quantity") and registry.enabled("pending")
    assert not registry.enabled("no_such_feature")


# ------------------------------------------------------------------------------------------------ pending arrests
def test_pending_bands_and_placeholder_ids_are_counted_apart():
    cases = [case("AAA_1", D(2026, 10, 31), persons=["P1"]),                     # nobody to arrest: not listed
             case("AAA_2", D(2026, 10, 1), todo=["P2"]),                         # 30 days
             case("AAA_3", D(2026, 8, 2), todo=["P3", "P4"]),                    # 90 days: still the first band
             case("AAA_4", D(2026, 8, 1), todo=["P5"], placeholder=1),           # 91 days
             case("AAA_5", D(2025, 10, 30), placeholder=2)]                      # 366 days, placeholder IDs only
    rows = {r["case_id"]: r for r in pending.build(cases)}
    assert set(rows) == {"AAA_2", "AAA_3", "AAA_4", "AAA_5"}
    assert [rows[k]["band"] for k in ("AAA_2", "AAA_3", "AAA_4", "AAA_5")] == ["0-90", "0-90", "91-180", "over 365"]
    assert rows["AAA_4"]["n_named"] == 1 and rows["AAA_4"]["n_placeholder"] == 1 and not rows["AAA_4"]["placeholder_only"]
    assert rows["AAA_5"]["placeholder_only"] == 1
    t = pending.tally(list(rows.values()))
    assert t["cases_with_a_named_entry"] == 3 and t["cases_placeholder_id_only"] == 1 and t["entries_named"] == 4
    assert "later arrests may not be recorded" in pending.NOTE


# ------------------------------------------------------------------------------------------------ habitual
def test_three_cases_must_fall_inside_365_days():
    assert habitual.most_in_span([D(2025, 1, 1), D(2025, 6, 1), D(2026, 1, 1)]) == 3          # first to third = 365 days
    assert habitual.most_in_span([D(2025, 1, 1), D(2025, 6, 1), D(2026, 1, 2)]) == 2          # 366 days
    cases = [case("AAA_1", D(2025, 1, 1), persons=["P1"]), case("AAA_2", D(2025, 6, 1), persons=["P1"]), case("AAA_3", D(2026, 1, 1), todo=["P1"]),
             case("AAA_4", D(2025, 1, 1), persons=["P2"]), case("AAA_5", D(2026, 6, 1), persons=["P2"]), case("AAA_6", D(2026, 7, 1), persons=["P2"]),
             case("AAA_7", D(2026, 7, 1), placeholder=3)]
    rows = habitual.person_cases(cases)
    assert [p["person_id"] for p in habitual.people(rows, 3)] == ["P1"]          # P2's three cases span more than a year; placeholder IDs never count
    assert {p["person_id"] for p in habitual.people(rows, 2)} == {"P1", "P2"}
    assert "does not record convictions" in habitual.NOTE


# ------------------------------------------------------------------------------------------------ leads
def test_leads_use_only_earlier_nearby_cases_of_the_same_offence_type():
    hist = [case("AAA_1", D(2026, 1, 10), persons=["NEAR2"]), case("AAA_2", D(2026, 3, 10), persons=["NEAR2", "NEAR1"]),
            case("AAA_3", D(2026, 3, 1), persons=["FAR"], lat=16.6),                                   # about 11 km away
            case("AAA_4", D(2025, 1, 1), persons=["OLD"]),                                             # more than 365 days before
            case("AAA_5", D(2026, 6, 1), persons=["SAMEDAY"]), case("AAA_6", D(2026, 7, 1), persons=["LATER"]),
            case("AAA_7", D(2026, 2, 1), nature=WASH, persons=["OTHERTYPE"])]
    target = case("AAA_9", D(2026, 6, 1))
    groups = leads.by_nature(hist)
    got = leads.candidates(target, groups[IDL], 2.0, 365)
    assert [a["person_id"] for a in got] == ["NEAR2", "NEAR1"]                   # two earlier cases outrank one; nothing else qualifies
    assert got[0]["n"] == 2 and got[0]["cases"] == ["AAA_1", "AAA_2"]
    rows = leads.build(hist + [target], 2.0, 365)
    assert {r["case_id"] for r in rows} == {"AAA_9"}                             # leads are built only for cases with no accused entry


def test_hide_and_recall_scores_one_trial_per_accused_and_counts_reachable_ones():
    cases = [case("AAA_1", D(2025, 1, 10), persons=["P1"]), case("AAA_2", D(2025, 2, 10), persons=["P1"]),       # P1 again: reachable, and a hit
             case("AAA_3", D(2025, 3, 10), persons=["P2"], lat=17.5),                                             # first time anywhere: can never be a lead
             case("BBB_4", D(2025, 4, 10), persons=["P1"], lat=17.9)]                                             # reachable, but far away: a miss
    r = leads.evaluate(cases, 2.0, 365, 2025)
    assert r["trials"] == 4 and r["reachable"] == 2 and r["hit_top10"] == 1 and r["hit_top3"] == 1
    assert r["station_regulars"]["hit_top10"] == 1                               # the station's own regular is found by the baseline too
    assert leads.choose([dict(r, d_km=1.0, hit_top10=5, median_list_length=3), dict(r, d_km=0.5, hit_top10=5, median_list_length=3),
                         dict(r, d_km=5.0, hit_top10=9, median_list_length=11)])["d_km"] == 0.5     # long lists are not eligible; ties go to the smaller window


# ------------------------------------------------------------------------------------------------ quantity
@pytest.mark.parametrize("text, litres", [
    ("Sample Whisky 180 ml - 12 bottles", 2.16), ("Sample Brandy (180 ml) size – 7 bottles.", 1.26), ("1) Sample Whisky 180 ML – 03 bottles, MRP Rs. 120/-", 0.54),
    ("Sample Beer 650 ml = 4", 2.6), ("(12) liquor bottles each bottle 180 ml size", 2.16),
    ("1) Sample Whisky 180 ml size- 08 bottles 2) Sample Brandy 90 ml - 2 bottles TOTAL 10 bottles.", 1.62)])
def test_quantity_is_read_from_size_and_count(text, litres):
    r = quantity.read(text)
    assert r["readable"] and r["litres"] == pytest.approx(litres)
    for a, b in r["spans"]:
        assert re.search(r"\d", text[a:b])


@pytest.mark.parametrize("text", ["seized", "Sample Whisky 180 ml bottles seized", "Sample Whisky 180 ml - 12 bottles and 6 bottles of beer",
                                  "Sample Whisky 1000 ml - 2 bottles", ""])
def test_a_description_that_is_not_fully_understood_is_left_out(text):
    assert not quantity.read(text)["readable"]


def test_quantity_flag_and_tolerance():
    assert quantity.agrees(2.16, 2.16, 0.01, 0.05) and quantity.agrees(2.16, 2.2, 0.01, 0.05) and not quantity.agrees(2.16, 12.0, 0.01, 0.05)
    cases = [case("AAA_1", D(2026, 1, 1), DPL, desc="Sample Whisky 180 ml - 12 bottles", litres=12.0),     # the bottle count sits in the litres column
             case("AAA_2", D(2026, 1, 2), DPL, desc="Sample Whisky 180 ml - 12 bottles", litres=2.16),
             case("AAA_3", D(2026, 1, 3), DPL, desc="some bottles", litres=9.0),                          # not readable: not flagged
             case("AAA_4", D(2026, 1, 4), IDL, desc="Sample 180 ml - 12 bottles", litres=50.0)]           # not a bottled-liquor case
    rows = quantity.build(cases, 0.01, 0.05)
    assert [r["case_id"] for r in rows] == ["AAA_1"] and rows[0]["implied_l"] == 2.16 and rows[0]["recorded_l"] == 12.0
    t = quantity.tally(cases, 0.01, 0.05)
    assert (t["in_scope"], t["readable"], t["agree"], t["differ"]) == (3, 2, 1, 1)
    grid = [{"rel": 0.01, "floor_l": 0.05, "agree_pct": 92.8}, {"rel": 0.01, "floor_l": 0.1, "agree_pct": 93.7}, {"rel": 0.02, "floor_l": 0.05, "agree_pct": 96.0}]
    assert quantity.choose(grid)["floor_l"] == 0.05                              # the next step adds less than one point


# ------------------------------------------------------------------------------------------------ substance
def test_substances_named_in_the_description():
    n = substance.named("Seized 5 lts of ID liquor and destroyed 200 lts of FJ wash at the spot")
    assert set(n) == {"illicit", "wash"}
    assert set(substance.named("200 lts of FJ wash meant for manufacture of ID liquor")) == {"wash"}       # a purpose, not a seizure
    assert set(substance.named("5 lts of ID liquor filled in empty whisky bottles")) == {"illicit"}        # a container, not a seizure
    assert set(substance.named("5 lts of ID liquor, no wash found")) == {"illicit"}                         # a negation
    assert "bottled" not in substance.named("two plastic drums")                                             # "rum" inside "drums" is not rum


def test_substance_flag_needs_two_named_and_one_itemised():
    both = "Seized 5 lts of ID liquor and destroyed 200 lts of FJ wash"
    flagged = case("AAA_1", D(2026, 1, 1), IDL, desc=both)
    listed = case("AAA_2", D(2026, 1, 2), IDL, desc=both, items=[{"item": IDL, "quantity": 5, "unit": "Lts"}, {"item": WASH, "quantity": 200, "unit": "Lts"}])
    single = case("AAA_3", D(2026, 1, 3), IDL, desc="Seized 5 lts of ID liquor")
    unknown = case("AAA_4", D(2026, 1, 4), "A4 Shops - MRP Violation", desc=both)
    f = substance.check(flagged)
    assert f["listed"] == "illicit" and f["not_listed"] == ["wash"] and both[f["spans"][0][0]:f["spans"][0][1]] == "FJ wash"
    assert substance.check(listed) is None and substance.check(single) is None and substance.check(unknown) is None
    assert substance.tally([flagged, listed, single, unknown])["flagged"] == 1


# ------------------------------------------------------------------------------------------------ shared coordinates
def test_shared_points_say_whether_the_cases_are_in_one_village():
    cases = [case("AAA_1", D(2026, 1, 1), lat=16.123456, lon=81.5), case("AAA_2", D(2026, 2, 1), lat=16.123456, lon=81.5),
             case("AAA_3", D(2026, 1, 1), lat=16.2, lon=81.5), case("BBB_4", D(2026, 3, 1), lat=16.2, lon=81.5, locality="Otherpalli, Othermandal"),
             case("AAA_5", D(2026, 1, 1), lat=16.3, lon=81.5)]
    pts, mem = coords.build(cases)
    kinds = {(p["lat"], p["kind"], p["n_cases"], p["n_stations"]) for p in pts}
    assert kinds == {(16.123456, "one_village", 2, 1), (16.2, "several_villages", 2, 2)} and len(mem) == 4
    assert coords.tally(cases)["cases_on_a_shared_point_pct"] == 80.0


# ================================================================================================ an invented register, end to end
openpyxl = pytest.importorskip("openpyxl")
from test_forms import EA_34, HEAD3, PA_7B8B  # noqa: E402


def _rows():
    rows = []

    def add(station, district, date, nature, accused="", to_arrest="", desc="seized", litres=5.0, lat=16.71, items=None, village="Sampleveedhi"):
        n = len(rows) + 1
        y, m, d = date
        rows.append([n, f"{station}\n{district} District", f"{1000 + n}/{y}\n{d:02d}-{m:02d}-{y}", f"-, -, -, {village}, Samplemandal", nature,
                     EA_34 if nature == DPL else PA_7B8B, f"SHO, {station}", accused, to_arrest, desc, items or f"{nature} : {litres:.3f} Lts", litres, 0, 0, 0, lat, 81.10])
    A = lambda i, v="Sampleveedhi": f"A-1 -  Test Accused-{i}, R/o {v} (V), Samplemandal (M).\n\n"  # noqa: E731
    add("ELURU", "Eluru", (2026, 1, 5), IDL, accused=A(900))                       # 1-3: one accused, three cases inside a year, one coordinate
    add("ELURU", "Eluru", (2026, 3, 10), IDL, accused=A(900))
    add("ELURU", "Eluru", (2026, 6, 15), IDL, accused=A(900))
    add("ELURU", "Eluru", (2026, 7, 1), IDL, to_arrest="Un-Known")                 # 4: no named accused, same coordinate: a lead
    add("ELURU", "Eluru", (2026, 7, 2), DPL, accused=A(901), desc="Sample Whisky 180 ml - 12 bottles", litres=12.0, lat=16.80)    # 5: bottle count as litres
    add("ELURU", "Eluru", (2026, 7, 3), DPL, accused=A(902), desc="Sample Whisky 180 ml - 10 bottles", litres=1.8, lat=16.81)     # 6: agrees
    add("ELURU", "Eluru", (2026, 7, 4), IDL, accused=A(903), desc="Seized 5 lts of ID liquor and destroyed 200 lts of FJ wash", lat=16.82)   # 7: wash not itemised
    add("ELURU", "Eluru", (2025, 1, 10), IDL, to_arrest=A(904), lat=16.83)         # 8: to be arrested, named, over 365 days
    add("ELURU", "Eluru", (2026, 9, 1), IDL, to_arrest=A(4), lat=16.84)            # 9: to be arrested, placeholder ID only
    add("NUZVID", "Eluru", (2026, 2, 1), IDL, accused=A(905, "Otherpalli"), village="Otherpalli")   # 10: another station, another village, the same coordinate
    add("NUZVID", "Eluru", (2026, 8, 1), IDL, to_arrest="Un-Known", lat=16.90)     # 11: another station, no accused, no lead
    return rows


@pytest.fixture(scope="module")
def reg(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("p18")
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["TEST DATA (invented for unit tests)"]); ws.append([None]); ws.append(HEAD3); ws.append([None] * 17)
    rows = _rows()
    for r in rows:
        ws.append(r)
    ws.append(["\xa0"] * 6 + ["Total:-"] + ["\xa0"] * 4 + [str(sum(r[11] for r in rows)), "0", "0", "0", "\xa0", "\xa0"])
    xlsx = tmp / "register.xlsx"
    wb.save(xlsx)
    from src.ingest import jurisdiction as J
    from src.register import build as B
    import src.service as S
    from src.insights import build as IB
    old = J.TESTDATA_JURISDICTIONS
    J.TESTDATA_JURISDICTIONS = tmp / "jurisdictions_testdata.json"
    db = tmp / "ufir_register.db"
    B.run(xlsx, db, B.STEPS)
    S.configure(db)
    con = sqlite3.connect(db)
    ids = {r[0]: r[1] for r in con.execute("SELECT s_no, case_id FROM register_cases")}
    con.close()
    before = hashlib.sha256(db.read_bytes()).hexdigest()
    out = IB.build(db)
    yield {"db": db, "S": S, "ids": ids, "si": S.make_user("SI", "ELR"), "nzd": S.make_user("SI", "NZD"), "hq": S.make_user("HQ"), "build": out, "sha_before": before}
    J.TESTDATA_JURISDICTIONS = old
    from src.extract.store import DB_PATH
    S.configure(DB_PATH)


def test_build_writes_a_separate_file_and_never_the_store(reg):
    assert hashlib.sha256(reg["db"].read_bytes()).hexdigest() == reg["sha_before"]          # the store is byte-for-byte unchanged
    out = derived_path(reg["db"])
    assert out.name == "ufir_register.insights.db" and out.exists() and str(out) == reg["build"]["out"]
    con = sqlite3.connect(out)
    log = con.execute("SELECT output_type, counts_json, prev_hash, hash FROM build_log ORDER BY seq").fetchall()
    con.close()
    assert {"pending", "leads", "habitual", "quantity", "substance", "coords", "health"} <= {r[0] for r in log}        # P19 adds more
    assert all(log[i][2] == log[i - 1][3] for i in range(1, len(log)))                       # chained
    assert not re.search(r"Test Accused|Sample", " ".join(r[1] for r in log))                # counts only, no content
    c = reg["build"]["counts"]
    assert c["pending"] == {"cases": 2, "cases_with_a_named_entry": 1} and c["habitual"]["persons_3_or_more_in_365_days"] == 1
    assert c["leads"]["cases_with_no_accused_entry"] == 2 and c["leads"]["cases_with_at_least_one_lead"] == 1
    assert c["quantity"]["flagged"] == 1 and c["substance"]["flagged"] == 1 and c["coords"]["shared_points"] == 1


def test_views_are_scoped_to_the_viewer(reg):
    from src.insights import views as V
    ids, si, nzd, hq = reg["ids"], reg["si"], reg["nzd"], reg["hq"]
    assert V.status()["ok"]
    assert {r["case_id"] for r in V.pending(hq)["rows"]} == {ids[8], ids[9]} and V.pending(nzd)["rows"] == []
    p = V.pending(si)
    assert p["bands"]["over 365"] == {"named": 1, "placeholder_only": 0} and p["bands"]["0-90"] == {"named": 0, "placeholder_only": 1}
    l = V.leads(hq)
    assert {r["case_id"]: r["n_leads"] for r in l["rows"]} == {ids[4]: 2, ids[11]: 0}
    assert {r["case_id"] for r in V.leads(nzd)["rows"]} == {ids[11]}
    mine = V.leads_for(si, ids[4])["rows"]                                       # the other station's accused is a lead only for someone who may see that case
    assert len(mine) == 1 and mine[0]["n_cases"] == 3 and set(mine[0]["cases"]) == {ids[1], ids[2], ids[3]}
    assert len(V.leads_for(hq, ids[4])["rows"]) == 2
    assert V.leads_for(nzd, ids[4]) == {"rows": [], "restricted": True}
    h = V.habitual(si)
    assert len(h["rows"]) == 1 and h["rows"][0]["cases_in_span"] == 3 and V.habitual(nzd)["rows"] == []
    assert [pr["id"] for pr in h["provisions"]] == ["APEA_1968:44", "APPA_1995:25A"] and all(pr["text"] for pr in h["provisions"])
    q = V.quantity(si)["rows"]
    assert [r["case_id"] for r in q] == [ids[5]] and q[0]["count_as_litres"] and V.quantity(nzd)["rows"] == []
    assert [r["case_id"] for r in V.substance(si)["rows"]] == [ids[7]]
    assert V.description(si, ids[7]).startswith("Seized 5 lts") and V.description(nzd, ids[7]) is None
    pts = V.shared_points(hq)["rows"]
    assert len(pts) == 1 and pts[0]["n_cases"] == 5 and pts[0]["kind"] == "several_villages"
    part = V.shared_points(si)["rows"]                                           # the SI sees the own four cases, and no village names of the other station
    assert part[0]["n_cases"] == 4 and part[0]["kind"] is None and part[0]["localities"] == []
    assert V.shared_points(nzd)["rows"] == []                                    # one visible case is not a shared point
    assert V.case_refs(nzd, [ids[1], ids[10]]) == V.case_refs(nzd, [ids[10]])
    hh = V.health(hq)
    assert len(hh["rows"]) == 2 and hh["total"]["cases"] == 11 and hh["total"]["no_accused"] == 2 and hh["total"]["no_accused_with_lead"] == 1
    assert [r["station_code"] for r in V.health(si)["rows"]] == ["ELR"]


def test_missing_or_stale_derived_file_is_reported(reg, tmp_path):
    from src.insights import views as V
    out = derived_path(reg["db"])
    moved = tmp_path / "aside.db"
    os.replace(out, moved)
    try:
        assert V.status()["reason"] == "missing"
        con = sqlite3.connect(moved)
        con.execute("UPDATE meta SET value = '{\"cases\": 1}' WHERE key = 'source_signature'")
        con.commit(); con.close()
        os.replace(moved, out)
        assert V.status()["reason"] == "stale"
    finally:
        from src.insights import build as IB
        IB.build(reg["db"])
    assert V.status()["ok"]


st = pytest.importorskip("streamlit")
APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "ui", "app_v2.py")


def test_review_lists_page_in_both_languages_logs_nothing(reg, monkeypatch):
    from streamlit.testing.v1 import AppTest
    from src.ui.i18n import V2
    monkeypatch.setenv("UFIR_STORE", str(reg["db"]))
    st.cache_resource.clear(); st.cache_data.clear(); reg["S"]._SELECTED.clear()
    head = lambda: sqlite3.connect(reg["db"]).execute("SELECT MAX(seq) FROM audit_log").fetchone()[0]  # noqa: E731
    before = head()
    try:
        for user in ("hq", "si_elr", "si_nzd"):
            for lang in ("en", "te"):
                for sec in ("health", "pending", "leads", "habitual", "quantity", "substance", "coords"):
                    at = AppTest.from_file(APP, default_timeout=120)
                    for k, v in dict(user=user, page="checks", sec=sec, lang=lang).items():
                        at.query_params[k] = v
                    at.run()
                    assert not at.exception, (user, lang, sec, [str(e.value)[:200] for e in at.exception])
                    text = " ".join(m.value for m in at.markdown) + " ".join(c.value for c in at.caption)
                    assert V2["ck_title"][lang == "te"] in text and V2["ck_intro"][lang == "te"] in text
                    if sec == "leads":
                        assert "not evidence" in text or "సాక్ష్యం కాదు" in text
                    if sec == "habitual":
                        assert "does not record convictions" in text or "శిక్షల వివరాలు లేవు" in text
                    if sec == "pending":
                        assert "later arrests may not be recorded" in text or "నమోదు కాకపోవచ్చు" in text
        assert head() == before                                                  # page views write nothing
        monkeypatch.setenv("UFIR_FEATURES_OFF", "leads")
        st.cache_data.clear()
        at = AppTest.from_file(APP, default_timeout=120)
        for k, v in dict(user="hq", page="checks", sec="leads").items():
            at.query_params[k] = v
        at.run()
        assert not at.exception and V2["ld_only"][0] not in " ".join(c.label for c in at.checkbox)      # switched off: the section is gone
    finally:
        st.cache_resource.clear(); st.cache_data.clear(); reg["S"]._SELECTED.clear()


def test_every_new_string_has_telugu():
    from src.ui.i18n import V2
    new = [k for k in V2 if k.startswith(("ck_", "h_", "pd_", "ld_", "hb_", "qt_", "sb_", "cls_", "co_")) or k in ("nav_checks", "open_case_btn", "sel_hint", "pseudo")]
    assert len(new) >= 80
    for k in new:
        en, te = V2[k]
        assert re.search("[ఀ-౿]", te) or re.fullmatch(r"[\d\W]*", te), k
        assert set(re.findall(r"\{(\w+)\}", en)) == set(re.findall(r"\{(\w+)\}", te)), k
