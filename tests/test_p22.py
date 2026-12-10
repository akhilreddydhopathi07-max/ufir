"""P22: reports, lists and exports, the weekly digest, new Ask u-FIR types, API endpoints, incremental import and the AI
components page - on invented rows only (the invented register of test_p18). No test data is read here."""
import csv
import datetime as dt
import hashlib
import io
import json
import os
import pathlib
import re
import shutil
import sqlite3
import sys
import zipfile

import pytest

from src.insights import registry
from test_p18 import HEAD3, IDL, _rows, case, reg  # noqa: F401  (invented Case builder and invented register)

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
D = dt.date
P22 = ("scorecard", "monthly_report", "digest", "ask_insights", "exports", "incremental_import", "ai_components", "next_drawing")


def _head(reg_):
    con = sqlite3.connect(reg_["db"])
    n = con.execute("SELECT MAX(seq) FROM audit_log").fetchone()[0]
    con.close()
    return n


def test_p22_switches(monkeypatch):
    assert set(P22) <= set(registry.active())
    monkeypatch.setenv("UFIR_FEATURES_OFF", "exports,digest")
    assert not registry.enabled("exports") and not registry.enabled("digest") and registry.enabled("scorecard")


# ------------------------------------------------------------------------------------------------ lists and exports
def test_every_list_is_scoped_and_shaped(reg):  # noqa: F811
    from src.reports import lists as L
    S, si, nzd, hq = reg["S"], reg["si"], reg["nzd"], reg["hq"]
    h0 = _head(reg)
    assert len(L.names()) == 24
    for n in L.names():
        r = S.insight_list(hq, n, lang="te")
        assert "rows" in r and len(r["columns"]) == len(r["keys"]) and all(len(x) == len(r["keys"]) for x in r["rows"]), n
        assert re.search("[ఀ-౿]", r["title"]), n
        mine = S.insight_list(nzd, n)
        if L.LISTS[n][2]:
            assert mine.get("restricted") and "rows" not in mine, n                 # HQ only stays HQ only
        else:
            assert all(c.startswith("NZD_") for c in mine["case_ids"]), n
            if "c_station" in mine["keys"]:
                assert {x[mine["keys"].index("c_station")] for x in mine["rows"]} <= {"Nuzvid"}, n
        out = S.insight_list(nzd, n, station="ELR")                                 # another station: the stub and nothing else
        assert out.get("restricted") and "rows" not in out and set(out) <= {"restricted", "district", "message", "message_te"}, n
    assert len(S.insight_list(si, "pending")["rows"]) == 2 and len(S.insight_list(si, "bottle_count")["rows"]) == 1
    assert S.insight_list(hq, "nope").get("error") and L.guard(si, district="Krishna")["restricted"] and L.guard(hq, district="Eluru") is None
    assert _head(reg) == h0                                                          # reading a list writes nothing


def test_export_cells_are_masked_and_never_formulas():
    from src.reports import export as X
    assert X.clean("=SUM(A1)") == "'=SUM(A1)" and X.clean("+91") == "'+91" and X.clean("-x") == "'-x" and X.clean("@a") == "'@a"
    assert X.clean(-3.5) == -3.5 and X.clean(7) == 7 and X.clean(None) == "" and X.clean(True) == "yes"
    assert "9876543210" not in X.clean("call 9876543210 now") and "AP05AB1234" not in X.clean("bike AP05AB1234 seized").replace(" ", "")
    lst = {"name": "pending", "title": "Pending arrests", "columns": ["Cr. No.", "Note"], "rows": [["1/2026", "=1+1"], ["2/2026", "phone 9876543210"]], "note": "n", "scope": "X", "as_of": "2026-01-01"}
    c = X.render(lst, "csv")
    text = c["data"].decode("utf-8-sig")
    assert c["data"][:3] == b"\xef\xbb\xbf" and "accused pseudonymised" in text and "For review" in text and "'=1+1" in text and "9876543210" not in text
    x = X.render(lst, "xlsx")
    openpyxl = pytest.importorskip("openpyxl")
    ws = openpyxl.load_workbook(io.BytesIO(x["data"])).active
    vals = [[c.value for c in row] for row in ws.iter_rows()]
    assert vals[0][0] == "Pending arrests" and ["Cr. No.", "Note"] in vals and ["1/2026", "'=1+1"] in vals and x["rows"] == 2
    assert all(c.data_type != "f" for row in ws.iter_rows() for c in row)           # no cell is a formula


