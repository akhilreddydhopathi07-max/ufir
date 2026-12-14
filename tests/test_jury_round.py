"""Jury round (December 2026): custom Department forms, the report builder and the web strings, on the invented register of
test_p18. No test data is read and the demo store is never touched: templates go to a temporary folder (UFIR_CUSTOM_FORMS_DIR).

What is checked, feature by feature:
- custom forms: the field catalogue, create / list / per-station visibility, fill for a case (values with their source), a case of
  another station gets the 403 stub only, generate gives a Word file and exactly one audit entry with counts only (never values),
  a station's own Word form with {{placeholders}} is read (paragraphs, a table and the footer) and filled in its own layout,
  change / remove rights, bad input is a 400;
- report builder: every section's count for each role equals the service, an SI asking for another station gets the stub only,
  previewing writes nothing, generating writes one entry with counts only (the officer's text is never logged), unknown layouts fall back;
- existing endpoints the new screens read still answer as before (Ask u-FIR stays fast);
- the web app: every new string key has English and Telugu, the new routes and sidebar entries exist, no new dependency.
"""
import io
import json
import re
import sqlite3
import time
from pathlib import Path

import pytest

from test_p18 import reg  # noqa: F401  (invented register)

pytest.importorskip("httpx")
docx = pytest.importorskip("docx")

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web" / "src"
TEMPLATE = ROOT / "demo" / "jury_tests" / "forms" / "station_seizure_memo_template.docx"
HQ = {"X-Role": "HQ", "X-User": "hq.test"}
ELR = {"X-Role": "SI", "X-Jurisdiction": "ELR", "X-User": "si.elr"}
NZD = {"X-Role": "SI", "X-Jurisdiction": "NZD", "X-User": "si.nzd"}
STUB = {"restricted", "district", "message", "message_te"}


def _head(reg_):
    con = sqlite3.connect(reg_["db"])
    n = con.execute("SELECT MAX(seq) FROM audit_log").fetchone()[0]
    con.close()
    return n


def _rows_after(reg_, seq):
    con = sqlite3.connect(reg_["db"])
    con.row_factory = sqlite3.Row
    rows = [dict(r) for r in con.execute("SELECT * FROM audit_log WHERE seq > ? ORDER BY seq", (seq,))]
    con.close()
    return rows


def _docx_text(data: bytes) -> str:
    d = docx.Document(io.BytesIO(data))
    parts = [p.text for p in d.paragraphs]
    parts += [c.text for t in d.tables for row in t.rows for c in row.cells]
    parts += [p.text for s in d.sections for p in s.footer.paragraphs]
    return "\n".join(parts)


@pytest.fixture()
def api(reg, tmp_path, monkeypatch):  # noqa: F811
    from fastapi.testclient import TestClient
    from src.api.main import app
    monkeypatch.setenv("UFIR_CUSTOM_FORMS_DIR", str(tmp_path / "custom_forms"))
    reg["S"].configure(reg["db"])
    return TestClient(app)


def _case(api, headers):
    items = api.get("/case-list", headers=headers).json()["items"]
    assert items, headers
    return items[0]["case_id"]


# ------------------------------------------------------------------------------------------------ custom Department forms
def test_catalogue_lists_fir_fields_and_writes_nothing(reg, api):  # noqa: F811
    h0 = _head(reg)
    cat = api.get("/forms/custom/catalog", headers=ELR).json()
    keys = {f["key"] for f in cat["fields"]}
    assert {"1.fir_no", "1.date", "1.ps", "1.district", "2.acts_sections"} <= keys
    assert cat["aliases"]["fir_no"] == "1.fir_no" and cat["aliases"]["station"] == "1.ps"
    assert api.get("/forms/custom", headers=ELR).json() == {"templates": []}
    assert _head(reg) == h0


