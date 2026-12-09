"""P13: register importer, masking, section normaliser, persons, ranked hotspots, consistency, store selection, Ask u-FIR.

Runs on a small INVENTED workbook built in a temp folder - no Department data is used in tests."""
import datetime as dt
import json
import sqlite3

import pytest

openpyxl = pytest.importorskip("openpyxl")

from src.register import mask as M
from src.register.sections import parse

HEAD3 = ["S.No", "Station, District", "Crime No, Date", "Place", "Nature", "Section", "Detected by", "Persons", None, "Contraband", None, "Volume", None, None,
         "Vehicles", "Lat & Long", None]
PA_7B8B = "u/s 7-B r/w 8-B of AP Prohibition Act, 1995"
PA_7A8E = "u/s - r/w 7 (a) r/w 8 (e) of AP Prohibition Act, 1995"
EA_34 = "u/s 34(a) r/w 34(1)(i) of AP Excise Act, 1968"


def _rows():
    rows, n = [], 0

    def add(station, district, year, month, day, nature, section, lat, lon, accused="", to_arrest="", place=None, desc="5 ltrs seized", litres=5.0, veh=0):
        nonlocal n
        n += 1
        rows.append([n, f"{station}\n{district} District", f"{1000 + n}/{year}\n{day:02d}-{month:02d}-{year}",
                     place or "-, -, -, Sampleveedhi, Samplemandal", nature, section, f"SHO, {station}", accused, to_arrest, desc,
                     f"{nature} : {litres:.3f} Lts", litres, 0, 0, veh, lat, lon])
    A = lambda i, v="Sampleveedhi": f"A-1 -  Test Accused-{i}, R/o {v} (V), Samplemandal (M).\n\n"  # noqa: E731
    # ELURU: a recent Illicitly Distilled Liquor cluster (6 cases within ~150 m, Sep-Oct 2026), charged 7B r/w 8B
    for k in range(6):
        add("ELURU", "Eluru", 2026, 9 + k % 2, 3 + k, "Illicitly Distilled - Liquor", PA_7B8B, 16.7100 + k * 0.0002, 81.1000, accused=A(900 + (k % 2)))
    # NUZVID: an older, larger cluster (10 cases, Jan 2025), charged 7A r/w 8(e)
    for k in range(10):
        add("NUZVID", "Eluru", 2025, 1, 2 + k, "Illicitly Distilled - Liquor", PA_7A8E, 16.7900 + k * 0.0002, 80.8500, accused=A(4, f"Village{k}"))
    # ELURU 2025: the reference practice for Illicitly Distilled Liquor (30 cases, spread out so they form no cluster)
    for k in range(30):
        add("ELURU", "Eluru", 2025, 2 + k % 10, 1 + k % 27, "Illicitly Distilled - Liquor", PA_7B8B, 16.50 + k * 0.03, 81.30, accused=A(1000 + k))
    # one Eluru case of the same offence type charged in a way nobody else uses -> the per-case flag
    add("ELURU", "Eluru", 2025, 5, 5, "Illicitly Distilled - Liquor", EA_34, 16.20, 81.90, accused=A(2000))
    # KOVVURU (another district): duty paid liquor with personal details in the free text
    add("KOVVURU", "East Godavari", 2025, 3, 5, "Duty Paid - Liquor", EA_34, 17.01, 81.72, accused=A(900, "Otherpalli"),
        place="1-23, At the house of Ravi Kumar, S/o Somaiah, Otherpalli, Othermandal",
        desc="180 ml x 12 bottles along with motor cycle bearing No. AP 07 BX 4521, cell 9876543210", litres=2.16, veh=1)
    add("KOVVURU", "East Godavari", 2026, 4, 6, "Duty Paid - Liquor", EA_34, 17.02, 81.73, to_arrest="Un-Known")
    return rows


