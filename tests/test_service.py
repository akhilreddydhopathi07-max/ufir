"""P9a service-layer tests: role scoping inside every function.

The central test: for an SI (and a CI and a District Superintendent), no service function — called with the ids, names, vehicle
and phone numbers of out-of-jurisdiction cases — returns any field of an out-of-jurisdiction case. Only the stub
"a linked record exists in <district>; request access from the District office" may come back (for a record in another
station of the user's own district: "a linked record exists in another station in <district> district; …").
"""
from __future__ import annotations

import json
import re
import shutil
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import service as S  # noqa: E402
from src.extract.store import DB_PATH  # noqa: E402
from src.ingest.jurisdiction import station_code_from_case_id  # noqa: E402

pytestmark = pytest.mark.skipif(not DB_PATH.exists(), reason="needs data/ufir.db (run the pipeline first)")
STUB_KEYS = {"restricted", "district", "message", "message_te"}


@pytest.fixture(scope="module")
def db(tmp_path_factory):
    """Work on a copy: decisions written by the tests never touch data/ufir.db."""
    p = tmp_path_factory.mktemp("svc") / "ufir.db"
    shutil.copy(DB_PATH, p)
    S.configure(p)
    yield p
    S.configure(DB_PATH)


def _is_stub(r) -> bool:
    return isinstance(r, dict) and set(r) <= STUB_KEYS | {"decision_blocked"} and r.get("restricted") is True and "District office" in r["message"]


def _secrets(con, user: S.User) -> dict[str, set[str]]:
    """Strings that identify out-of-scope case content and appear nowhere in the user's own records."""
    cases = [r[0] for r in con.execute("SELECT case_id FROM cases")]
    hidden = {c for c in cases if not user.sees(c)}
    vis_text = " ".join(t for c, t in con.execute("SELECT case_id, text FROM documents") if user.sees(c)).lower()
    vis_vals = " ".join(v for c, v in con.execute("SELECT case_id, value_json || normalized_json FROM facts") if user.sees(c)).lower()
    seen = vis_text + " " + vis_vals
    out = {"case_ids": set(hidden), "fact_ids": set(), "doc_ids": set(), "names": set(), "vehicles": set(), "phones": set(), "places": set()}
    for fid, cid, did, field, vj, nj in con.execute("SELECT fact_id, case_id, doc_id, field, value_json, normalized_json FROM facts"):
        if cid not in hidden:
            continue
        out["fact_ids"].add(fid); out["doc_ids"].add(did)
        v, n = json.loads(vj), json.loads(nj)
        cand = {"person": ("names", v.get("name_as_written")), "vehicle": ("vehicles", n.get("canonical")), "phone": ("phones", n.get("canonical")),
                "place": ("places", v.get("name"))}.get(field)
        if cand and cand[1] and len(cand[1]) >= 6 and cand[1].lower() not in seen:
            out[cand[0]].add(cand[1])
    # persons known only from out-of-scope cases
    pc = {}
    for pid, cid in con.execute("SELECT person_id, case_id FROM mention_links"):
        pc.setdefault(pid, set()).add(cid)
    out["person_ids"] = {p for p, cs in pc.items() if not any(user.sees(c) for c in cs)}
    return out


def _patterns(secrets) -> list[tuple[str, re.Pattern]]:
    pats = []
    for kind, vals in secrets.items():
        if not vals:
            continue
        alt = "|".join(re.escape(v) for v in sorted(vals, key=len, reverse=True))
        if kind in ("case_ids", "person_ids"):              # whole ids only (PDP_2025_002 must not match PDP_2025_0021)
            pats.append((kind, re.compile(rf"(?<![A-Z0-9_])(?:{alt})(?![0-9_])")))
        else:
            pats.append((kind, re.compile(alt)))
    return pats


