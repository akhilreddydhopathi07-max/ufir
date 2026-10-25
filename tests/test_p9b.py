"""P9b tests: the demo store used by a fresh clone / the hosted app, and the plain-language review wording."""
from __future__ import annotations

import os
import sqlite3
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import demo_db, service as S  # noqa: E402
from src.audit.log import verify_chain  # noqa: E402
from src.ui import explain as X  # noqa: E402

needs_demo = pytest.mark.skipif(not demo_db.DEMO_GZ.exists(), reason="demo/ufir_demo.db.gz not built")


@pytest.fixture()
def demo_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("UFIR_DEMO_DIR", str(tmp_path))
    yield tmp_path
    S.configure(S.DB_PATH)


@needs_demo
def test_demo_store_is_complete_and_chain_verifies(demo_dir):
    info = demo_db.ensure_runtime_copy()
    con = sqlite3.connect(info["path"])
    counts = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
              for t in ("cases", "documents", "facts", "audit_log", "identity_review_cards", "legal_suggestions", "risk_scores", "networks")}
    assert counts["cases"] == 300 and all(v > 0 for v in counts.values()), counts
    assert verify_chain(con)["ok"]
    assert con.execute("SELECT COUNT(*) FROM officer_decisions").fetchone()[0] == 0     # the demo starts with no decisions
    for t in demo_db.BUILD_ONLY_TABLES:
        assert not con.execute("SELECT 1 FROM sqlite_master WHERE name=?", (t,)).fetchone()


@needs_demo
def test_app_falls_back_to_demo_store_without_local_db(demo_dir, monkeypatch):
    monkeypatch.setattr(S, "DB_PATH", demo_dir / "absent" / "ufir.db")      # as on a fresh clone: no data/ufir.db
    info = S.select_store()
    assert info["mode"] == "demo" and Path(S._DB["path"]) == info["path"]
    si = S.demo_user("si_mtm")
    assert S.list_cases(si)["total"] > 0
    r = S.decide_fact(si, S.low_confidence_facts(si, limit=1)["facts"][0]["fact_id"], "accept", reason="demo")
    assert r["ok"]                                                            # decisions work in demo mode
    assert S.verify_audit(si)["ok"]


@needs_demo
def test_demo_copy_resets_after_the_period(demo_dir):
    info = demo_db.ensure_runtime_copy()
    con = sqlite3.connect(info["path"])
    con.execute("CREATE TABLE scratch (x)"); con.commit(); con.close()
    assert demo_db.ensure_runtime_copy()["created"] == info["created"]          # still fresh: the same copy (and the change) is kept
    stamp = info["path"].with_name(info["path"].name + ".created")
    stamp.write_text(str(time.time() - (demo_db.RESET_HOURS + 1) * 3600))     # pretend the copy is a day old
    again = demo_db.ensure_runtime_copy()
    con = sqlite3.connect(again["path"])
    assert not con.execute("SELECT 1 FROM sqlite_master WHERE name='scratch'").fetchone()


def test_missing_store_is_an_error_not_an_empty_file(tmp_path):
    missing = tmp_path / "nope.db"
    with pytest.raises(FileNotFoundError):
        S._connect(missing)
    assert not missing.exists()


# ------------------------------------------------------------------------------------------------ plain-language review wording
A = {"person_id": "RP1", "spellings": ["Gopi Madala", "MADALA GOPI"], "roles": ["accused"], "relation_names": ["s/o Basha"],
     "villages": ["Bhatlapalem"], "ages": ["26 (2023)"], "vehicles": ["AP07BJ3085"]}
B = {"person_id": "RP2", "spellings": ["Gopi"], "roles": ["accused"], "relation_names": ["s/o Basha"], "villages": ["Bhatlapalem"],
     "ages": ["24 (2021)"], "vehicles": ["AP07BJ3085"]}
C = {"person_id": "RP3", "spellings": ["Maddala Gopi Krishna"], "roles": ["witness"], "relation_names": ["s/o Koteswara Rao"],
     "villages": ["Palapadu"], "ages": ["41 (2021)"], "vehicles": []}


def test_pair_sentence_says_what_agrees_and_differs():
    s = X.pair_sentence(A, B).lower()
    assert "same vehicle (ap07bj3085)" in s and "same village" in s and "same father's" in s and "ages fit" in s and "different spelling" in s
    t = X.pair_sentence(A, C).lower()
    assert "father's / husband's name differs" in t and "different village" in t and "ages do not fit" in t and "witness" in t
    assert X.pair_sentence(A, B, "te").lower() != s                                    # Telugu wording exists


def test_relation_names_with_and_without_surname_agree():
    a = dict(A, relation_names=["s/o Kotha Ravi"]); b = dict(B, relation_names=["s/o Ravi"])
    assert "same father's" in X.pair_sentence(a, b).lower()


def test_no_internal_codes_reach_the_officer():
    for code in ("queue: constraint_conflict_in_cluster", "queue: context_strong_but_name_weak", "queue: score_in_review_band",
                 "queue: role_gate: witness/officer vs accused", "changes network membership", "recent case (2026)"):
        for lang in ("en", "te"):
            txt = X.reason_text(code, lang)
            assert "queue:" not in txt and "_" not in txt, txt
    for k in X.PENALTY_TEXT:
        assert "_" not in X.penalty_text(k)
    assert X.match_strength(0.96) == "Strong match" and X.match_strength(0.91) == "Moderate match"