@pytest.fixture(scope="module")
def store(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("register")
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
    J.TESTDATA_JURISDICTIONS = tmp / "jurisdictions_testdata.json"          # never touch the repository's file
    db = tmp / "ufir_register.db"
    res = B.run(xlsx, db, B.STEPS)
    S.configure(db)
    yield {"db": db, "res": res, "S": S, "n": len(rows)}
    J.TESTDATA_JURISDICTIONS = old
    from src.extract.store import DB_PATH
    S.configure(DB_PATH)                                                    # back to the synthetic store for the other test modules
    assert not S.is_register() and "si_mtm" in S.DEMO_USERS


# ---------------------------------------------------------------------------------------------- masking
def test_mask_place_keeps_village_and_mandal():
    out, n = M.mask_place("1-23, At the house of Ravi Kumar, S/o Somaiah, Otherpalli, Othermandal")
    assert "Ravi" not in out and "Somaiah" not in out and "S/o" not in out
    assert out.endswith("Otherpalli, Othermandal") and out.startswith("1-23,") and M.NAME in out and n["place_parts_masked"] >= 1
    assert M.mask_place("-, Cashew Field, -, Otherpalli, Othermandal")[0] == "-, Cashew Field, -, Otherpalli, Othermandal"
    assert M.mask_place("-, Lakshmi shop, Road side, Otherpalli, Othermandal")[0] == f"-, {M.NAME} shop, Road side, Otherpalli, Othermandal"
    assert M.locality("1-23, At the house of X, Otherpalli, Othermandal") == "Otherpalli, Othermandal"
    # strict mode (default): a name can sit in the street / locality parts with no cue word - that detail is withheld
    out, n = M.mask_place("4-56, Near Subbarao rice mill, Gandhi street, Otherpalli, Othermandal")
    assert out == f"4-56, Near {M.DETAIL} mill, {M.DETAIL} street, Otherpalli, Othermandal" and n["place_parts_detail_withheld"] == 2
    assert M.mask_place("4-56, Near Subbarao rice mill, -, Otherpalli, Othermandal", strict=False)[0].startswith("4-56, Near Subbarao rice mill")


@pytest.mark.parametrize("text", ["cell 9876543210", "ph: +91 98765 43210", "No.9876543210 noted", "bike AP 07 BX 4521", "auto AP07BX4521", "lorry ap-07-bx-4521"])
def test_mask_numbers(text):
    out, n = M.mask_numbers(text)
    assert not any(ch.isdigit() for ch in out) and (n["phones"] + n["vehicles"]) == 1


def test_mask_leaves_quantities_alone():
    for t in ["180 ml x 12 bottles", "5 ltrs of ID liquor in 2 plastic tins", "200 ltrs of FJ wash destroyed", "Rs.500 seized"]:
        assert M.mask_description(t)[0] == t


def test_store_holds_no_personal_details(store):
    con = sqlite3.connect(store["db"])
    blob = " ".join(r[0] for r in con.execute("SELECT text FROM documents")) + " ".join(r[0] or "" for r in con.execute("SELECT text FROM evidence_spans")) \
        + " ".join(r[0] for r in con.execute("SELECT value_json FROM facts")) + " ".join(str(r[0]) for r in con.execute("SELECT after_json FROM audit_log"))
    for secret in ("Ravi", "Somaiah", "9876543210", "4521", "AP 07 BX"):
        assert secret not in blob
    assert M.NAME in blob and M.PHONE in blob and M.VEHICLE in blob
    meta = dict(con.execute("SELECT key, value FROM store_meta"))
    assert meta["kind"] == "register" and meta["masked"] == "1"


# ---------------------------------------------------------------------------------------------- sections
@pytest.mark.parametrize("cell, pattern, base", [
    ("u/s 7-B r/w 8-B of AP Prohibition Act, 1995", "PA 7B r/w 8B", "PA 7B r/w 8B"),
    ("u/s - r/w 7B r/w 8B of AP Prohibition Act, 1995", "PA 7B r/w 8B", "PA 7B r/w 8B"),
    ("u/s - r/w 7 (B) r/w 8(B) of AP Prohibition Act, 1995", "PA 7B r/w 8B", "PA 7B r/w 8B"),
    ("u/s - r/w 7(B) r/w 8(B) of AP Prohibition Act, 1995", "PA 7B r/w 8B", "PA 7B r/w 8B"),
    ("u/s 7-B r/w 8-A, 8-B of AP Prohibition Act, 1995", "PA 7B r/w 8A · PA 7B r/w 8B", "PA 7B r/w 8A · PA 7B r/w 8B"),
    ("u/s - r/w 7B r/w 8A, 7B r/w 8B of AP Prohibition Act, 1995", "PA 7B r/w 8A · PA 7B r/w 8B", "PA 7B r/w 8A · PA 7B r/w 8B"),
    ("u/s 7 r/w 8(a) of AP Prohibition Act, 1995", "PA 7 r/w 8(a)", "PA 7 r/w 8"),
    ("u/s 7-A r/w 8(e) of AP Prohibition Act, 1995", "PA 7A r/w 8(e)", "PA 7A r/w 8"),
    ("u/s - r/w 7A r/w.8 (e) of AP Prohibition Act, 1995", "PA 7A r/w 8(e)", "PA 7A r/w 8"),
    ("u/s - r/w 7 (a) r/w 8 (e) of AP Prohibition Act, 1995", "PA 7A r/w 8(e)", "PA 7A r/w 8"),
    ("u/s 34(a) r/w 34(1)(i) of AP Excise Act, 1968", "EA 34(a) r/w 34(1)(i)", "EA 34"),
    ("u/s - r/w 34 (a) of AP Excise Act, 1968", "EA 34(a)", "EA 34"),
    ("u/s 34(a) r/w 34(1)(i), 34(1)(ii) of AP Excise Act, 1968", "EA 34(a) r/w 34(1)(i) · EA 34(a) r/w 34(1)(ii)", "EA 34"),
    ("u/s 8(c) r/w 20(b)(ii)(C) of NDPS Act, 1985", "NDPS 8(c) r/w 20(b)(ii)(C)", "NDPS 8 r/w 20"),
    ("u/s 36(1)(b&c) r/w 36(1)(i) of AP Excise Act, 1968", "EA 36(1)(b&c) r/w 36(1)(i)", "EA 36"),
    ("u/s - r/w 34 (a) of AP Excise Act, 1968 & - r/w 7B r/w 8B of AP Prohibition Act, 1995", "EA 34(a) · PA 7B r/w 8B", "EA 34 · PA 7B r/w 8B"),
    ("u/s 7-A r/w 8(e) & 7-B r/w 8-A, 8-B of AP Prohibition Act, 1995", "PA 7A r/w 8(e) · PA 7B r/w 8A · PA 7B r/w 8B", "PA 7A r/w 8 · PA 7B r/w 8A · PA 7B r/w 8B"),
    ("u/s 7-B r/w 8-C(a) of AP Prohibition Act, 1995", "PA 7B r/w 8C(a)", "PA 7B r/w 8C"),
])
def test_every_spelling_gives_one_pattern(cell, pattern, base):
    P = parse(cell)
    assert P.pattern == pattern and P.pattern_base == base and not P.unparsed


def test_8a_clause_versus_section_8A_is_decided_by_the_statute_text():
    clause = parse("u/s 7 r/w 8(a) of AP Prohibition Act, 1995").citations[1]
    assert (clause.base, clause.clauses, clause.ambiguous) == ("8", ["a"], True)          # consumption: clause (a) of s.8
    lettered = parse("u/s 7-B r/w 8-A of AP Prohibition Act, 1995").citations[1]
    assert (lettered.base, lettered.clauses, lettered.ambiguous) == ("8A", [], False)
    by_partner = parse("u/s - r/w 7 (B) r/w 8(B) of AP Prohibition Act, 1995").citations
    assert [c.base for c in by_partner] == ["7B", "8B"] and by_partner[1].ambiguous       # 8B punishes 7B (verified text)
    assert parse("u/s - r/w 7 (a) of AP Prohibition Act, 1995").citations[0].base == "7A"   # s.7 has no clauses; s.7A exists


def test_rules_and_orders_are_listed_not_resolved():
    P = parse("u/s 34(a) r/w 34(1)(i) of AP Excise Act, 1968 & Rule 13 of The Andhra Pradesh Excise (Import, Export and Transport of Indian Made Foreign "
              "Liquor and Forieng Liquor - Permits) Rules, 2005")
    assert P.pattern_base == "EA 34" and [r["family"] for r in P.rules] == ["IMFL import, export and transport permit rules, 2005"]
    assert P.rules[0]["status"] == "not supplied" and "+ IMFL" in P.pattern
    P = parse("u/s 41 r/w 31(1)(b) of AP Excise Act, 1968 & Rule 40 of The Andhra Pradesh Excise (Grant of License of selling by Shops and Conditions of License) Rules, 2024")
    assert P.rules[0]["family"].startswith("Shop licence rules") and [c.in_index for c in P.citations] == [False, False]
    P = parse("u/s - r/w Rule 27(1) of the Andhra Pradesh Excise (Grant of Licence to Sell Toddy, Conditions of Licence and Tapping of Excise Trees) Rules, 2007 of AP Excise Act, 1968")
    assert not P.charges and P.rules[0]["family"] == "Toddy licence rules, 2007" and P.pattern_base == "(rules or orders only)"
    P = parse("u/s - r/w 41 r/w Rule 29 of AP Excise Act, 1968")
    assert P.pattern_base == "EA 41" and P.rules[0]["family"] == "Rule cited without naming the rules"


# ---------------------------------------------------------------------------------------------- import, persons, summary
def test_import_and_persons(store):
    con = sqlite3.connect(store["db"])
    assert con.execute("SELECT COUNT(*) FROM cases").fetchone()[0] == store["n"] == con.execute("SELECT COUNT(*) FROM register_cases").fetchone()[0]
    assert con.execute("SELECT COUNT(*) FROM cases WHERE fir_date IS NULL OR station IS NULL").fetchone()[0] == 0
    p = store["res"]["steps"]["persons"]
    # ids 900 / 901 repeat inside Eluru (same village); id 900 in Kovvuru is another village -> another person; id 4 is a placeholder
    assert p["persons_in_2plus_cases"] == 2 and p["across_stations"] == 0 and p["placeholder_entries_kept_separate"] == 10
    ph = con.execute("SELECT COUNT(DISTINCT person_id) FROM mention_links WHERE name_as_written='Test Accused-4'").fetchone()[0]
    assert ph == 10
    # every fact has its register cell (or part of it) as evidence
    assert con.execute("SELECT COUNT(*) FROM facts f LEFT JOIN evidence_spans e USING(fact_id) WHERE e.fact_id IS NULL").fetchone()[0] == 0
    f = con.execute("SELECT e.text FROM facts f JOIN evidence_spans e USING(fact_id) WHERE f.field='person' LIMIT 1").fetchone()[0]
    assert f.startswith("A-1 -") and "Test Accused-" in f


def test_summary_states_the_register_date_and_sections(store):
    S = store["S"]
    hq = S.demo_user("hq")
    for c in S.list_cases(hq, limit=100)["items"]:
        for lang in ("en", "te"):
            text = " ".join(x["text"] for x in S.get_case(hq, c["case_id"], lang)["summary"])
            assert "not on record" not in text and "not parsed" not in text and "not stated" not in text and "?" not in text
    one = S.get_case(hq, S.list_cases(hq, q="ELR")["items"][0]["case_id"])
    assert "2026" in one["summary"][0]["text"] and "Sec. 7B, 8B A.P. Prohibition Act" in one["summary"][0]["text"] and one["summary"][0]["fact_ids"]


# ---------------------------------------------------------------------------------------------- store selection and roles
def test_register_store_switches_users_and_jurisdictions(store):
    S = store["S"]
    info = S.store_info()
    assert info["is_register"] and "pseudonymised" in info["label"] and "masked" in info["label"]
    assert set(S.DEMO_USERS) == {"hq", "ds_eluru", "ds_east_godavari", "si_elr", "si_nzd", "si_kvu"} and S.default_user().startswith("si_")
    with pytest.raises(ValueError, match="pending"):
        S.make_user("CI", "Eluru")
    hq, ds, si = S.demo_user("hq"), S.demo_user("ds_eluru"), S.demo_user("si_elr")
    assert (S.list_cases(hq)["total"], S.list_cases(ds)["total"], S.list_cases(si)["total"]) == (store["n"], 47, 37)


def test_select_store_env(store, monkeypatch):
    S = store["S"]
    monkeypatch.setenv("UFIR_STORE", str(store["db"]))
    assert S.select_store()["mode"] == "register"
    monkeypatch.setenv("UFIR_STORE", "/nonexistent/store.db")
    with pytest.raises(FileNotFoundError):
        S.select_store()
    monkeypatch.setenv("UFIR_STORE", str(store["db"]))
    S.select_store()


def test_no_leak_across_stations(store):
    S = store["S"]
    si, hq = S.demo_user("si_elr"), S.demo_user("hq")
    other = [c["case_id"] for c in S.list_cases(hq, limit=200)["items"] if not si.sees(c["case_id"])]
    assert len(other) == 12
    for cid in other:
        for fn in (S.get_case, S.get_facts, S.get_legal):
            r = fn(si, cid)
            assert r.get("restricted") and set(r) <= {"restricted", "district", "message", "message_te"}
    assert S.register_summary(si, "offence", station="NZD").get("restricted")
    o = S.overview(si)
    assert o["total"]["cases"] == 37 and [r["key"] for r in o["by_station"]] == ["Eluru"] and o["base_rate"] == {}
    assert all(set(c["stations"]) <= {"ELR"} for c in o["hotspots"]["clusters"])
    assert {s["station_code"] for s in o["consistency"]["stations"]} <= {"ELR"}
    text = json.dumps(o)
    assert "Nuzvid" not in text and "Kovvuru" not in text and not any(c in text for c in other)


# ---------------------------------------------------------------------------------------------- hotspots and consistency
def test_ranking_puts_the_recent_cluster_above_the_larger_old_one(store):
    S = store["S"]
    r = S.ranked_hotspots(S.demo_user("hq"))
    assert r["total"] == 2
    first, second = r["clusters"]
    assert (first["stations"], first["n_cases"], first["n_recent"]) == (["ELR"], 6, 6)
    assert (second["stations"], second["n_cases"], second["n_recent"]) == (["NZD"], 10, 0) and first["priority"] > second["priority"]
    assert r["params"]["eps_km"] == 1.0 and r["params"]["min_cases"] == 5 and r["params"]["half_life_days"] == 180
    from src.hotspots.ranking import rank_clusters, register_points
    by_count = rank_clusters(register_points(sqlite3.connect(store["db"])), by="count")
    assert by_count[0]["n_cases"] == 10


def test_consistency_view_is_for_review_not_an_error(store):
    S = store["S"]
    v = S.consistency_view(S.demo_user("hq"))
    idl = [p for p in v["practice"] if p["offence_type"] == "Illicitly Distilled - Liquor"]
    assert idl[0]["pattern"] == "PA 7B r/w 8B" and idl[0]["cases_2025"] == 30
    diff = [s for s in v["stations"] if s["differs"]]
    assert [(s["station"], s["top_pattern"], s["overall_pattern"]) for s in diff] == [("Nuzvid", "PA 7A r/w 8", "PA 7B r/w 8B")]
    assert "not an error" in v["note"]
    assert S.consistency_view(S.demo_user("si_elr"))["stations_differing"] == 0
    nz = S.list_cases(S.demo_user("si_nzd"))["items"][0]["case_id"]
    lg = S.get_legal(S.demo_user("si_nzd"), nz)
    assert lg["charged"]["charged_section_level"] == "PA 7A r/w 8" and lg["charged"]["practice_2025"][0]["pattern"] == "PA 7B r/w 8B"
    assert lg["flags"] == []                                    # 10 of 41 cases (24%) is a station practice, not a rare charge
    odd = sqlite3.connect(store["db"]).execute("SELECT case_id FROM register_cases WHERE nature LIKE 'Illicit%' AND charge_base='EA 34'").fetchone()[0]
    fl = S.get_legal(S.demo_user("si_elr"), odd)["flags"]
    assert [f["type"] for f in fl] == ["charged_differently_from_common_practice"] and "not an error" in fl[0]["text_en"]


# ---------------------------------------------------------------------------------------------- Ask u-FIR
@pytest.mark.parametrize("q, intent", [
    ("how many cases in my station in 2026", "register_counts"), ("cases by offence type in 2025", "register_counts"),
    ("how many litres were seized by station in 2025", "register_seizures"), ("ID liquor seized in 2026", "register_seizures"),
    ("top hotspots in my jurisdiction", "top_hotspots"), ("how is illicitly distilled liquor charged", "charging_practice"),
    ("repeat offenders in my jurisdiction", "repeat_offenders"), ("sections suggested for ELR_2026_1001", "sections_for_case"),
])
def test_register_questions_are_recognised_scoped_and_logged(store, q, intent):
    S = store["S"]
    from src.chat import assistant as A
    si = S.demo_user("si_elr")
    con = sqlite3.connect(store["db"])
    before = con.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0]
    a = A.answer(si, q)
    assert a["intent"] == intent and a["lines"] and all(si.sees(c) for c in a["sources"]["cases"])
    assert "Nuzvid" not in json.dumps(a["items"]) and "Kovvuru" not in json.dumps(a["items"])
    assert con.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0] == before + 1 and a["audit_seq"]


