"""P9a API smoke tests (FastAPI TestClient over a copy of the store): every resource answers, headers drive the scope,
out-of-jurisdiction records answer 403 with the stub only, decisions are audited."""
from __future__ import annotations

import shutil
import sys
from pathlib import Path
from urllib.parse import quote

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import service as S  # noqa: E402
from src.extract.store import DB_PATH  # noqa: E402

pytestmark = pytest.mark.skipif(not DB_PATH.exists(), reason="needs data/ufir.db (run the pipeline first)")
SI = {"X-Role": "SI", "X-Jurisdiction": "MTM", "X-User": "si_test"}
CI = {"X-Role": "CI", "X-Jurisdiction": "Machilipatnam"}
DS = {"X-Role": "DS", "X-Jurisdiction": "Krishna"}
HQ = {"X-Role": "HQ", "X-User": "hq_test"}


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    from fastapi.testclient import TestClient
    from src.api.main import app
    p = tmp_path_factory.mktemp("api") / "ufir.db"
    shutil.copy(DB_PATH, p)
    S.configure(p)
    yield TestClient(app)
    S.configure(DB_PATH)


def test_docs_and_openapi(client):
    assert client.get("/docs").status_code == 200
    paths = client.get("/openapi.json").json()["paths"]
    for p in ("/cases", "/cases/{case_id}", "/documents/{doc_id}", "/cases/{case_id}/facts", "/persons", "/persons/{person_id}",
              "/persons/{person_id}/risk", "/networks", "/networks/{network_id}", "/cases/{case_id}/legal", "/review/identity-cards",
              "/review/facts", "/hotspots", "/audit", "/audit/verify", "/search"):
        assert p in paths, p


def test_auth_headers(client):
    assert client.get("/cases").status_code == 422                      # no role header
    assert client.get("/cases", headers={"X-Role": "XX"}).status_code == 401
    assert client.get("/cases", headers={"X-Role": "SI", "X-Jurisdiction": "NOPE"}).status_code == 401
    me = client.get("/me", headers=CI).json()
    assert me["role"] == "CI" and set(me["stations"]) >= {"MTM"}


def test_scope_by_role(client):
    n = {name: client.get("/cases", headers=h, params={"limit": 500}).json()["total"] for name, h in (("si", SI), ("ci", CI), ("ds", DS), ("hq", HQ))}
    assert n["si"] < n["ci"] < n["ds"] < n["hq"] == 300


def test_out_of_jurisdiction_is_403_stub_only(client):
    for path in ("/cases/PDP_2025_002", "/cases/PDP_2025_002/facts", "/cases/PDP_2025_002/legal", "/documents/PDP_2025_002/01_fir.txt"):
        r = client.get(path, headers=SI)
        assert r.status_code == 403, path
        assert set(r.json()) == {"restricted", "district", "message", "message_te"}
        assert r.json()["message"] == "a linked record exists in East Godavari; request access from the District office"
    assert client.get("/cases/PDP_2025_002", headers=HQ).status_code == 200
    assert client.get("/cases/NOPE_2025_001", headers=HQ).status_code == 404


def test_case_document_facts_legal(client):
    c = client.get("/cases/MTM_2024_004", headers=SI).json()
    assert c["case_id"] == "MTM_2024_004" and c["summary"] and c["timeline"]
    te = client.get("/cases/MTM_2024_004", headers=SI, params={"lang": "te"}).json()
    assert te["summary"][0]["text"] != c["summary"][0]["text"]
    d = client.get("/documents/MTM_2024_004/01_fir.txt", headers=SI).json()
    assert d["spans"] and all(d["text"][s["start"]:s["end"]] == s["text"] for s in d["spans"])
    f = client.get("/cases/MTM_2024_004/facts", headers=SI).json()["facts"]
    assert f and all("evidence" in x for x in f)
    lg = client.get("/cases/MTM_2024_004/legal", headers=SI).json()
    assert lg["suggestions"] and all(s["statute_passage"] and s["source_url"] for s in lg["suggestions"])