def _leaks(obj, pats) -> list[str]:
    if isinstance(obj, dict) and "query" in obj:          # a search echoes the caller's own query back; that is not record content
        obj = {k: v for k, v in obj.items() if k != "query"}
    s = json.dumps(obj, ensure_ascii=False, default=str)
    return [f"{kind}:{m}" for kind, pat in pats for m in set(pat.findall(s))]


def _calls(user: S.User, con, sec):
    """Every public service function, with arguments that point at out-of-scope records wherever the function takes one."""
    hid_cases = sorted(sec["case_ids"])
    some = hid_cases[:: max(1, len(hid_cases) // 40)]          # a spread of out-of-scope cases (all districts, all years)
    hid_docs = [d for (d,) in con.execute("SELECT doc_id FROM documents") if d.split("/")[0] in set(some)]
    hid_facts = [f for (f,) in con.execute("SELECT fact_id FROM facts") if f.split(":")[0] in set(some)][:200]
    sugg = [s for (s,) in con.execute("SELECT suggestion_id FROM legal_suggestions") if s.split(":")[0] in set(some)][:60]
    flags = [f for (f,) in con.execute("SELECT flag_id FROM consistency_flags") if f.split(":")[0] in set(some)][:60]
    persons = [p for (p,) in con.execute("SELECT person_id FROM resolved_persons")]
    nets = [n for (n,) in con.execute("SELECT network_id FROM networks")]
    cards = [c for (c,) in con.execute("SELECT card_id FROM identity_review_cards")]
    queries = sorted(sec["names"])[:60] + sorted(sec["vehicles"])[:20] + sorted(sec["phones"])[:20] + some[:20] + sorted(sec["places"])[:20]
    yield "list_cases", S.list_cases(user, limit=1000)
    yield "list_persons", S.list_persons(user)
    yield "list_networks", S.list_networks(user, min_size=2)
    yield "identity_review_cards", S.identity_review_cards(user, limit=500, include_decided=True)
    yield "low_confidence_facts", S.low_confidence_facts(user, limit=5000, include_decided=True)
    yield "hotspots", S.hotspots(user)
    yield "audit_log", S.audit_log(user, limit=10 ** 6)
    yield "verify_audit", S.verify_audit(user)
    for q in queries:
        yield f"search({q})", S.search(user, q)
        yield f"search_persons({q})", S.search_persons(user, q)
    for c in some:
        for name, fn in (("get_case", lambda c: S.get_case(user, c)), ("get_case_te", lambda c: S.get_case(user, c, "te")),
                         ("get_facts", lambda c: S.get_facts(user, c)), ("get_legal", lambda c: S.get_legal(user, c)),
                         ("audit_log_case", lambda c: S.audit_log(user, case_id=c))):
            r = fn(c)
            assert _is_stub(r), (name, c, r)
            yield f"{name}({c})", r
    for c in some[:15]:                                      # P9c: drafts
        for name, fn in (("get_draft", lambda c: S.get_draft(user, c, "chargesheet", "te")), ("get_draft_diary", lambda c: S.get_draft(user, c, "diary")),
                         ("list_drafts", lambda c: S.list_drafts(user, c)), ("accept_draft", lambda c: S.accept_draft(user, c, "chargesheet", "en", "x"))):
            r = fn(c)
            assert _is_stub(r), (name, c, r)
            yield f"{name}({c})", r
    for v in sorted(sec["vehicles"])[:10]:                    # P9c: query helpers
        yield f"persons_linked_to(vehicle={v})", S.persons_linked_to(user, vehicle=v)
    for ph in sorted(sec["phones"])[:10]:
        yield f"persons_linked_to(phone={ph})", S.persons_linked_to(user, phone=ph)
    for dname in ("East Godavari", "Guntur", "Krishna"):
        yield f"cases_between({dname})", S.cases_between(user, district=dname, start="2021-01-01", end="2026-12-31")
    yield "repeat_offenders", S.repeat_offenders(user)
    yield "get_draft(own case)", S.get_draft(user, sorted(c for c in con.execute("SELECT case_id FROM cases").fetchall() if user.sees(c[0]))[0][0])
    for d in hid_docs:
        r = S.get_document(user, d)
        assert _is_stub(r), (d, r)
        yield f"get_document({d})", r
    for p in persons:
        yield f"get_person({p})", S.get_person(user, p)
        yield f"get_risk_card({p})", S.get_risk_card(user, p)
        yield f"person_network({p})", S.person_network(user, p)
    for n in nets:
        yield f"get_network({n})", S.get_network(user, n)
    # writes: every decision on an out-of-scope object is refused with the stub and writes nothing
    before = sqlite3.connect(S._DB["path"]).execute("SELECT COUNT(*) FROM audit_log").fetchone()[0]
    for f in hid_facts:
        r = S.decide_fact(user, f, "edit", {"x": 1}, "test")
        assert _is_stub(r), (f, r)
        yield f"decide_fact({f})", r
    for s in sugg:
        r = S.decide_legal_suggestion(user, s, "reject", "test")
        assert _is_stub(r)
        yield f"decide_legal({s})", r
    for f in flags:
        r = S.decide_consistency_flag(user, f, "dismiss", "test")
        assert _is_stub(r)
        yield f"decide_flag({f})", r
    decidable = {c["card_id"] for c in S.identity_review_cards(user, limit=500, include_decided=True)["cards"] if c["can_decide"]}
    for c in cards:
        r = S.decide_identity_card(user, c, "unsure", "test")
        assert r.get("ok") if c in decidable else _is_stub(r), (c, r)
        yield f"decide_identity_card({c})", r
    after = sqlite3.connect(S._DB["path"]).execute("SELECT COUNT(*) FROM audit_log").fetchone()[0]
    yield "_audit_rows_written", {"written": after - before, "expected": len(decidable)}


@pytest.mark.parametrize("uid", ["si_mtm", "ci_mtm", "ds_krishna"])
def test_no_function_returns_any_field_of_an_out_of_jurisdiction_case(db, uid):
    user = S.demo_user(uid)
    con = sqlite3.connect(db)
    sec = _secrets(con, user)
    assert sec["case_ids"] and sec["names"] and sec["fact_ids"]
    pats = _patterns(sec)
    leaks, n = [], 0
    for name, out in _calls(user, con, sec):
        n += 1
        if name == "_audit_rows_written":
            # only identity cards fully inside the jurisdiction may be decided; nothing else may be written
            assert out["written"] == out["expected"], out
            continue
        for leak in _leaks(out, pats):
            leaks.append(f"{name} → {leak}")
    assert n > 300
    assert not leaks, leaks[:20]


def test_restricted_answer_is_only_the_stub(db):
    si = S.demo_user("si_mtm")
    r = S.get_case(si, "PDP_2025_002")
    assert set(r) == STUB_KEYS
    assert r["message"] == "a linked record exists in East Godavari; request access from the District office"


def test_own_district_stub_names_another_station(db):
    """P10b: for an SI or CI, a record in another station of their own district is not described as if it were in another district."""
    for uid in ("si_mtm", "ci_mtm"):
        r = S.get_case(S.demo_user(uid), "GNV_2021_004")          # Gannavaram: Krishna district, outside MTM station and MTM circle
        assert set(r) == STUB_KEYS
        assert r["message"] == "a linked record exists in another station in Krishna district; request access from the District office"
        assert "మరో స్టేషన్" in r["message_te"]
        assert S.get_case(S.demo_user(uid), "PDP_2025_002")["message"] == "a linked record exists in East Godavari; request access from the District office"
    assert not S.get_case(S.demo_user("ds_krishna"), "GNV_2021_004").get("restricted")


def test_scope_sizes_follow_the_jurisdiction_master(db):
    con = sqlite3.connect(db)
    cases = [r[0] for r in con.execute("SELECT case_id FROM cases")]
    for uid, role in (("si_mtm", "SI"), ("ci_mtm", "CI"), ("ds_krishna", "DS"), ("hq", "HQ")):
        u = S.demo_user(uid)
        assert u.role == role
        expected = sum(1 for c in cases if station_code_from_case_id(c) in u.stations)
        assert S.list_cases(u, limit=1000)["total"] == expected
    si, ci, ds, hq = (S.demo_user(u) for u in ("si_mtm", "ci_mtm", "ds_krishna", "hq"))
    assert si.stations < ci.stations < ds.stations < hq.stations
    assert S.list_cases(hq, limit=1000)["total"] == len(cases)


def test_search_any_spelling_and_script(db):
    hq = S.demo_user("hq")
    for q in ("చ. భాస్కర్", "Chintala Bhaskar", "C. Bhaskar", "BHASKAR CHINTALA"):
        r = S.search(hq, q)
        assert any(p["name"] == "Chintala Bhaskar" for p in r["persons"]), q


def test_identity_card_counts_and_decision_scope(db):
    hq, si = S.demo_user("hq"), S.demo_user("si_mtm")
    assert S.identity_review_cards(hq, limit=0)["total"] == 114
    si_cards = S.identity_review_cards(si, limit=500)["cards"]
    blocked = next(c for c in si_cards if not c["can_decide"])
    r = S.decide_identity_card(si, blocked["card_id"], "same_person", "looks the same")
    assert r.get("decision_blocked") and _is_stub(r)
    ok = S.decide_identity_card(hq, blocked["card_id"], "different_people", "fathers' names differ")
    assert ok["ok"] and ok["audit_seq"] > 0
    assert S.identity_review_cards(hq, limit=0)["total"] == 113                      # decided cards leave the open queue
    assert S.verify_audit(hq)["ok"]


def test_officer_decisions_are_audited_with_before_and_after(db):
    si = S.demo_user("si_mtm")
    con = sqlite3.connect(db)
    fid = next(f for (f,) in con.execute("SELECT fact_id FROM facts WHERE status='needs_review'") if si.sees(f.split(":")[0]))
    r = S.decide_fact(si, fid, "edit", {"name_as_written": "Corrected Name"}, "spelling in the FIR")
    assert r["ok"]
    row = sqlite3.connect(db).execute("SELECT actor_id, role, jurisdiction, event_type, action, before_json, after_json, reason FROM audit_log WHERE seq=?",
                                      (r["audit_seq"],)).fetchone()
    assert row[:5] == ("si_mtm", "SI", "MTM", "officer_action", "edit") and row[7] == "spelling in the FIR"
    assert json.loads(row[5])["value"] and json.loads(row[6])["officer_value"] == {"name_as_written": "Corrected Name"}
    facts = S.get_facts(si, fid.split(":")[0])["facts"]
    assert next(f for f in facts if f["fact_id"] == fid)["officer_decision"]["action"] == "edit"
    assert S.verify_audit(si)["ok"]


def test_legal_edit_must_be_a_verified_section(db):
    si = S.demo_user("si_mtm")
    con = sqlite3.connect(db)
    sid = next(s for (s,) in con.execute("SELECT suggestion_id FROM legal_suggestions") if si.sees(s.split(":")[0]))
    assert "error" in S.decide_legal_suggestion(si, sid, "edit", "x", "A.P. Excise Act, 1968 s.999")
    assert S.decide_legal_suggestion(si, sid, "edit", "charge is s.34(e)", "A.P. Excise Act, 1968 s.34(e)")["ok"]


def test_risk_factors_hidden_when_person_has_records_outside_scope(db):
    hq, ds = S.demo_user("hq"), S.demo_user("ds_krishna")
    full = S.get_risk_card(hq, "RP0056")
    assert full["band"] == "high" and len(full["factors"]) >= 1 and full["band_text_en"].startswith("High — top")
    part = S.get_risk_card(ds, "RP0056")                 # Kakarla Siva: Krishna cases visible, East Godavari / Guntur cases not
    assert part["factors"] is None and part["summary"] is None and part["factors_restricted"]
    assert all(_is_stub(s) for s in part["factors_restricted"])