def test_si_totals_are_the_station_only_and_other_station_is_refused(store):
    S = store["S"]
    from src.chat import assistant as A
    si, hq = S.demo_user("si_elr"), S.demo_user("hq")
    a = A.answer(si, "how many cases by year", log=False)
    assert sum(r["cases"] for r in a["items"]) == 37
    assert sum(r["cases"] for r in A.answer(hq, "how many cases by year", log=False)["items"]) == store["n"]
    r = A.answer(si, "how many cases in Nuzvid in 2025", log=False)
    assert not r["items"] and r["restricted"]
    four = A.answer(si, "sections suggested for NZD_2025_1007", log=False)       # a 4-digit crime number in another station
    assert four["intent"] == "sections_for_case" and four["restricted"] and not four["items"]


def test_typed_phone_or_vehicle_number_is_masked_in_the_audit_log(store):
    S = store["S"]
    from src.chat import assistant as A
    from src.audit.log import verify_chain
    a = A.answer(S.demo_user("hq"), "who is linked to vehicle AP07BX4521 phone 9876543210")
    con = sqlite3.connect(store["db"])
    row = con.execute("SELECT before_json FROM audit_log WHERE seq=?", (a["audit_seq"],)).fetchone()[0]
    assert "4521" not in row and "9876543210" not in row and M.VEHICLE in row
    assert verify_chain(con)["ok"]


