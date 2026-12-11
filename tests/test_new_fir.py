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
    assert "sample_fir_en" not in row[2] and "Anjaneyulu" not in row[2] and b"Anjaneyulu" not in db.read_bytes()      # neither the name of the file nor its text is stored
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
    g = c.post("/intake/register", json={"draft_id": d["draft_id"], "facts": {"accused": acc, "place": "Sampleveedhi", "sections": [{"raw": "7(B)"}], "seizures": [{"item": "ID arrack", "quantity": "20", "unit": "L"}],
                                                   "corrected": 1, "removed": 1, "added": 2}}, headers=ELR).json()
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