def test_persons_any_spelling_risk_network(client):
    r = client.get("/persons", headers=HQ, params={"q": "చ. భాస్కర్"}).json()
    assert [p["name"] for p in r["persons"]][:1] == ["Chintala Bhaskar"]
    p = client.get("/persons/RP0056", headers=HQ).json()
    assert p["name"] == "Kakarla Siva" and p["risk"]["band_text_en"].startswith("High — top")
    rk = client.get("/persons/RP0056/risk", headers=HQ).json()
    assert rk["guardrail_en"] and len(rk["factors"]) >= 1
    net = client.get("/networks/NET003", headers=HQ).json()
    assert net["links"] and "leads" in net
    assert client.get("/networks", headers=SI).status_code == 200


def test_review_queues_and_decisions_are_audited(client):
    cards = client.get("/review/identity-cards", headers=HQ, params={"limit": 5}).json()
    assert cards["total"] == 114 and len(cards["cards"]) == 5
    facts = client.get("/review/facts", headers=SI, params={"limit": 3}).json()
    assert facts["facts"]
    fid = facts["facts"][0]["fact_id"]
    r = client.post(f"/facts/{quote(fid)}/decision", headers=SI, json={"action": "reject", "reason": "not a person name"})
    assert r.status_code == 200 and r.json()["audit_seq"] > 0
    rows = client.get("/audit", headers=SI, params={"event_type": "officer_action"}).json()["rows"]
    assert rows[0]["object_id"] == fid and rows[0]["role"] == "SI" and rows[0]["reason"] == "not a person name"
    bad = client.post(f"/facts/{quote('PDP_2025_002:F001')}/decision", headers=SI, json={"action": "accept"})
    assert bad.status_code == 403
    card = cards["cards"][0]["card_id"]
    assert client.post(f"/review/identity-cards/{card}/decision", headers=HQ, json={"decision": "unsure", "reason": "need the FIR copy"}).status_code == 200
    sug = client.get("/cases/MTM_2024_004/legal", headers=SI).json()["suggestions"][0]["suggestion_id"]
    assert client.post(f"/legal/suggestions/{quote(sug)}/decision", headers=SI, json={"action": "accept"}).status_code == 200
    flag = client.get("/cases/MTM_2024_004/legal", headers=SI).json()["flags"][0]["flag_id"]
    assert client.post(f"/legal/flags/{quote(flag, safe='')}/decision", headers=SI, json={"action": "acknowledge"}).status_code == 200
    v = client.get("/audit/verify", headers=HQ).json()
    assert v["ok"]


def test_hotspots(client):
    h = client.get("/hotspots", headers=HQ).json()
    assert sum(len(v) for k, v in h["clusters"].items() if k != "all") >= 4
    si = client.get("/hotspots", headers=SI).json()
    assert all(p["station"] == "MTM" for p in si["points"])


def test_draft_and_ask_endpoints(client):
    r = client.get("/cases/MTM_2021_002/draft", headers=SI, params={"kind": "chargesheet", "lang": "te"})
    assert r.status_code == 200 and r.json()["lang"] == "te" and r.json()["sources"]
    assert client.get("/cases/PDP_2025_002/draft", headers=SI).status_code == 403
    acc = client.post("/cases/MTM_2021_002/draft/accept", headers=SI, json={"kind": "diary", "lang": "en", "text": "officer text", "reason": "test"})
    assert acc.status_code == 200 and acc.json()["edited"] is True
    assert client.get("/cases/MTM_2021_002/drafts", headers=SI).json()["drafts"][0]["kind"] == "diary"
    a = client.post("/ask", headers=SI, json={"question": "cases against Chintala Bhaskar"}).json()
    assert a["intent"] == "cases_against" and a["sources"]["cases"] == ["MTM_2021_002"] and a["audit_seq"] > 0
    h = client.post("/ask", headers=HQ, json={"question": "cases against Chintala Bhaskar"}).json()
    assert len(h["sources"]["cases"]) > 1
    assert "/ask" in client.get("/openapi.json").json()["paths"]