def test_export_writes_one_audit_entry_with_counts_only(reg, monkeypatch):  # noqa: F811
    S, si, nzd = reg["S"], reg["si"], reg["nzd"]
    h0 = _head(reg)
    e = S.export_list(si, "habitual", "csv")
    assert e["audit_seq"] == h0 + 1 and _head(reg) == h0 + 1 and e["filename"] == "ufir_habitual.csv" and "Test Accused-900" in e["data"].decode("utf-8-sig")
    con = sqlite3.connect(reg["db"])
    ot, oid, after, scope = con.execute("SELECT object_type, object_id, after_json, scope_stations FROM audit_log WHERE seq = ?", (h0 + 1,)).fetchone()
    con.close()
    assert (ot, oid) == ("export", "habitual:csv") and json.loads(after) == {"list": "habitual", "format": "csv", "rows": 1, "columns": 6, "station": None, "district": None}
    assert "Accused" not in after and json.loads(scope) == ["ELR"]
    assert S.export_list(nzd, "pending", "xlsx", station="ELR").get("restricted") and S.export_list(si, "unit_yield").get("restricted")
    assert S.export_list(si, "pending", "pdf").get("error") and _head(reg) == h0 + 1                # refusals write nothing
    monkeypatch.setenv("UFIR_FEATURES_OFF", "exports")
    assert S.export_list(si, "pending").get("error") and _head(reg) == h0 + 1


def test_movement_export_never_writes_a_route_under_five(reg, monkeypatch):  # noqa: F811
    from src.insights import views19 as W
    from src.reports import lists as L
    fake = {"flows": [{"from": "A", "to": "B", "entries": 7, "cases": ["x"] * 6, "top_nature": IDL}, {"from": "C", "to": "D", "entries": 4, "cases": ["y"], "top_nature": IDL}],
            "entries": 20, "moved": 11, "moved_pct": 55.0, "min_flow": 5}
    monkeypatch.setattr(W, "movement", lambda u, s=None, d=None: fake)
    r = L.get(reg["hq"], "movement")
    assert [x[:3] for x in r["rows"]] == [["A", "B", 7]]


# ------------------------------------------------------------------------------------------------ scorecard
def test_scorecard_counts_one_station_and_ranks_no_station(reg):  # noqa: F811
    S, si, nzd, hq = reg["S"], reg["si"], reg["nzd"], reg["hq"]
    h0 = _head(reg)
    d = S.station_scorecard(si, "ELR")
    assert d["station"] == "Eluru" and d["cases"]["total"] == 9 and [y["cases"] for y in d["cases"]["by_year"]] == [1, 8]
    assert d["pending"]["named"] == 1 and d["pending"]["placeholder_only"] == 1 and d["pending"]["over_365"] == 1
    assert d["no_accused"] == {"cases": 1, "with_lead": 1} and d["checks"]["quantity"] == 1 and d["checks"]["litres_equal_bottle_count"] == 1 and d["checks"]["substance"] == 1
    assert d["charging"]["by_offence"][0]["patterns"][0]["cases"] >= 1 and d["where_next"]["rows"][0]["rank"] == 1 and "does not compare" in d["note"]
    assert S.station_scorecard(hq, "ELR")["cases"] == d["cases"]                     # HQ and the station officer see the same counts
    flat = json.dumps(d)
    assert not re.search(r'"(score|grade|rank_among|percentile|rating)"', flat) and "Test Accused" not in flat
    assert S.station_scorecard(nzd, "ELR").get("restricted") and S.station_scorecard(hq, "ZZZ") == {"error": "not found"}
    assert [s["station"] for s in S.scorecard_stations(hq)] == ["Eluru", "Nuzvid"] and [s["code"] for s in S.scorecard_stations(nzd)] == ["NZD"]
    assert _head(reg) == h0