def test_search_by_pseudonymised_id(store):
    S = store["S"]
    r = S.search_persons(S.demo_user("si_elr"), "Test Accused-900")
    assert len(r["persons"]) == 1 and r["persons"][0]["n_cases_in_scope"] == 3 and r["label"] == "pseudonymised records"
    assert len(S.search_persons(S.demo_user("hq"), "Test Accused-900")["persons"]) == 2        # same id, another village: another person


# ---------------------------------------------------------------------------------------------- P14: Telugu labels, offline map, demo store
def test_register_pages_have_both_languages_and_an_offline_map(store):
    import re
    from src.ui import register_pages as RP
    for key, (en, te) in RP.T.items():
        assert en and re.search("[\u0C00-\u0C7F]", te), key
        assert set(re.findall(r"\{(\w+)\}", en)) == set(re.findall(r"\{(\w+)\}", te)), key
    S = store["S"]
    hq = S.demo_user("hq")
    fig = RP.offline_figure(S.ranked_hotspots(hq)["clusters"], RP._stations_in_scope(S, hq), "test")     # no network involved
    assert len(fig.axes[0].collections) == 2 and len(fig.axes[0].texts) >= 2
    from src.ui.i18n import T
    for k in ("legal_show_all", "legal_counts", "charged_title", "charged_practice", "register_footer", "dept_register", "p_overview"):
        assert re.search("[\u0C00-\u0C7F]", T[k][1])


def test_charging_sections_are_a_small_part_of_the_suggestions(store):
    S = store["S"]
    si = S.demo_user("si_elr")
    lg = S.get_legal(si, S.list_cases(si, q="ELR_2026")["items"][0]["case_id"])
    charging = [s for s in lg["suggestions"] if s["tier"] == "core" and s["role"] in ("prohibition", "penalty")]
    assert 0 < len(charging) < len(lg["suggestions"]) and lg["charged"]["practice_2025"]


def test_demo_store_copy_is_exact_and_head_is_read_only(store, tmp_path):
    from src.register import demo_store as D
    D._copy(store["db"], tmp_path / "frozen.db")
    assert (tmp_path / "frozen.db").read_bytes() == store["db"].read_bytes()
    before = store["db"].stat().st_mtime
    h = D.head(tmp_path / "frozen.db")
    assert h["chain_ok"] and h["cases"] == store["n"] and h["audit_rows"] == h["head_seq"]
    assert D.head(store["db"])["head_hash"] == h["head_hash"] and store["db"].stat().st_mtime == before
    case = D.pick_demo_case(tmp_path / "frozen.db", "ELR")        # chosen by rule; the invented workbook may hold no qualifying case
    assert case is None or case["case_id"].startswith("ELR_2026_")
