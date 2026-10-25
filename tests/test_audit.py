"""P9a audit-log tests: the hash chain verifies, UPDATE / DELETE are refused, and tampering with any single row is detected."""
from __future__ import annotations

import json
import shutil
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.audit.log import GENESIS, append, append_many, head, row_hash, verify_chain  # noqa: E402
from src.extract.store import DB_PATH  # noqa: E402


def _entries(n):
    return [{"actor_type": "ai", "actor_id": "extractor", "event_type": "ai_output", "object_type": "fact", "object_id": f"X_2025_001:F{i:03d}",
             "case_id": "X_2025_001", "scope_stations": ["MTM"], "action": "auto_accepted", "after": {"value": i, "confidence": 0.9},
             "model_version": "rules@test"} for i in range(1, n + 1)]


@pytest.fixture()
def con():
    c = sqlite3.connect(":memory:")
    append_many(c, _entries(20))
    append(c, {"actor_type": "officer", "actor_id": "si_mtm", "role": "SI", "jurisdiction": "MTM", "event_type": "officer_action",
               "object_type": "fact", "object_id": "X_2025_001:F003", "case_id": "X_2025_001", "scope_stations": ["MTM"], "action": "edit",
               "before": {"value": 3}, "after": {"value": 4}, "reason": "quantity misread"})
    return c


def _drop_triggers(c):
    c.execute("DROP TRIGGER audit_no_update")
    c.execute("DROP TRIGGER audit_no_delete")


def test_chain_verifies_and_links(con):
    r = verify_chain(con)
    assert r["ok"] and r["rows_checked"] == 21 and r["head_seq"] == 21
    first = con.execute("SELECT prev_hash FROM audit_log WHERE seq=1").fetchone()[0]
    assert first == GENESIS
    for seq in range(2, 22):
        prev = con.execute("SELECT prev_hash FROM audit_log WHERE seq=?", (seq,)).fetchone()[0]
        assert prev == con.execute("SELECT row_hash FROM audit_log WHERE seq=?", (seq - 1,)).fetchone()[0]
    assert head(con) == (21, r["head_hash"])


def test_officer_action_keeps_before_after_role_reason(con):
    row = con.execute("SELECT role, jurisdiction, action, before_json, after_json, reason FROM audit_log WHERE seq=21").fetchone()
    assert row[0] == "SI" and row[1] == "MTM" and row[2] == "edit" and row[5] == "quantity misread"
    assert json.loads(row[3]) == {"value": 3} and json.loads(row[4]) == {"value": 4}


def test_update_and_delete_are_refused(con):
    with pytest.raises(sqlite3.DatabaseError):
        con.execute("UPDATE audit_log SET reason='x' WHERE seq=5")
    with pytest.raises(sqlite3.DatabaseError):
        con.execute("DELETE FROM audit_log WHERE seq=5")
    assert verify_chain(con)["ok"]


def test_tampering_with_one_row_is_detected(con):
    _drop_triggers(con)                                   # a deliberate attacker removes the guard first
    con.execute("UPDATE audit_log SET after_json=? WHERE seq=7", (json.dumps({"value": 700, "confidence": 0.9}),))
    r = verify_chain(con)
    assert not r["ok"] and r["first_bad_seq"] == 7 and "modified" in r["reason"]


def test_tampering_and_rehashing_one_row_breaks_the_next_link(con):
    _drop_triggers(con)
    cols = ["seq", "ts", "actor_type", "actor_id", "role", "jurisdiction", "event_type", "object_type", "object_id", "case_id",
            "scope_stations", "action", "before_json", "after_json", "reason", "model_version", "prev_hash"]
    row = dict(zip(cols, con.execute(f"SELECT {', '.join(cols)} FROM audit_log WHERE seq=21").fetchone()))
    row["reason"] = "nothing to see"
    con.execute("UPDATE audit_log SET reason=?, row_hash=? WHERE seq=21", (row["reason"], row_hash(row)))
    assert verify_chain(con)["ok"]                        # the head row can be re-hashed (see the anchoring note in log.py) ...
    _drop_triggers(con)                                   # verify_chain re-creates the guards; drop them again
    row7 = dict(zip(cols, con.execute(f"SELECT {', '.join(cols)} FROM audit_log WHERE seq=7").fetchone()))
    row7["action"] = "queued_for_review"
    con.execute("UPDATE audit_log SET action=?, row_hash=? WHERE seq=7", (row7["action"], row_hash(row7)))
    r = verify_chain(con)                                 # ... but any earlier row breaks the link of the row after it
    assert not r["ok"] and r["first_bad_seq"] == 8 and "link" in r["reason"]


def test_deleting_a_row_is_detected(con):
    _drop_triggers(con)
    con.execute("DELETE FROM audit_log WHERE seq=10")
    r = verify_chain(con)
    assert not r["ok"] and r["first_bad_seq"] == 11


@pytest.mark.skipif(not DB_PATH.exists(), reason="needs data/ufir.db")
def test_backfill_is_idempotent_and_chain_holds(tmp_path):
    from src.audit.backfill import backfill
    db = tmp_path / "ufir.db"
    shutil.copy(DB_PATH, db)
    c = sqlite3.connect(db)
    c.execute("DROP TABLE IF EXISTS audit_log")
    first = backfill(c)
    assert first["appended"] > 0
    for t in ("fact", "legal_suggestion", "consistency_flag", "identity_review_card", "identity_merge"):
        assert first["by_type"].get(t, 0) > 0, t
    assert backfill(c)["appended"] == 0
    assert verify_chain(c)["ok"]