# ------------------------------------------------------------------------------------------------ digest
def test_digest_rules_on_invented_rows():
    from src.insights.data import Accused
    from src.reports import digest as DG
    assert [DG.crossed(a) for a in (89, 90, 96, 97, 180, 186, 187, 365, 371, 372, 1000)] == [None, 90, 90, None, 180, 180, None, 365, 365, None, None]
    old = [case(f"AAA_{i}", D(2026, 1, 1) + dt.timedelta(days=i), locality=f"Village{i % 3}, Mandal") for i in range(9)]
    new = [case(f"AAA_n{i}", D(2026, 3, 28) + dt.timedelta(days=i), locality="Newpalli, Mandal") for i in range(4)]
    got = DG.entered(old + new, D(2026, 3, 27), D(2026, 4, 3), "decay", top=3)
    assert [r["label"] for r in got] == ["Newpalli, Mandal"] and DG.entered(old, D(2026, 3, 27), D(2026, 4, 3), "decay", top=3) == []
    row = lambda p, c, d_: {"person_id": p, "case_id": c, "date": d_, "nature": IDL, "station_code": "AAA"}      # noqa: E731
    rows = [row("p1", f"c{i}", d_) for i, d_ in enumerate(["2026-01-01", "2026-02-01", "2026-03-01", "2026-04-01"])]
    rows += [row("p2", f"d{i}", d_) for i, d_ in enumerate(["2026-01-05", "2026-02-05", "2026-03-30"])]
    cases_, joined = DG.repeat_news(rows, D(2026, 3, 27))
    assert [r["case_id"] for r in cases_] == ["c3"] and joined == 1                  # p1 was on the list before the week; p2 joined in it
    assert isinstance(Accused, type)


def test_digest_is_scoped_and_writes_nothing(reg):  # noqa: F811
    S, nzd, hq = reg["S"], reg["nzd"], reg["hq"]
    h0 = _head(reg)
    d = S.weekly_digest(hq)
    assert d["week"] == {"from": "2026-08-26", "to": "2026-09-01"} and set(d["counts"]) == {"spikes", "entered", "repeat_cases", "repeat_joined", "pending_crossed"}
    assert S.weekly_digest(nzd, station="ELR").get("restricted") and S.weekly_digest(nzd)["scope"] == nzd.jurisdiction
    assert all(r["case_id"].startswith("NZD_") for r in (S.weekly_digest(nzd)["pending"] or {}).get("rows", []))
    assert _head(reg) == h0


# ------------------------------------------------------------------------------------------------ monthly report
def test_monthly_report_counts_only_one_audit_entry(reg):  # noqa: F811
    from src.forms.docx_fill import docx_text
    S, si, nzd, hq = reg["S"], reg["si"], reg["nzd"], reg["hq"]
    h0 = _head(reg)
    p = S.monthly_report_preview(si, "2026-07", station="ELR")
    assert p["total"] == {"this": 4, "prev": 1, "year_ago": 0} and p["no_accused"] == 1 and p["checks"] == {"quantity": 1, "bottle": 1, "substance": 1}
    assert p["stations"] is None and S.monthly_report_preview(hq, "2026-07", district="Eluru")["stations"][0]["station"] == "Eluru"      # name order, not a ranking
    assert S.monthly_report_preview(si, "2026-7").get("error") and S.monthly_report_preview(nzd, "2026-07", station="ELR").get("restricted") and _head(reg) == h0
    r = S.monthly_report(si, "2026-07", station="ELR")
    text = docx_text(r["docx"])
    assert r["audit_seq"] == h0 + 1 and _head(reg) == h0 + 1 and r["filename"] == "ufir_monthly_ELR_2026-07.docx"
    assert "u-FIR report, not a Department form" in text and "Monthly review report" in text and "What this report does not say" in text
    assert not re.search(r"Test Accused|Sampleveedhi|\b10\d\d/2026\b", text)          # no person, no village of an accused, no crime number
    con = sqlite3.connect(reg["db"])
    ot, oid, after = con.execute("SELECT object_type, object_id, after_json FROM audit_log WHERE seq = ?", (h0 + 1,)).fetchone()
    con.close()
    assert (ot, oid) == ("ufir_report", "monthly:ELR:2026-07") and json.loads(after)["cases"] == 4 and set(json.loads(after)) == {"report", "month", "sections", "tables", "cases", "lang"}
    te = docx_text(S.monthly_report(hq, "2026-07", district="Eluru", lang="te")["docx"])
    assert "u-FIR నివేదిక, శాఖ ఫారం కాదు" in te and "స్టేషన్ వారీగా" in te
    assert S.monthly_report(nzd, "2026-07", station="ELR").get("restricted") and _head(reg) == h0 + 2
    from src.reports import monthly as MR
    for k, (en, t_) in MR.T.items():
        assert re.search("[ఀ-౿]", t_), k


