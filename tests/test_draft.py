"""P9c draft tests: no unsupported line in any draft (re-rendered from its cited sources), the charge sheet draft never reads
the real charge sheet, placeholders instead of guesses, officer decisions take precedence, accepting a draft is audited."""
from __future__ import annotations

import json
import shutil
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import service as S  # noqa: E402
from src.draft.build import build, to_text, verify_line  # noqa: E402
from src.draft.templates import PH, T  # noqa: E402
from src.extract.store import DB_PATH  # noqa: E402

pytestmark = pytest.mark.skipif(not DB_PATH.exists(), reason="needs data/ufir.db (run the pipeline first)")


@pytest.fixture(scope="module")
def con():
    c = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    yield c
    c.close()


def _all_cases(con):
    return [r[0] for r in con.execute("SELECT case_id FROM cases ORDER BY case_id")]


def test_every_line_of_every_draft_is_supported(con):
    """All 300 cases × {charge sheet, next diary} × {English, Telugu}: every line re-renders from its sources, every source
    exists inside the draft's basis, and template-only lines carry no case content."""
    problems, lines = [], 0
    for cid in _all_cases(con):
        for kind in ("chargesheet", "diary"):
            for lang in ("en", "te"):
                d = build(con, cid, kind, lang)
                for s in d["sections"]:
                    for ln in s["lines"]:
                        lines += 1
                        problems += [(cid, kind, lang, ln["tid"], p) for p in verify_line(d["_ctx"], ln, lang)]
                        if not ln["sources"]:
                            assert not ln["slots"], ln
    assert lines > 30000
    assert problems == []


def test_chargesheet_draft_never_reads_the_real_chargesheet(con):
    cases = [r[0] for r in con.execute("SELECT DISTINCT case_id FROM documents WHERE doc_type='chargesheet'")]
    assert cases
    for cid in cases:
        d = build(con, cid, "chargesheet", "en")
        cs_docs = {r[0] for r in con.execute("SELECT doc_id FROM documents WHERE case_id=? AND doc_type='chargesheet'", (cid,))}
        assert set(d["excluded_documents"]) == cs_docs and not (set(d["basis_documents"]) & cs_docs)
        ctx = d["_ctx"]
        for s in d["sections"]:
            for ln in s["lines"]:
                for ref in ln["sources"]:
                    if ref in ctx.facts:
                        assert ctx.facts[ref]["doc_id"] not in cs_docs


def test_missing_items_are_placeholders_not_guesses(con):
    d = build(con, "MTM_2021_002", "chargesheet", "en")
    text = to_text(d)
    for must in ("In the court of: " + PH["en"], "Date of submission: " + PH["en"], "Investigating officer (name, rank): " + PH["en"],
                 "Status (arrested / on bail / in custody / absconding): " + PH["en"]):
        assert must in text
    assert d["n_placeholders"] >= 7
    # a case without a vehicle in the record gets a vehicle placeholder, not an invented one
    no_vehicle = next(c for c in _all_cases(con) if not con.execute("SELECT 1 FROM facts WHERE case_id=? AND field='vehicle'", (c,)).fetchone())
    assert "Vehicle: " + PH["en"] in to_text(build(con, no_vehicle, "chargesheet", "en"))


def test_every_template_has_english_and_telugu():
    for tid, (en, te) in T.items():
        assert en and te, tid
        fields = lambda s: sorted(set(__import__("re").findall(r"{(\w+)}", s)))  # noqa: E731
        assert fields(en) == fields(te), tid


def test_drafts_are_scoped_and_acceptance_is_audited(tmp_path):
    db = tmp_path / "ufir.db"
    shutil.copy(DB_PATH, db)
    S.configure(db)
    try:
        si = S.demo_user("si_mtm")
        r = S.get_draft(si, "PDP_2025_002", "chargesheet", "en")
        assert set(r) == {"restricted", "district", "message", "message_te"}
        assert S.accept_draft(si, "PDP_2025_002", "chargesheet", "en", "x").get("restricted")
        d = S.get_draft(si, "MTM_2021_002", "chargesheet", "te")
        assert d["lang"] == "te" and d["n_lines"] > 20 and d["sources"]
        edited = d["text"].replace(PH["te"], "మచిలీపట్నం JFCM కోర్టు", 1)
        out = S.accept_draft(si, "MTM_2021_002", "chargesheet", "te", edited, "court filled in")
        assert out["ok"] and out["edited"] and out["placeholders_left"] == d["n_placeholders"] - 1
        row = sqlite3.connect(db).execute("SELECT action, before_json, after_json, role FROM audit_log WHERE seq=?", (out["audit_seq"],)).fetchone()
        assert row[0] == "accept_edited" and row[3] == "SI"
        assert json.loads(row[1])["generated_text"] == d["text"] and json.loads(row[2])["officer_text"] == edited
        assert S.list_drafts(si, "MTM_2021_002")["drafts"][0]["edited"] is True
        assert S.verify_audit(si)["ok"]
    finally:
        S.configure(DB_PATH)


def test_officer_accepted_sections_replace_pending_suggestions(tmp_path):
    db = tmp_path / "ufir.db"
    shutil.copy(DB_PATH, db)
    S.configure(db)
    try:
        si = S.demo_user("si_mtm")
        before = S.get_draft(si, "MTM_2021_002", "chargesheet", "en")
        assert any(ln["tid"] == "sec_pending" for s in before["sections"] for ln in s["lines"])
        sug = next(s for s in S.get_legal(si, "MTM_2021_002")["suggestions"] if s["tier"] == "core")
        assert S.decide_legal_suggestion(si, sug["suggestion_id"], "accept", "charged")["ok"]
        after = S.get_draft(si, "MTM_2021_002", "chargesheet", "en")
        lines = [ln for s in after["sections"] for ln in s["lines"]]
        acc = [ln for ln in lines if ln["tid"] == "sec_accepted"]
        assert len(acc) == 1 and sug["citation"] in acc[0]["text"] and not any(ln["tid"] == "sec_pending" for ln in lines)
        assert any(r.startswith("DEC:") for r in acc[0]["sources"])
    finally:
        S.configure(DB_PATH)