def test_create_fill_generate_one_entry_counts_only(reg, api):  # noqa: F811
    body = {"name": "Seizure memo", "stations": ["ELR"], "fields": [
        {"label": "Cr. No.", "source": "1.fir_no"}, {"label": "Station", "source": "1.ps"}, {"label": "Remarks", "source": "text", "default": "seen"}]}
    h0 = _head(reg)
    made = api.post("/forms/custom", json=body, headers=ELR)
    assert made.status_code == 200, made.text
    tpl = made.json()["template"]
    assert made.json()["audit_seq"] == h0 + 1 and tpl["stations"] == ["ELR"] and len(tpl["fields"]) == 3 and not tpl["has_docx"]

    # visible to the station it was made for and to HQ; not to another station
    assert [t["id"] for t in api.get("/forms/custom", headers=ELR).json()["templates"]] == [tpl["id"]]
    assert [t["id"] for t in api.get("/forms/custom", headers=HQ).json()["templates"]] == [tpl["id"]]
    assert api.get("/forms/custom", headers=NZD).json()["templates"] == []

    case_id = _case(api, ELR)
    h1 = _head(reg)
    pv = api.get(f"/forms/custom/{tpl['id']}/preview", params={"case_id": case_id}, headers=ELR)
    assert pv.status_code == 200
    rows = {r["label"]: r for r in pv.json()["fields"]}
    assert rows["Cr. No."]["value"] and rows["Cr. No."]["source"]          # filled from the FIR, with where it came from
    assert rows["Remarks"]["value"] == "seen"                              # officer-written field keeps its default
    assert pv.json()["counts"]["fields"] == 3 and _head(reg) == h1          # previewing writes nothing

    # a case of another station: the stub only, nothing written
    other = _case(api, NZD)
    out = api.get(f"/forms/custom/{tpl['id']}/preview", params={"case_id": other}, headers=ELR)
    assert out.status_code in (403, 404) and _head(reg) == h1
    if out.status_code == 403:
        assert set(out.json()) <= STUB

    secret = "Officer remark that must never reach the log"
    remark_id = next(f["id"] for f in tpl["fields"] if f["label"] == "Remarks")
    gen = api.post(f"/forms/custom/{tpl['id']}/generate", params={"case_id": case_id}, json={"values": {remark_id: secret}}, headers=ELR)
    assert gen.status_code == 200 and gen.headers["content-type"].startswith("application/vnd.openxmlformats")
    text = _docx_text(gen.content)
    assert secret in text and rows["Cr. No."]["value"] in text
    new = _rows_after(reg, h1)
    assert len(new) == 1 and int(gen.headers["X-Audit-Seq"]) == new[0]["seq"]
    assert new[0]["object_type"] == "custom_form" and new[0]["event_type"] == "officer_action"
    assert secret not in (new[0]["after_json"] or "") and rows["Cr. No."]["value"] not in (new[0]["after_json"] or "")


def test_station_word_form_is_read_and_filled_in_its_own_layout(reg, api):  # noqa: F811
    data = TEMPLATE.read_bytes()
    h0 = _head(reg)
    up = api.post("/forms/custom/upload", content=data, headers={**ELR, "X-File-Name": TEMPLATE.name, "Content-Type": "application/octet-stream"})
    assert up.status_code == 200, up.text
    j = up.json()
    names = {f["label"] for f in j["template"]["fields"]}
    assert len(j["template"]["fields"]) == 8 and j["matched"] == 7 and j["template"]["has_docx"]   # {{remarks}} is the officer's
    assert j["audit_seq"] == h0 + 1 and names
    case_id = _case(api, ELR)
    gen = api.post(f"/forms/custom/{j['template']['id']}/generate", params={"case_id": case_id}, json={"values": {}}, headers=ELR)
    assert gen.status_code == 200
    text = _docx_text(gen.content)
    assert "SEIZURE MEMO" in text and "{{" not in text                     # own layout kept, every placeholder replaced
    pv = api.get(f"/forms/custom/{j['template']['id']}/preview", params={"case_id": case_id}, headers=ELR).json()
    fir_no = next(r["value"] for r in pv["fields"] if r["source_key"] == "1.fir_no")
    footer = "\n".join(p.text for s in docx.Document(io.BytesIO(gen.content)).sections for p in s.footer.paragraphs)
    assert fir_no and fir_no in footer                                      # the footer is filled too