# ------------------------------------------------------------------------------------------------ Ask u-FIR
def test_question_set_is_recognised_and_controls_are_unchanged(reg):  # noqa: F811
    from src.chat import assistant as A
    from src.chat import insight_questions as IQ
    d = json.loads((ROOT / "data" / "ask" / "questions_p22.json").read_text(encoding="utf-8"))
    ph = {"case_arrested": reg["ids"][1], "case_no_accused": reg["ids"][4], "case_other_station": reg["ids"][10]}
    assert len(d["questions"]) == 147 and {x["expect"] for x in d["questions"]} == set(IQ.RULES) | {"rule_lookup"}
    for x in d["questions"]:
        assert A.parse(x["q"].format(**ph) if "{" in x["q"] else x["q"]).intent == x["expect"], x["q"]
    for c in d["controls"]:
        assert A.parse(c["q"].format(**ph) if "{" in c["q"] else c["q"]).intent == c["expect"], c["q"]   # the type the parser gave before P22
    for k in IQ.RULES:
        assert re.search("[ఀ-౿]", IQ.LABEL[k][1]) and IQ.EXAMPLES[k] and k in IQ.FEATURE


def test_new_answers_are_scoped_logged_and_name_no_one_in_the_log(reg, monkeypatch):  # noqa: F811
    from src.chat import assistant as A
    S, si, nzd, hq = reg["S"], reg["si"], reg["nzd"], reg["hq"]
    ids = reg["ids"]
    h0 = _head(reg)
    a = A.answer(si, "pending arrests in my station", "en")
    assert a["intent"] == "pending_arrests" and a["audit_seq"] == h0 + 1 and "2 cases with an arrest pending" in a["lines"][0] and set(a["sources"]["cases"]) == {ids[8], ids[9]}
    a = A.answer(si, "12 నెలల్లో మూడు లేదా అంతకంటే ఎక్కువ కేసుల్లో ఉన్న నిందితులు ఎవరు", "te")
    assert a["intent"] == "habitual" and a["items"][0]["table"]["rows"][0][0].startswith("Test Accused-900") and not any("Test Accused" in ln for ln in a["lines"])
    a = A.answer(si, f"leads for {ids[4]}", "en")
    assert a["intent"] == "no_accused_leads" and "1 lead(s) for review" in a["lines"][0] and "not evidence" in a["lines"][0] and not any("Test Accused" in ln for ln in a["lines"])
    for q, intent in ((f"leads for {ids[4]}", "no_accused_leads"), (f"which forms can be prepared for {ids[1]}", "forms_for_case"), (f"how were cases like {ids[1]} charged", "charging_for_case"),
                      ("scorecard for Eluru station", "scorecard"), ("pending arrests in Eluru station", "pending_arrests"), ("yield by detecting unit", "unit_yield")):
        a = A.answer(nzd, q, "en")
        assert a["intent"] == intent and a["restricted"] and not a["items"] and not a["sources"]["cases"], q        # another station, or HQ only: the stub and nothing else
    assert A.answer(hq, "yield by detecting unit")["items"] and A.answer(hq, "naa station scorecard chupinchu")["slots"].get("needs") == "station"
    assert A.answer(si, "naa station scorecard chupinchu")["slots"]["station"] == "ELR"
    a = A.answer(si, "ee vaaram emi marindi", "te")
    assert a["intent"] == "digest" and re.search("[ఀ-౿]", a["title"]) and len(a["lines"]) == 6
    assert A.parse("ఎక్సైజ్ చట్టం సెక్షన్ 34 పాఠ్యం చూపించు").slots["query"] == "Excise Act section 34 text చూపించు"      # Telugu, read in its English form
    assert A.answer(hq, "ఎక్సైజ్ చట్టం సెక్షన్ 34 పాఠ్యం చూపించు", "te")["intent"] == "rule_lookup" and A.parse("excise chattam section 34 paathyam chupinchu").intent == "rule_lookup"
    con = sqlite3.connect(reg["db"])
    logged = " ".join(r[0] for r in con.execute("SELECT after_json FROM audit_log WHERE seq > ?", (h0,)))
    con.close()
    assert "Test Accused" not in logged
    monkeypatch.setenv("UFIR_FEATURES_OFF", "ask_insights")
    assert A.parse("spike alerts").intent != "spikes"
    monkeypatch.setenv("UFIR_FEATURES_OFF", "spikes")
    assert A.parse("spike alerts").intent != "spikes" and A.parse("manufacturing belts").intent == "belts"


