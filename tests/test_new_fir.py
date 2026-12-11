"""New FIR intake (switch new_fir) on the invented register of test_p18 and the invented sample FIR in demo/new_fir/.
Viewing writes nothing; each action writes exactly one entry in the intake store's OWN audit log; the selected store is never
written; an officer of another station cannot see or change the case; with the switch off nothing answers."""
import hashlib
import json
import sqlite3
from pathlib import Path

import pytest

from test_p18 import reg  # noqa: F401  (invented register)

pytest.importorskip("httpx")
ROOT = Path(__file__).resolve().parents[1]
SAMPLE = (ROOT / "demo" / "new_fir" / "sample_fir_en.txt").read_bytes()
ELR = {"X-Role": "SI", "X-Jurisdiction": "ELR", "X-User": "si_elr"}
NZD = {"X-Role": "SI", "X-Jurisdiction": "NZD", "X-User": "si_nzd"}
HQ = {"X-Role": "HQ", "X-User": "hq"}


def _head(db) -> int:
    if not Path(db).exists():
        return 0
    con = sqlite3.connect(db)
    n = con.execute("SELECT COALESCE(MAX(seq), 0) FROM audit_log").fetchone()[0]
    con.close()
    return n


def _sha(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


@pytest.fixture()
def api(reg, tmp_path, monkeypatch):  # noqa: F811
    from fastapi.testclient import TestClient
    from src.api.main import app
    reg["S"].configure(reg["db"])
    monkeypatch.setenv("UFIR_INTAKE_DB", str(tmp_path / "intake.db"))
    monkeypatch.setenv("UFIR_FEATURES_ON", "new_fir")
    return TestClient(app), tmp_path / "intake.db"


def _edits(d):
    """What the officer did on the Facts step: one value corrected, one fact removed, two added."""
    seiz = next(f for f in d["facts"] if f["field"] == "seizure")
    along = next(f for f in d["facts"] if f["field"] == "person" and f["value"]["name_as_written"] == "along")
    return {"corrected": {seiz["id"]: {"quantity": "21"}}, "removed": [along["id"]],
            "added": [{"field": "person", "value": {"name_as_written": "Added Person", "role": "accused", "village": "Gadarada", "accused_index": 3}},
                      {"field": "phone", "value": {"as_written": "90000 00000"}}], "shown": {"0": 3}}


def _full(c, headers=None, decide=True):
    """Extract the sample, one decision with what was shown, assign, register with edits. Returns (extract result, register result)."""
    h = headers or ELR
    d = c.post("/intake/extract", content=SAMPLE, headers={**h, "X-File-Name": "sample_fir_en.txt"}).json()
    if decide:
        c.post("/intake/decision", json={"draft_id": d["draft_id"], "person_index": 0, "source": "synthetic", "candidate_id": "RPX", "decision": "same_person", "score": 1.8,
                                         "shown": {"name": "Shown Candidate", "strength": "strong", "reasons": ["name:100", "relation_same"], "cases": 5, "stations": ["RJY"], "secret": "x"},
                                         "shown_total": 3}, headers=h)
    c.post("/intake/assign", json={"draft_id": d["draft_id"], "station_code": h["X-Jurisdiction"], "io_id": h["X-User"]}, headers=h)
    g = c.post("/intake/register", json={"draft_id": d["draft_id"], "facts": {}, "edits": _edits(d)}, headers=h).json()
    return d, g


def _accused(facts):
    return [{"name": f["value"]["name_as_written"], "relation_name": f["value"].get("relation_name"), "relation_type": f["value"].get("relation_type"),
             "age": f["value"].get("age"), "village": f["value"].get("village"), "accused_index": f["value"].get("accused_index")}
            for f in facts if f["field"] == "person" and f["value"]["role"] == "accused"]


def test_switch_off_hides_everything(reg, tmp_path, monkeypatch):  # noqa: F811
    from fastapi.testclient import TestClient
    from src.api.main import app
    from src.insights import registry
    reg["S"].configure(reg["db"])
    monkeypatch.delenv("UFIR_FEATURES_ON", raising=False)
    monkeypatch.setenv("UFIR_INTAKE_DB", str(tmp_path / "intake.db"))
    c = TestClient(app)
    assert not registry.enabled("new_fir") and "new_fir" not in c.get("/insights/status", headers=ELR).json()["features_on"]
    for path in ("/intake/status", "/intake/cases", "/intake/cases/ELR_2026_P0001", "/intake/station?place=x"):
        assert c.get(path, headers=ELR).status_code == 404, path
    assert c.post("/intake/extract", content=SAMPLE, headers={**ELR, "X-File-Name": "a.txt"}).status_code == 404
    for path in ("/intake/match", "/intake/decision", "/intake/assign", "/intake/register", "/intake/cases/x/stage"):
        assert c.post(path, json={}, headers=ELR).status_code == 404, path
    assert not (tmp_path / "intake.db").exists()                       # nothing was created


def test_viewing_writes_nothing_and_each_action_writes_exactly_one_entry(reg, api):  # noqa: F811
    c, db = api
    store0, reg_head0 = _sha(reg["db"]), _head(reg["db"])
    # viewing before anything exists: no store file is created
    assert c.get("/intake/status", headers=ELR).status_code == 200 and c.get("/intake/cases", headers=ELR).json() == {"cases": [], "elsewhere": 0}
    assert c.get("/intake/station", params={"place": "Sampleveedhi"}, headers=ELR).status_code == 200 and not db.exists()
    # 1. extract: one entry holding type, size and counts only
    r = c.post("/intake/extract", content=SAMPLE, headers={**ELR, "X-File-Name": "sample_fir_en.txt"})
    d = r.json()
    assert r.status_code == 200 and d["audit_seq"] == 1 and _head(db) == 1 and d["language"] == "english"
    con = sqlite3.connect(db)
    row = con.execute("SELECT object_type, action, after_json, actor_id FROM audit_log WHERE seq=1").fetchone()
    con.close()
    after = json.loads(row[2])
    assert row[0] == "fir_upload" and row[3] == "si_elr" and set(after) == {"file_type", "bytes", "ocr", "language", "facts", "by_field"} and after["bytes"] == len(SAMPLE)
    assert "sample_fir_en" not in row[2] and "Anjaneyulu" not in row[2]                # the audit entry holds neither the file name nor any text
    assert b"sample_fir_en" not in db.read_bytes()                                     # the file name is not kept anywhere (round d: the text read IS kept, with the draft)
    fields = {f["field"] for f in d["facts"]}
    assert {"person", "place", "section", "seizure", "date", "station", "cr_no"} <= fields
    assert all(d["text"][f["start"]:f["end"]] == f["read"] for f in d["facts"])                                     # every fact points at the text it was read from
    acc = _accused(d["facts"])
    assert [a["name"] for a in acc] == ["Maddala Anjaneyulu", "Yerra Simhachalam"] and acc[0]["relation_name"] == "Adinarayana"
    # 2. match: reads only
    m = c.post("/intake/match", json={"persons": acc}, headers=ELR)
    assert m.status_code == 200 and len(m.json()["persons"]) == 2 and _head(db) == 1
    # 3. a decision: one entry
    dec = c.post("/intake/decision", json={"draft_id": d["draft_id"], "person_index": 0, "source": "synthetic", "candidate_id": "RPX", "decision": "same_person", "score": 1.2}, headers=ELR)
    assert dec.status_code == 200 and dec.json()["audit_seq"] == 2 and _head(db) == 2
    assert c.post("/intake/decision", json={"draft_id": d["draft_id"], "person_index": 0, "source": "synthetic", "candidate_id": "RPX", "decision": "merge"}, headers=ELR).status_code == 400 and _head(db) == 2
    # 4. station suggestion reads only; registering before assigning is refused; assignment: one entry
    s = c.get("/intake/station", params={"place": "Sampleveedhi"}, headers=ELR).json()
    assert s["suggested"]["station_code"] == "ELR" and s["suggested"]["cases"] > 0 and s["transfer"] is False and _head(db) == 2
    assert c.get("/intake/station", params={"place": "Sampleveedhi"}, headers=NZD).json()["transfer"] is True          # outside that officer's limits
    assert c.post("/intake/register", json={"draft_id": d["draft_id"], "facts": {"accused": acc}}, headers=ELR).status_code == 400 and _head(db) == 2
    assert c.post("/intake/assign", json={"draft_id": d["draft_id"], "station_code": "ELR", "io_id": "si_nzd"}, headers=ELR).status_code == 400 and _head(db) == 2
    a = c.post("/intake/assign", json={"draft_id": d["draft_id"], "station_code": "ELR", "io_id": "si_elr", "place": "Sampleveedhi"}, headers=ELR).json()
    assert a["audit_seq"] == 3 and a["by"] == "si_elr" and a["at"] and a["transfer"] is False and _head(db) == 3
    # 5. register: one entry; the life cycle starts with registered and assigned, the next stage is marked
    g = c.post("/intake/register", json={"draft_id": d["draft_id"], "facts": {"accused": acc, "place": "Sampleveedhi", "sections": [{"raw": "7(B)"}], "seizures": [{"item": "ID arrack", "quantity": "20", "unit": "L"}]},
                                         "edits": _edits(d)}, headers=ELR).json()
    assert g["audit_seq"] == 4 and g["prov_no"].startswith("P-ELR-") and _head(db) == 4
    con = sqlite3.connect(db)
    reg_after = json.loads(con.execute("SELECT after_json FROM audit_log WHERE seq=4").fetchone()[0])
    con.close()
    assert (reg_after["corrected"], reg_after["removed"], reg_after["added"]) == (1, 1, 2)                          # the officer's additions and corrections are counted in the entry
    case = c.get(f"/intake/cases/{g['case_id']}", headers=ELR).json()
    st = case["stages"]
    assert [x["stage"] for x in st if x["done"]] == ["registered", "assigned"] and [x["stage"] for x in st if x["next"]] == ["sample_sent"]
    assert all(x["by_title"] and x["at"] for x in st if x["done"]) and len(case["decisions"]) == 1
    assert len(c.get("/intake/cases", headers=ELR).json()["cases"]) == 1 and _head(db) == 4                           # viewing writes nothing
    # a stage change: one entry; nothing advances by itself; only the next stage may be marked
    assert c.post(f"/intake/cases/{g['case_id']}/stage", json={"stage": "closed"}, headers=ELR).status_code == 400 and _head(db) == 4
    n = c.post(f"/intake/cases/{g['case_id']}/stage", json={"stage": "sample_sent"}, headers=ELR).json()
    assert n["audit_seq"] == 5 and _head(db) == 5 and [x["stage"] for x in n["stages"] if x["next"]] == ["report_received"]
    # the person is now found among cases entered in u-FIR
    again = c.post("/intake/match", json={"persons": acc[:1]}, headers=ELR).json()["persons"][0]["candidates"]
    assert any(x["source"] == "intake" and x["strength"] == "strong" for x in again) and _head(db) == 5
    # the intake store's chain verifies; the selected store was never written
    from src.audit import log as AL
    con = sqlite3.connect(db)
    v = AL.verify_chain(con)
    con.close()
    assert v["ok"] and v["rows_checked"] == 5
    assert _sha(reg["db"]) == store0 and _head(reg["db"]) == reg_head0


def test_an_officer_of_another_station_cannot_see_or_change_the_case(reg, api):  # noqa: F811
    c, db = api
    d = c.post("/intake/extract", content=SAMPLE, headers={**ELR, "X-File-Name": "s.txt"}).json()
    acc = _accused(d["facts"])
    c.post("/intake/assign", json={"draft_id": d["draft_id"], "station_code": "ELR", "io_id": "si_elr"}, headers=ELR)
    # another officer cannot use this officer's draft
    assert c.post("/intake/register", json={"draft_id": d["draft_id"], "facts": {"accused": acc}}, headers=NZD).status_code == 400
    g = c.post("/intake/register", json={"draft_id": d["draft_id"], "facts": {"accused": acc}}, headers=ELR).json()
    h = _head(db)
    r = c.get(f"/intake/cases/{g['case_id']}", headers=NZD)
    assert r.status_code == 403 and set(r.json()) <= {"restricted", "district", "message", "message_te"} and "Anjaneyulu" not in r.text
    assert c.get("/intake/cases", headers=NZD).json() == {"cases": [], "elsewhere": 1}
    s = c.post(f"/intake/cases/{g['case_id']}/stage", json={"stage": "sample_sent"}, headers=NZD)
    assert s.status_code == 403 and _head(db) == h                                                                   # refused, nothing written
    assert not any(x["source"] == "intake" for x in c.post("/intake/match", json={"persons": acc[:1]}, headers=NZD).json()["persons"][0]["candidates"])
    assert len(c.get("/intake/cases", headers=HQ).json()["cases"]) == 1                                              # HQ sees it


def test_file_types_and_the_reset(reg, api, tmp_path):  # noqa: F811
    import docx
    from src.intake import service as I
    c, db = api
    w = docx.Document()
    for line in SAMPLE.decode("utf-8").splitlines():
        w.add_paragraph(line)
    p = tmp_path / "s.docx"
    w.save(p)
    d = c.post("/intake/extract", content=p.read_bytes(), headers={**ELR, "X-File-Name": "s.docx"}).json()
    assert d["kind"] == "docx" and [a["name"] for a in _accused(d["facts"])] == ["Maddala Anjaneyulu", "Yerra Simhachalam"]
    assert c.post("/intake/extract", content=b"x" * 10, headers={**ELR, "X-File-Name": "s.exe"}).status_code == 400
    assert c.post("/intake/extract", content=b"", headers={**ELR, "X-File-Name": "s.txt"}).status_code == 400
    if not I.ocr_available():
        r = c.post("/intake/extract", content=b"\x89PNG....", headers={**ELR, "X-File-Name": "scan.png"})
        assert r.status_code == 400 and "pilot work" in r.json()["detail"]
    assert _head(db) == 1                                                                                            # only the one successful extraction was logged
    assert "emptied" in I.reset() and _head(db) == 0 and c.get("/intake/cases", headers=HQ).json()["cases"] == []


def test_the_registers_section_reader_fills_in_only_when_the_extractor_read_no_section(reg, api):  # noqa: F811
    """In this flow only: "7-B r/w 8-B" (the register's usual form, which the extractor does not read) is read by the register's own
    section reader; a line the extractor did read is left to the extractor. Neither reader is changed."""
    c, db = api
    draft1 = SAMPLE.decode("utf-8").replace("Sec. 7(B) of A.P. Prohibition Act, 1995, Sec. 8(B) of A.P. Prohibition Act, 1995", "Sec. 7-B r/w 8-B of A.P. Prohibition Act, 1995")
    assert "7-B r/w 8-B" in draft1
    d = c.post("/intake/extract", content=draft1.encode("utf-8"), headers={**ELR, "X-File-Name": "draft1.txt"}).json()
    secs = [f for f in d["facts"] if f["field"] == "section"]
    assert [(f["normalized"]["section"], f["normalized"]["act"], f["rule"]) for f in secs] == [("7B", "A.P. Prohibition Act, 1995", "register_section_reader"), ("8B", "A.P. Prohibition Act, 1995", "register_section_reader")]
    assert all(d["text"][f["start"]:f["end"]] == f["read"] and "7-B r/w 8-B" in f["read"] for f in secs)
    d2 = c.post("/intake/extract", content=SAMPLE, headers={**ELR, "X-File-Name": "s.txt"}).json()
    assert [f["rule"] for f in d2["facts"] if f["field"] == "section"] == ["section_header_line", "section_header_line"]


def test_cases_page_block_reads_the_scoped_list_and_register_counts_do_not_move(reg, api):  # noqa: F811
    """The Cases page shows cases registered through u-FIR in a block of its own, read from /intake/cases (same scope as the
    "Registered through u-FIR" page). Registering one changes no register list or count; reading the block writes nothing."""
    c, db = api
    before = (c.get("/case-list", headers=ELR).json()["total"], c.get("/overview", headers=ELR).json()["total"], c.get("/case-list", headers=HQ).json()["total"])
    d = c.post("/intake/extract", content=SAMPLE, headers={**ELR, "X-File-Name": "s.txt"}).json()
    acc = _accused(d["facts"])
    c.post("/intake/assign", json={"draft_id": d["draft_id"], "station_code": "ELR", "io_id": "si_elr"}, headers=ELR)
    g = c.post("/intake/register", json={"draft_id": d["draft_id"], "facts": {"accused": acc, "seizures": [{"item": "ID arrack", "quantity": "20", "unit": "L"}]}}, headers=ELR).json()
    h = _head(db)
    rows = c.get("/intake/cases", headers=ELR).json()["cases"]
    assert [(r["prov_no"], r["station_code"], r["offence"]) for r in rows] == [(g["prov_no"], "ELR", "ID arrack")] and rows[0]["registered_at"]
    assert c.get("/intake/cases", headers=NZD).json()["cases"] == [] and len(c.get("/intake/cases", headers=HQ).json()["cases"]) == 1
    after = (c.get("/case-list", headers=ELR).json()["total"], c.get("/overview", headers=ELR).json()["total"], c.get("/case-list", headers=HQ).json()["total"])
    assert after == before and g["case_id"] not in {x["case_id"] for x in c.get("/case-list", headers=HQ).json()["items"]}
    assert _head(db) == h


# ---------------------------------------------------------------------------------------------- round d: the case page
def test_d_page_endpoint_is_hidden_with_the_switch_off_and_refused_outside_the_station(reg, api, tmp_path, monkeypatch):  # noqa: F811
    c, db = api
    _, g = _full(c)
    h = _head(db)
    r = c.get(f"/intake/cases/{g['case_id']}/page", headers=NZD)
    assert r.status_code == 403 and set(r.json()) <= STUB and "Anjaneyulu" not in r.text and "Gadarada" not in r.text
    assert c.get(f"/intake/cases/{g['case_id']}/page", headers=ELR).status_code == 200 and c.get(f"/intake/cases/{g['case_id']}/page", headers=HQ).status_code == 200
    assert c.get("/intake/cases/NOPE_2026_P0001/page", headers=ELR).status_code == 404 and _head(db) == h           # reads write nothing
    monkeypatch.delenv("UFIR_FEATURES_ON", raising=False)
    monkeypatch.setenv("UFIR_INTAKE_DB", str(tmp_path / "other.db"))
    assert c.get(f"/intake/cases/{g['case_id']}/page", headers=ELR).status_code == 404 and not (tmp_path / "other.db").exists()
    monkeypatch.setenv("UFIR_FEATURES_ON", "new_fir")
    assert c.get("/intake/cases/ELR_2026_P0001/page", headers=ELR).status_code == 404 and not (tmp_path / "other.db").exists()   # switch on, no store: still no file


STUB = {"restricted", "district", "message", "message_te"}


def test_d_text_and_facts_come_from_the_servers_copy_and_edits_are_marked(reg, api):  # noqa: F811
    c, db = api
    d = c.post("/intake/extract", content=SAMPLE, headers={**ELR, "X-File-Name": "sample_fir_en.txt"}).json()
    c.post("/intake/assign", json={"draft_id": d["draft_id"], "station_code": "ELR", "io_id": "si_elr"}, headers=ELR)
    # a `text` key is refused wherever it is put; an edit to a fact the reader did not find is refused
    for body in ({"draft_id": d["draft_id"], "facts": {}, "text": "x"}, {"draft_id": d["draft_id"], "facts": {"text": "x"}}, {"draft_id": d["draft_id"], "facts": {}, "edits": {"text": "x"}},
                 {"draft_id": d["draft_id"], "facts": {}, "edits": {"added": [{"field": "person", "value": {"text": "x"}}]}}, {"draft_id": d["draft_id"], "facts": {}, "edits": {"corrected": {"F999": {"name": "x"}}}}):
        assert c.post("/intake/register", json=body, headers=ELR).status_code == 400, body
    # the browser lies about the facts; the server's own copy decides
    g = c.post("/intake/register", json={"draft_id": d["draft_id"], "facts": {"accused": [{"name": "Somebody Else"}], "place": "Elsewhere", "added": 9}, "edits": _edits(d)}, headers=ELR).json()
    pg = c.get(f"/intake/cases/{g['case_id']}/page", headers=ELR).json()
    assert pg["has_text"] and pg["document"]["text"] == SAMPLE.decode("utf-8").replace("\r\n", "\n") and pg["document"]["ocr"] is False
    assert "Somebody Else" not in json.dumps(pg) and pg["card"]["place"] == "Gadarada" and pg["card"]["accused"] == 3
    text = pg["document"]["text"]
    by = {f["fact_id"]: f for f in pg["facts"]}
    assert all(sp["fact_id"] in by and text[sp["start"]:sp["end"]].strip() for sp in pg["document"]["spans"])
    src = [f["source"] for f in pg["facts"]]
    assert src.count("corrected") == 1 and src.count("added") == 2 and src.count("read") == len(d["facts"]) - 2 and pg["removed"] == 1
    seiz = next(f for f in pg["facts"] if f["field"] == "seizure")
    assert seiz["source"] == "corrected" and seiz["value"]["quantity"] == "21" and seiz["as_read"]["value"]["quantity"] == 20.0 and seiz["confidence"] is None
    added = [f for f in pg["facts"] if f["source"] == "added"]
    assert all(f["confidence"] is None and f["rule"] == "added_by_officer" for f in added) and not any(sp["fact_id"] == added[0]["fact_id"] for sp in pg["document"]["spans"])
    assert all(isinstance(f["confidence"], float) and f["confidence"] < 1.0 for f in pg["facts"] if f["source"] == "read")
    assert not any(f["value"].get("name_as_written") == "along" for f in pg["facts"] if f["field"] == "person")
    # the registration entry counts the edits; the draft's copy of the text is gone, the case's copy is there
    con = sqlite3.connect(db)
    after = json.loads(con.execute("SELECT after_json FROM audit_log ORDER BY seq DESC LIMIT 1").fetchone()[0])
    n_draft, n_case = con.execute("SELECT COUNT(*) FROM intake_draft_docs").fetchone()[0], con.execute("SELECT COUNT(*) FROM intake_case_docs").fetchone()[0]
    con.close()
    assert (after["corrected"], after["removed"], after["added"], after["text_kept"]) == (1, 1, 2, True) and (n_draft, n_case) == (0, 1)
    # summary: every sentence lists fact ids that exist; timeline holds the FIR's dates only
    assert pg["summary"] and all(s["fact_ids"] and set(s["fact_ids"]) <= set(by) for s in pg["summary"])
    assert {x["date"] for x in pg["timeline"]} == {"2026-12-11"} and not any("Registered" in x["text"] or "Assigned" in x["text"] for x in pg["timeline"])
    te = c.get(f"/intake/cases/{g['case_id']}/page", params={"lang": "te"}, headers=ELR).json()
    assert len(te["summary"]) == len(pg["summary"]) and te["summary"][0]["text"] != pg["summary"][0]["text"]
    # sections: only what the FIR cites, each with its verified-index entries; nothing invented
    secs = pg["legal"]["sections"]
    assert pg["legal"]["cited"] == 2 and [x["citation"] for x in secs] == ["Sec. 7(B) of A.P. Prohibition Act, 1995", "Sec. 8(B) of A.P. Prohibition Act, 1995"]
    from src.legal.index import StatuteIndex
    idx = StatuteIndex()
    for x in secs:
        assert x["in_index"] and x["entries"]
        for e in x["entries"]:
            ie = idx.by_act_section[(e["act"], e["section"])]
            assert (e["title"], e["statute_passage"], e["sha256_text"], e["source_url"], e["fetched"]) == (ie["title"], ie["text"], ie["sha256_text"], ie["source"]["url"], ie["fetched"])
    assert [e["section"] for e in secs[0]["entries"]] == ["7B"] and sorted(e["section"] for e in secs[1]["entries"]) == ["8", "8B"]      # "8(B)" has two readings in the index: both shown
    from src.intake import service as I
    assert I.cited_entries("A.P. Prohibition Act, 1995", "Sec. 99 of A.P. Prohibition Act, 1995") == [] and I.cited_entries(None, "7-B") == [] and I.cited_entries("Some Other Act, 2001", "5") == []
    assert [e["section"] for e in I.cited_entries("A.P. Prohibition Act, 1995", "7-B")] == ["7B"]


def test_d_persons_show_the_decisions_as_seen_then_without_running_the_match_again(reg, api, monkeypatch):  # noqa: F811
    c, db = api
    _, g = _full(c)
    from src.intake import service as I
    real_match = I.match
    monkeypatch.setattr(I, "match", lambda *a, **k: (_ for _ in ()).throw(AssertionError("the page must not run the match")))
    pg = c.get(f"/intake/cases/{g['case_id']}/page", headers=ELR).json()
    monkeypatch.setattr(I, "match", real_match)
    ps = pg["persons"]
    assert [p["role"] for p in ps][:3] == ["accused", "accused", "accused"] and ps[0]["name"] == "Maddala Anjaneyulu" and ps[0]["relation_name"] == "Adinarayana" and ps[0]["age"] == 36
    d0 = ps[0]["decisions"]
    assert len(d0) == 1 and d0[0]["decision"] == "same_person" and d0[0]["by"] == "si_elr" and d0[0]["by_title"] and d0[0]["at"]
    assert d0[0]["shown"] == {"name": "Shown Candidate", "strength": "strong", "reasons": ["name:100", "relation_same"], "cases": 5, "stations": ["RJY"]}       # only the listed keys are kept
    assert ps[0]["others_shown"] == 2 and ps[1]["decisions"] == [] and "link_case_id" not in d0[0]
    # round e: one person, one card. The complainant also signs as officer: one card with both roles; accused are never merged;
    # the stored facts are still two facts
    comp = [p for p in ps if p["name"] == "Pedada Ravi Teja"]
    assert len(comp) == 1 and comp[0]["roles"] == ["complainant", "officer"] and len(comp[0]["fact_ids"]) == 2
    assert sum(1 for f in pg["facts"] if f["field"] == "person" and f["value"]["name_as_written"] == "Pedada Ravi Teja") == 2
    assert [p["roles"] for p in ps[:3]] == [["accused"]] * 3 and len({p["fact_id"] for p in ps}) == len(ps)
    # the audit log holds counts only: none of the sample's names, phone or vehicle numbers, nor what was shown
    con = sqlite3.connect(db)
    log = " ".join(str(x) for r in con.execute("SELECT * FROM audit_log") for x in r)
    con.close()
    for word in ("Anjaneyulu", "Simhachalam", "Adinarayana", "Pedada", "Golla", "Added Person", "Shown Candidate", "AP-05-ZZ-0412", "0412", "41207", "90000", "Gadarada", "sample_fir"):
        assert word not in log, word
    # a second case of the same people links to the first, for an officer who may see it
    d2 = c.post("/intake/extract", content=SAMPLE, headers={**ELR, "X-File-Name": "s.txt"}).json()
    m = c.post("/intake/match", json={"persons": _accused(d2["facts"])[:1]}, headers=ELR).json()["persons"][0]["candidates"]
    cand = next(x for x in m if x["source"] == "intake")
    c.post("/intake/decision", json={"draft_id": d2["draft_id"], "person_index": 0, "source": "intake", "candidate_id": cand["candidate_id"], "decision": "same_person", "score": cand["score"], "shown": cand, "shown_total": len(m)}, headers=ELR)
    c.post("/intake/assign", json={"draft_id": d2["draft_id"], "station_code": "ELR", "io_id": "si_elr"}, headers=ELR)
    g2 = c.post("/intake/register", json={"draft_id": d2["draft_id"], "facts": {}}, headers=ELR).json()
    p2 = c.get(f"/intake/cases/{g2['case_id']}/page", headers=ELR).json()["persons"][0]["decisions"][0]
    assert p2["link_case_id"] == g["case_id"] and p2["link_prov_no"] == g["prov_no"] and p2["shown"]["prov_no"] == g["prov_no"]


def test_d_a_case_registered_before_the_text_was_kept_still_opens(reg, api):  # noqa: F811
    """A store as round c left it: no text tables, facts as the browser sent them, decisions with decision, source and score only."""
    c, db = api
    con = sqlite3.connect(db)
    con.executescript("""
      CREATE TABLE intake_cases (case_id TEXT PRIMARY KEY, prov_no TEXT, station_code TEXT, station TEXT, district TEXT, place TEXT, facts_json TEXT, decisions_json TEXT,
        transfer INTEGER, transfer_from TEXT, io_id TEXT, io_title TEXT, assigned_by TEXT, assigned_title TEXT, assigned_at TEXT, registered_by TEXT, registered_title TEXT, registered_at TEXT);
      CREATE TABLE intake_stages (case_id TEXT, stage TEXT, done_by TEXT, done_title TEXT, done_at TEXT, PRIMARY KEY (case_id, stage));
      CREATE TABLE intake_drafts (draft_id TEXT PRIMARY KEY, user_id TEXT, created_at TEXT, decisions_json TEXT, assign_json TEXT);""")
    facts = {"accused": [{"name": "Old Case Person", "relation_name": "Old Father", "relation_type": "s/o", "age": "40", "village": "Oldpalli", "accused_index": 1}], "place": "Oldpalli",
             "cr_no": "9/2026", "date": "2026-12-01", "sections": [{"raw": "Sec. 7-B", "act": "A.P. Prohibition Act, 1995", "section": "7B"}], "seizures": [{"item": "ID arrack", "quantity": "5", "unit": "L"}],
             "vehicles": [], "phones": [], "others": [], "removed": 2}
    con.execute("INSERT INTO intake_cases VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", ("ELR_2026_P0001", "P-ELR-2026-0001", "ELR", "Eluru", "Eluru", "Oldpalli", json.dumps(facts),
                json.dumps([{"person_index": 0, "source": "synthetic", "candidate_id": "RP1", "decision": "unsure", "score": 0.91, "by": "si_elr", "at": "2026-12-11T06:37:00+00:00"}]),
                0, None, "si_elr", "SI", "si_elr", "SI", "2026-12-11T06:37:00+00:00", "si_elr", "SI", "2026-12-11T06:37:10+00:00"))
    con.execute("INSERT INTO intake_stages VALUES ('ELR_2026_P0001','registered','si_elr','SI','2026-12-11T06:37:10+00:00')")
    con.commit(); con.close()
    before = db.read_bytes()
    r = c.get("/intake/cases/ELR_2026_P0001/page", headers=ELR)
    pg = r.json()
    assert r.status_code == 200 and pg["has_text"] is False and pg["document"] is None and pg["removed"] == 2
    assert pg["facts"] and all(f["source"] == "accepted" and f["confidence"] is None for f in pg["facts"])
    assert pg["card"]["cr_no_written"] == "9/2026" and pg["card"]["accused"] == 1 and pg["summary"] and pg["legal"]["cited"] == 1 and pg["legal"]["sections"][0]["entries"][0]["section"] == "7B"
    d0 = pg["persons"][0]["decisions"][0]
    assert (d0["decision"], d0["source"], d0["score"], d0["shown"]) == ("unsure", "synthetic", 0.91, None)
    assert db.read_bytes() == before                                                                                  # viewing an old store changes nothing in it
    assert c.get("/intake/cases", headers=ELR).json()["cases"][0]["prov_no"] == "P-ELR-2026-0001"
    # the old store still takes a new case (new tables are added beside the old rows, which are not rewritten)
    _, g = _full(c, decide=False)
    assert g["prov_no"] == "P-ELR-2026-0002" and c.get(f"/intake/cases/{g['case_id']}/page", headers=ELR).json()["has_text"] is True
    assert c.get("/intake/cases/ELR_2026_P0001/page", headers=ELR).json()["has_text"] is False


def test_d_old_drafts_are_purged_with_their_text_and_reset_wipes_the_text(reg, api):  # noqa: F811
    from src.intake import service as I
    c, db = api
    d1 = c.post("/intake/extract", content=SAMPLE, headers={**ELR, "X-File-Name": "a.txt"}).json()
    assert b"Maddala Anjaneyulu" in db.read_bytes()                                                                  # the text read is kept with the draft
    con = sqlite3.connect(db)
    con.execute("UPDATE intake_drafts SET created_at='2026-12-09T00:00:00+00:00' WHERE draft_id=?", (d1["draft_id"],))
    con.execute("UPDATE intake_draft_docs SET created_at='2026-12-09T00:00:00+00:00' WHERE draft_id=?", (d1["draft_id"],))
    con.commit(); con.close()
    d2 = c.post("/intake/extract", content=SAMPLE.replace(b"Maddala Anjaneyulu", b"Second Upload Name"), headers={**ELR, "X-File-Name": "b.txt"}).json()
    con = sqlite3.connect(db)
    ids = [r[0] for r in con.execute("SELECT draft_id FROM intake_draft_docs")] + [r[0] for r in con.execute("SELECT draft_id FROM intake_drafts")]
    con.execute("VACUUM"); con.close()
    assert ids == [d2["draft_id"], d2["draft_id"]] and b"Maddala Anjaneyulu" not in db.read_bytes() and b"Second Upload Name" in db.read_bytes()
    assert c.post("/intake/assign", json={"draft_id": d1["draft_id"], "station_code": "ELR", "io_id": "si_elr"}, headers=ELR).status_code == 400    # the purged draft is gone
    _full(c)
    out = I.reset()
    assert "saved FIR text" in out and b"Anjaneyulu" not in db.read_bytes() and b"Second Upload Name" not in db.read_bytes() and c.get("/intake/cases", headers=HQ).json()["cases"] == []