def test_bad_uploads_and_bodies_are_400_and_write_nothing(reg, api):  # noqa: F811
    h0 = _head(reg)
    assert api.post("/forms/custom/upload", content=b"plain", headers={**ELR, "X-File-Name": "x.txt"}).status_code == 400
    assert api.post("/forms/custom/upload", content=b"not a docx", headers={**ELR, "X-File-Name": "x.docx"}).status_code == 400
    empty = docx.Document()
    empty.add_paragraph("no placeholders here")
    buf = io.BytesIO()
    empty.save(buf)
    assert api.post("/forms/custom/upload", content=buf.getvalue(), headers={**ELR, "X-File-Name": "y.docx"}).status_code == 400
    assert api.post("/forms/custom", json={"name": "", "fields": [{"label": "a", "source": "1.fir_no"}]}, headers=ELR).status_code == 400
    assert api.post("/forms/custom", json={"name": "Elsewhere", "stations": ["NZD"], "fields": [{"label": "a", "source": "1.fir_no"}]}, headers=ELR).status_code == 400
    assert api.get("/forms/custom/nope/preview", params={"case_id": "x"}, headers=ELR).status_code == 404
    assert _head(reg) == h0


def test_change_and_remove_rights(reg, api):  # noqa: F811
    tpl = api.post("/forms/custom", json={"name": "All stations form", "fields": [{"label": "Cr. No.", "source": "1.fir_no"}]}, headers=HQ).json()["template"]
    assert tpl["stations"] == []                                            # HQ with no stations = every station
    assert api.get("/forms/custom", headers=NZD).json()["templates"][0]["can_edit"] is False
    h0 = _head(reg)
    assert api.put(f"/forms/custom/{tpl['id']}", json={"name": "taken over", "fields": tpl["fields"]}, headers=NZD).status_code == 400
    assert api.delete(f"/forms/custom/{tpl['id']}", headers=NZD).status_code == 400
    assert _head(reg) == h0
    ch = api.put(f"/forms/custom/{tpl['id']}", json={"name": "Renamed", "fields": tpl["fields"]}, headers=HQ)
    assert ch.status_code == 200 and ch.json()["template"]["name"] == "Renamed"
    rm = api.delete(f"/forms/custom/{tpl['id']}", headers=HQ)
    assert rm.status_code == 200 and rm.json()["archived"] is True
    assert api.get("/forms/custom", headers=HQ).json()["templates"] == []
    assert _head(reg) == h0 + 2


# ------------------------------------------------------------------------------------------------ report builder
def test_builder_counts_follow_the_role_and_reads_write_nothing(reg, api):  # noqa: F811
    S, h0 = reg["S"], _head(reg)
    hq = api.get("/reports/builder", headers=HQ)
    si = api.get("/reports/builder", headers=ELR)
    assert hq.status_code == 200 and si.status_code == 200
    hd, sd = hq.json(), si.json()
    assert hd["order"] and set(hd["order"]) <= set(hd["sections"]) and {"standard", "compact", "landscape"} == set(hd["layouts"])
    assert hd["sections"]["kpis"]["count"] == S.overview(reg["hq"])["total"]["cases"]
    assert sd["sections"]["kpis"]["count"] == S.overview(reg["si"])["total"]["cases"] < hd["sections"]["kpis"]["count"]
    for k, sec in hd["sections"].items():
        assert sec["href"].startswith("/") and isinstance(sec["count"], int), k
    one = api.get("/reports/builder", params={"station": "ELR"}, headers=HQ).json()
    assert one["sections"]["kpis"]["count"] == sd["sections"]["kpis"]["count"]   # HQ narrowed to a station sees that station
    stub = api.get("/reports/builder", params={"station": "NZD"}, headers=ELR)
    assert stub.status_code == 403 and set(stub.json()) <= STUB
    assert _head(reg) == h0