# ------------------------------------------------------------------------------------------------ API
def test_api_endpoints_are_documented_scoped_and_log_once(reg):  # noqa: F811
    pytest.importorskip("httpx")
    from fastapi.testclient import TestClient
    from src.api.main import app                             # importing the app selects the default store ...
    reg["S"].configure(reg["db"])                            # ... so point the service back at the invented register
    c, ids = TestClient(app), reg["ids"]
    ELR, NZD, HQ = {"X-Role": "SI", "X-Jurisdiction": "ELR"}, {"X-Role": "SI", "X-Jurisdiction": "NZD"}, {"X-Role": "HQ"}
    paths = app.openapi()["paths"]
    want = ["/insights/status", "/lists", "/lists/{name}", "/exports/{name}", "/review/pending-arrests", "/review/no-accused", "/cases/{case_id}/leads", "/review/repeat-accused",
            "/review/quantity", "/review/substance", "/review/shared-coordinates", "/review/register-health", "/patterns/where-next", "/patterns/belts", "/patterns/movement",
            "/patterns/groups", "/patterns/words/{kind}", "/patterns/unit-yield", "/patterns/spikes", "/patterns/spikes/cases", "/charging/unusual", "/cases/{case_id}/charging",
            "/rules/search", "/cases/{case_id}/forms", "/cases/{case_id}/forms/{form}/preview", "/cases/{case_id}/forms/{form}", "/forms/destruction/preview", "/forms/destruction",
            "/cases/{case_id}/case-file", "/cases/{case_id}/checklist", "/reports/scorecard", "/reports/scorecard/{station}", "/reports/monthly", "/reports/digest", "/ai-components"]
    for p in want:
        assert p in paths and all(op.get("summary") for op in paths[p].values()), p
    h0 = _head(reg)
    for url in ("/review/pending-arrests", "/review/no-accused", "/review/repeat-accused", "/review/quantity", "/review/substance", "/review/shared-coordinates", "/review/register-health",
                "/patterns/where-next", "/patterns/where-next?kind=cell", "/patterns/belts", "/patterns/movement", "/patterns/groups", "/patterns/words/brand", "/patterns/spikes",
                "/charging/unusual", f"/cases/{ids[1]}/charging", f"/cases/{ids[4]}/leads", f"/cases/{ids[1]}/forms", f"/cases/{ids[1]}/forms/fir/preview",
                f"/cases/{ids[1]}/forms/remand/preview?accused=1", f"/cases/{ids[1]}/checklist", "/reports/scorecard", "/reports/scorecard/ELR", "/reports/monthly?month=2026-07&station=ELR",
                "/reports/digest", "/ai-components", "/lists", "/lists/pending", "/insights/status", "/rules/search?q=section 34 of the Excise Act"):
        assert c.get(url, headers=ELR).status_code == 200, url
        if "ELR" in url or ids[1] in url or ids[4] in url:
            r = c.get(url, headers=NZD)
            assert r.status_code == 403 and set(r.json()) <= {"restricted", "district", "message", "message_te"}, url
    for url in ("/review/pending-arrests?station=ELR", "/patterns/belts?station=ELR", "/charging/unusual?station=ELR", "/reports/digest?station=ELR", "/lists/pending?station=ELR",
                "/review/quantity?district=Krishna"):
        assert c.get(url, headers=NZD).status_code == 403, url
    assert c.get("/patterns/unit-yield", headers=ELR).status_code == 403 and c.get("/patterns/unit-yield", headers=HQ).status_code == 200
    assert c.get("/patterns/words/source", headers=HQ).status_code == 404 and c.get("/reports/scorecard/ZZZ", headers=HQ).status_code == 404
    assert c.get("/reports/monthly?month=2026-7&station=ELR", headers=ELR).status_code == 400
    assert _head(reg) == h0                                                          # every GET wrote nothing
    n = 0
    for url, kind in ((f"/cases/{ids[1]}/forms/fir", "wordprocessingml"), (f"/cases/{ids[1]}/forms/remand?accused=1", "wordprocessingml"), (f"/cases/{ids[1]}/case-file", "zip"),
                      ("/reports/monthly?month=2026-07&station=ELR", "wordprocessingml"), ("/exports/pending?format=xlsx", "spreadsheetml"), ("/exports/pending?format=csv", "csv"),
                      ("/forms/destruction?station=ELR&start=2026-01-01&end=2026-12-31", "wordprocessingml")):
        r = c.post(url, headers=ELR)
        n += 1
        assert r.status_code == 200 and kind in r.headers["content-type"] and int(r.headers["x-audit-seq"]) == h0 + n and "attachment" in r.headers["content-disposition"], url
        other = c.post(url + ("&station=ELR" if "/exports/" in url else ""), headers=NZD)          # NZD asking for ELR's document
        n += other.status_code == 200
        assert other.status_code == 403, url
    assert c.post("/exports/unit_yield", headers=ELR).status_code == 403 and _head(reg) == h0 + n       # one entry per document; refusals write nothing


