"""P9c "Ask u-FIR" tests: question types recognised in English / transliterated Telugu / Telugu script; the same question asked by
SI, CI, District Superintendent and HQ returns correctly scoped answers; zero leakage across the suite; every question logged."""
from __future__ import annotations

import json
import shutil
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from src import service as S  # noqa: E402
from src.extract.store import DB_PATH  # noqa: E402
from src.chat.assistant import EXAMPLES, answer, parse  # noqa: E402
from test_service import _patterns, _secrets  # noqa: E402

pytestmark = pytest.mark.skipif(not DB_PATH.exists(), reason="needs data/ufir.db (run the pipeline first)")

SUITE = [  # (question, expected intent)
    ("cases against Chintala Bhaskar", "cases_against"), ("Bhaskar meeda kesulu", "cases_against"), ("చ. భాస్కర్ పై కేసులు", "cases_against"),
    ("cases against Kakarla Siva", "cases_against"), ("కాకర్ల శివ పై కేసులు", "cases_against"), ("cases against Gopi Madala", "cases_against"),
    ("cases agianst Tummala Mastan Basha", "cases_against"),
    ("who is linked to vehicle AP07BJ3085", "linked_to"), ("vahanam AP16DA3571 evaridi", "linked_to"), ("phone 6860765265 evaridi", "linked_to"),
    ("who used AP 07 BJ-3085", "linked_to"),
    ("cases in Machilipatnam between 2021 and 2023", "cases_in_place"), ("Krishna district lo 2024 kesulu", "cases_in_place"),
    ("cases at Amalapuram since 2025", "cases_in_place"), ("cases in Guntur before 2023", "cases_in_place"),
    ("repeat offenders in my jurisdiction", "repeat_offenders"), ("malli malli nerasthulu", "repeat_offenders"),
    ("sections suggested for MTM_2021_002", "sections_for_case"), ("sections suggested for PDP_2025_002", "sections_for_case"),
    ("sectons for RCP_2023_007", "sections_for_case"),
    ("my pending review items", "my_pending"), ("naa pending panulu", "my_pending"),
    ("network of Kakarla Siva", "network_of"), ("Kakarla Siva mutha", "network_of"), ("network of Chintala Bhaskar", "network_of"),
    ("what is the weather today", None),
]
USERS = ["si_mtm", "ci_mtm", "ds_krishna", "hq"]


@pytest.fixture(scope="module")
def db(tmp_path_factory):
    p = tmp_path_factory.mktemp("chat") / "ufir.db"
    shutil.copy(DB_PATH, p)
    S.configure(p)
    yield p
    S.configure(DB_PATH)


def test_suite_size_and_intents():
    assert len(SUITE) >= 20
    for q, intent in SUITE:
        assert parse(q).intent == intent, q
    for intent, exs in EXAMPLES.items():
        for e in exs:
            assert parse(e).intent == intent, e


@pytest.mark.parametrize("uid", USERS)
def test_no_leakage_and_every_answer_logged(db, uid):
    user = S.demo_user(uid)
    con = sqlite3.connect(db)
    pats = _patterns(_secrets(con, user))
    before = con.execute("SELECT MAX(seq) FROM audit_log").fetchone()[0]
    leaks = []
    for q, _ in SUITE:
        a = answer(user, q)
        assert all(user.sees(c) for c in a["sources"]["cases"]), (uid, q)
        assert all(user.sees(f.split(":")[0]) for f in a["sources"]["facts"]), (uid, q)
        # what the officer typed (question, parsed slots, the title that names it) is their own input, not record content
        body = json.dumps({k: v for k, v in a.items() if k not in ("question", "slots", "title")}, ensure_ascii=False)
        leaks += [f"{q} → {kind}:{m}" for kind, pat in pats for m in set(pat.findall(body))]
        for r in a["restricted"]:
            assert set(r) == {"restricted", "district", "message", "message_te"}
    assert not leaks, leaks[:10]
    rows = con.execute("SELECT event_type, actor_id, role, before_json FROM audit_log WHERE seq>?", (before,)).fetchall()
    assert len(rows) == len(SUITE) and all(r[0] == "query" and r[1] == uid for r in rows)
    assert [json.loads(r[3])["question"] for r in rows] == [q for q, _ in SUITE]
    assert S.verify_audit(user)["ok"]


def _cases(uid, q):
    return set(answer(S.demo_user(uid), q, log=False)["sources"]["cases"])


def test_same_question_scoped_by_role(db):
    q = "cases against Chintala Bhaskar"
    si, ci, ds, hq = (_cases(u, q) for u in USERS)
    assert si == {"MTM_2021_002"}
    assert {"MTM_2021_002", "RCP_2023_007", "AMP_2024_007"} <= hq
    assert si <= ci <= ds <= hq and si != hq
    for uid, got in zip(USERS, (si, ci, ds, hq)):
        u = S.demo_user(uid)
        assert all(u.sees(c) for c in got)
    stubs = {r["district"] for r in answer(S.demo_user("si_mtm"), q, log=False)["restricted"]}
    assert {"East Godavari", "Guntur"} <= stubs
    assert not answer(S.demo_user("hq"), q, log=False)["restricted"]


def test_out_of_jurisdiction_questions_get_only_the_stub(db):
    si = answer(S.demo_user("si_mtm"), "sections suggested for PDP_2025_002", log=False)
    assert not si["lines"] and not si["sources"]["cases"] and si["restricted"][0]["district"] == "East Godavari"
    hq = answer(S.demo_user("hq"), "sections suggested for PDP_2025_002", log=False)
    assert hq["lines"] and hq["sources"]["cases"] == ["PDP_2025_002"]
    amp_si = answer(S.demo_user("si_mtm"), "cases at Amalapuram since 2025", log=False)
    assert not amp_si["items"] and amp_si["restricted"][0]["district"] == "East Godavari"
    assert _cases("hq", "cases at Amalapuram since 2025")


def test_vehicle_question_is_scoped(db):
    si = _cases("si_mtm", "who is linked to vehicle AP07BJ3085")
    hq = _cases("hq", "who is linked to vehicle AP07BJ3085")
    assert si < hq and all(c.startswith("MTM_") for c in si)


def test_unrecognised_question_lists_the_question_types(db):
    a = answer(S.demo_user("hq"), "what is the weather today", log=False)
    assert not a["recognised"] and set(a["examples"]) == set(EXAMPLES)


def test_typed_initial_keeps_name_search_narrow(db):
    """The P9c containment boost ("Bhaskar" finds "Chintala Bhaskar") must not let "Ch. Bhaskar" pull in Kotha / Bathula Bhaskar —
    the demo script's Telugu search returns one person."""
    hq = S.demo_user("hq")
    assert [p["person_id"] for p in S.search_persons(hq, "చ. భాస్కర్")["persons"]] == ["RP0065"]
    assert len(S.search_persons(hq, "Bhaskar")["persons"]) > 1