def test_builder_generates_one_entry_and_never_logs_the_officers_text(reg, api):  # noqa: F811
    layout = json.loads((ROOT / "demo" / "jury_tests" / "reports" / "report_layout_monthly_review.json").read_text())
    h0 = _head(reg)
    r = api.post("/reports/builder", json={**layout, "layout": "no-such-layout"}, headers=ELR)
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/vnd.openxmlformats")
    text = _docx_text(r.content)
    assert "Monthly crime review - East Godavari" in text and "Action taken and plans" in text and "Joint raids planned" in text
    assert "not a Department form" in text
    new = _rows_after(reg, h0)
    assert len(new) == 1 and new[0]["object_type"] == "ufir_report" and int(r.headers["X-Audit-Seq"]) == new[0]["seq"]
    after = new[0]["after_json"] or ""
    assert "Joint raids" not in after and "Monthly crime review" not in after       # counts only
    assert json.loads(after).get("layout") in (None, "standard")


# ------------------------------------------------------------------------------------------------ existing endpoints the new screens read
def test_endpoints_read_by_the_new_screens_still_answer(reg, api):  # noqa: F811
    for path, params in (("/register/summary", {"group_by": "month"}), ("/register/summary", {"group_by": "offence"}), ("/overview", {}),
                         ("/case-list", {}), ("/ask/examples", {}), ("/forms/custom", {})):
        assert api.get(path, params=params, headers=ELR).status_code == 200, path
    t0 = time.perf_counter()
    a = api.post("/ask", json={"question": "how many cases by offence type in 2026", "lang": "en"}, headers=ELR)
    assert a.status_code == 200 and time.perf_counter() - t0 < 2.0                  # the widget's answers stay fast


# ------------------------------------------------------------------------------------------------ web app
def _src(*parts):
    return (WEB.joinpath(*parts)).read_text(encoding="utf-8")


def test_every_new_string_has_english_and_telugu():
    jury = json.loads(_src("strings", "jury.json"))
    used = set()
    for f in list(WEB.rglob("*.tsx")) + list(WEB.rglob("*.ts")):
        used |= {k for k in re.findall(r'"(j_[a-z0-9_]+)"', f.read_text(encoding="utf-8")) if not k.endswith("_")}   # "j_by_" + key: a prefix
    dynamic = {k for k in jury if re.match(r"j_(by|rb_layout|tile_go)_", k)}
    assert used <= set(jury), sorted(used - set(jury))
    assert set(jury) - used - dynamic <= {k for k in jury if not k.startswith("j_")}, sorted(set(jury) - used - dynamic)
    for k, v in jury.items():
        assert isinstance(v, list) and len(v) == 2 and all(isinstance(x, str) and x.strip() for x in v), k
        assert set(re.findall(r"\{(\w+)\}", v[0])) == set(re.findall(r"\{(\w+)\}", v[1])), k
        if re.search(r"[A-Za-z]", re.sub(r"\{\w+\}", "", v[0])):
            assert re.search("[\u0C00-\u0C7F]", v[1]), k                             # words in English -> Telugu in the second


def test_new_routes_and_sidebar_entries_and_no_new_dependency():
    app, nav = _src("App.tsx"), _src("nav.ts")
    for path in ("/metrics/:measure", "/review", "/patterns", "/reports/builder", "/cases", "/forms", "/reports/digest", "/trust/audit"):
        assert f'path="{path}"' in app, path
    for path in ('path: "/review"', 'path: "/patterns"', 'path: "/reports/builder"'):
        assert path in nav
    pkg = json.loads((ROOT / "web" / "package.json").read_text())
    assert set(pkg["dependencies"]) == {"react", "react-dom", "react-router-dom"}
    assert "AskWidget" in _src("Shell.tsx")