def test_scope_sweep_finds_no_leak_and_can_find_one(reg):  # noqa: F811
    import p22_scope_check as SC
    S = reg["S"]
    out = SC.run(S)
    assert out["users"] == 3 and out["checks"] > 400 and out["leaks"] == 0 and out["accused_names_scanned_for"] >= 5, out["leak_list"][:5]
    f = out["files_scanned"]
    assert f["exports"] > 50 and f["reports"] >= 5 and f["with_phone"] == 0 and f["with_vehicle"] == 0 and f["reports_with_accused_name"] == 0
    nzd = reg["nzd"]                                                                 # the checker itself must notice a leak
    assert SC.outside({"rows": [{"case_id": reg["ids"][1]}]}, nzd, S) and SC.outside({"station_code": "ELR"}, nzd, S) and SC.outside({"x": [{"station": "Eluru"}]}, nzd, S)
    assert SC.outside({"keys": ["c_station"], "rows": [["Eluru"]]}, nzd, S) and not SC.outside({"case_id": reg["ids"][10], "station": "Nuzvid"}, nzd, S)
    assert not SC.is_stub({"restricted": True, "rows": [1]}) and SC.is_stub(S.restricted("Eluru", nzd))
    assert SC.PHONE.search("ph 9876543210") and SC.VEHICLE.search("AP 05 AB 1234") and "Hello" in SC._text(b"Hello")


# ------------------------------------------------------------------------------------------------ incremental import
def _xlsx(path, rows):
    openpyxl = pytest.importorskip("openpyxl")
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["TEST DATA (invented for unit tests)"]); ws.append([None]); ws.append(HEAD3); ws.append([None] * 17)
    for r in rows:
        ws.append(r)
    ws.append(["\xa0"] * 6 + ["Total:-"] + ["\xa0"] * 4 + [str(sum(r[11] for r in rows)), "0", "0", "0", "\xa0", "\xa0"])
    wb.save(path)


def test_incremental_import_on_an_invented_file(reg, tmp_path):  # noqa: F811
    from src.register import incremental as INC
    db = tmp_path / "work.db"
    shutil.copy(reg["db"], db)
    same = tmp_path / "same.xlsx"
    _xlsx(same, _rows())
    sha = lambda: hashlib.sha256(db.read_bytes()).hexdigest()                        # noqa: E731
    before = sha()
    rep = INC.apply(same, db, report_path=tmp_path / "r0.json")
    assert rep["cases"] == {"new": 0, "changed": 0, "unchanged": 11, "missing": 0} and rep["to_do"] == [] and sha() == before       # the same file changes nothing
    rows = _rows()
    rows[5][11] = 2.5                                                                # row 6: litres changed
    del rows[6]                                                                      # row 7 is missing from the newer file
    new = list(rows[0])
    new[0], new[2] = 99, "1099/2026\n20-09-2026"                                     # a new case
    rows.append(new)
    newer = tmp_path / "newer.xlsx"
    _xlsx(newer, rows)
    dry = INC.apply(newer, db, dry_run=True, report_path=tmp_path / "r1.json")
    assert dry["cases"] == {"new": 1, "changed": 1, "unchanged": 9, "missing": 1} and dry["applied"] is False and dry["changed_columns"] == {"litres": 1} and sha() == before
    rep = INC.apply(newer, db, rebuild=True, report_path=tmp_path / "r2.json")
    assert rep["applied"] and rep["by_station"]["ELR"] == {"new": 1, "changed": 1, "unchanged": 7, "missing": 1} and rep["rebuilt"][-1] == "insights" and rep["to_do"] == []
    text = (tmp_path / "r2.json").read_text()
    assert not re.search(r"Test Accused|Sampleveedhi|ELR_20|1099/2026", text)         # counts only: no case number, name or place
    con = sqlite3.connect(db)
    assert con.execute("SELECT count(*) FROM register_cases").fetchone()[0] == 12     # the missing case is kept
    assert con.execute("SELECT litres FROM register_cases WHERE case_id = ?", (reg["ids"][6],)).fetchone()[0] == 2.5
    ot, after = con.execute("SELECT object_type, after_json FROM audit_log WHERE object_type = 'register_import'").fetchone()
    assert json.loads(after) == {"new": 1, "changed": 1, "unchanged": 9, "missing": 1}
    from src.audit.log import verify_chain
    assert verify_chain(con)["ok"]
    con.close()
    assert INC.apply(newer, db, report_path=tmp_path / "r3.json")["cases"] == {"new": 0, "changed": 0, "unchanged": 11, "missing": 1}   # a second run adds nothing
    for bad in (tmp_path / "ufir_demo.db", tmp_path / "ufir_demo_frozen.db", tmp_path / "UFIR_DEMO2.db", ROOT / "data" / "ufir.db"):
        with pytest.raises(ValueError):
            INC.refuse(bad)
    assert INC.main(["--xlsx", str(newer), "--db", str(tmp_path / "ufir_demo.db")]) == 2
    import src.service as S
    S.configure(reg["db"])


# ------------------------------------------------------------------------------------------------ AI components
def test_components_page_data_matches_the_metrics_files():
    from src.insights import components as CP
    d = CP.components()
    by = {c["key"]: c for c in d["components"]}
    assert len(by) == 21 and {"hotspots", "next_cell", "risen", "source", "risk"} == set(d["not_shown"])
    assert by["risk"]["status"] == "study_only" and by["source"]["status"] == "off" and by["next_cell"]["status"] == "plain_count" and by["risen"]["status"] == by["hotspots"]["status"] == "not_passed"
    for c in d["components"]:
        for f in CP.FIELDS + ("status_label",):
            assert c[f]["en"].strip() and re.search("[ఀ-౿]", c[f]["te"]), (c["key"], f)
    assert "No language model is used today" in d["statement"]["en"] and "Scanned FIRs are not processed today" in d["statement"]["en"]
    m = lambda folder, name: json.loads((ROOT / "reports" / "testdata" / folder / name).read_text(encoding="utf-8"))   # noqa: E731
    risk = m("p21_metrics", "risk_2026.json")
    assert str(risk["model"]["auc"]) in by["risk"]["result_2026"]["en"] and f"{risk['model']['positives']} people" in by["risk"]["result_2026"]["en"] and not risk["bar"]["all_met"]
    fc = {r["kind"]: r for r in m("p19_metrics", "forecast_2026.json")["results"]}
    assert f"{round(100 * fc['village']['score']['top20_hit_rate'], 1)}%" in by["next_village"]["result_2026"]["en"]
    assert f"{round(100 * fc['cell']['score']['top20_hit_rate'], 1)}%" in by["next_cell"]["result_2026"]["en"]
    em = m("p19_metrics", "forecast_2026.json")["emerging"][0]
    assert f"{em['flagged_with_a_case_next_month_pct']}%" in by["risen"]["result_2026"]["en"] and f"{em['those_with_a_case_next_month_pct']}%" in by["risen"]["result_2026"]["en"]
    b = m("p19_metrics", "belts_2026.json")["result"]
    assert f"{b['cases_pct']}%" in by["belts"]["result_2026"]["en"] and f"{b['litres_pct']}%" in by["belts"]["result_2026"]["en"]
    sp = m("p19_metrics", "spikes_2026.json")["result"]
    assert f"{sp['alert_starts']} alert starts" in by["spikes"]["result_2026"]["en"] and f"{sp['of_those_next_28_days_stayed_above_expected']} of {sp['starts_with_28_days_of_follow_up']}" in by["spikes"]["result_2026"]["en"]
    ld = m("p18_metrics", "leads_2026.json")["result"]
    assert f"{ld['recall_top10_pct']}%" in by["leads"]["result_2026"]["en"] and f"{ld['reachable_recall_top10_pct']}%" in by["leads"]["result_2026"]["en"]
    mv = m("p19_metrics", "movement.json")["result"]["all"]
    assert f"{mv['different_pct']}%" in by["movement"]["result_2026"]["en"]
    hs = m("p13_metrics", "eval.json")["hotspots_test_2026"]
    assert f"{hs['priority_half_life_180']['top_20']}%" in by["hotspots"]["result_2026"]["en"] and f"{hs['by_count']['top_20']}%" in by["hotspots"]["result_2026"]["en"]


# ------------------------------------------------------------------------------------------------ screens
st = pytest.importorskip("streamlit")
APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "ui", "app_v2.py")


def test_p22_screens_in_both_languages_log_nothing(reg, monkeypatch):  # noqa: F811
    from streamlit.testing.v1 import AppTest
    from src.ui.i18n import V2
    monkeypatch.setenv("UFIR_STORE", str(reg["db"]))
    st.cache_resource.clear(); st.cache_data.clear(); reg["S"]._SELECTED.clear()
    before = _head(reg)
    try:
        for lang in ("en", "te"):
            te = lang == "te"
            for qp in (dict(user="hq", page="reports", sec="scorecard"), dict(user="si_elr", page="reports", sec="scorecard"), dict(user="hq", page="reports", sec="monthly"),
                       dict(user="si_nzd", page="reports", sec="monthly"), dict(user="hq", page="reports", sec="digest"), dict(user="si_elr", page="reports", sec="digest"),
                       dict(user="hq", page="components"), dict(user="si_elr", page="components"), dict(user="hq", page="patterns", sec="next"), dict(user="si_elr", page="checks", sec="pending"),
                       dict(user="si_elr", page="ask")):
                at = AppTest.from_file(APP, default_timeout=120)
                for k, v in dict(qp, lang=lang).items():
                    at.query_params[k] = v
                at.run()
                assert not at.exception, (qp, lang, [str(e.value)[:300] for e in at.exception])
                text = " ".join(m.value for m in at.markdown) + " ".join(c.value for c in at.caption) + " ".join(i.value for i in at.info)
                if qp["page"] == "reports":
                    assert V2["rp_intro"][te] in text
                if qp.get("sec") == "scorecard":
                    assert V2["sc_note"][te] in text and V2["sc_charging"][te] in text
                if qp.get("sec") == "monthly":
                    assert V2["mr_note"][te] in text and V2["mr_preview"][te] in text
                if qp.get("sec") == "digest":
                    assert V2["dg_note"][te] in text and "2026-08-26" in text
                if qp["page"] == "components":
                    assert ("No language model is used today" in text or "భాషా నమూనా (LLM) వాడటం లేదు" in text) and V2["ai_never"][te] in text
                if qp.get("sec") == "next":
                    assert V2["nx_draw_note"][te] in text
                if qp["page"] == "ask":
                    assert V2["ask_p22_hint"][te] in text
        assert _head(reg) == before                                                  # page views write nothing
    finally:
        st.cache_resource.clear(); st.cache_data.clear(); reg["S"]._SELECTED.clear()


def test_every_p22_string_has_telugu_and_the_sheet_lists_it():
    from src.ui.i18n import V2
    new = [k for k in V2 if k.startswith(("rp_", "sc_", "mr_", "dg_", "ex_", "ai_")) or k in ("nav_reports", "nav_ai", "nx_draw", "nx_draw_note", "ask_p22_hint", "ask_rows")]
    assert len(new) >= 65
    for k in new:
        en, te = V2[k]
        assert re.search("[ఀ-౿]", te), k
        assert set(re.findall(r"\{(\w+)\}", en)) == set(re.findall(r"\{(\w+)\}", te)), k
    import telugu_sheet as TS
    got = TS.pairs('X = {"a_key": ("Hello", "నమస్తే")}\ny = _t(lang, "One", "ఒకటి")\nz = ("x", "y")\n')
    assert got == {"a_key": ("Hello", "నమస్తే"), "One": ("One", "ఒకటి")}
    sheet = ROOT / "reports" / "telugu_proofreading_sheet.csv"
    rows = list(csv.reader(io.StringIO(sheet.read_text(encoding="utf-8-sig"))))
    keys = {r[1] for r in rows[1:]}
    assert rows[0][:4] == ["File", "Key", "English", "Telugu"] and len(rows) > 400 and set(new) <= keys and all(re.search("[ఀ-౿]", r[3]) for r in rows[1:])
