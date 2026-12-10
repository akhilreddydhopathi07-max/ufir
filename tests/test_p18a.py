"""P18a: the name index is keyed on the tables it reads, not on the file's modification time.

The audit trail and officer decisions live in the same file as the cases, so every logged action changes the file's time.
These tests use an invented store."""
import json
import os
import sqlite3

import src.service as S

SCHEMA = """
CREATE TABLE cases (case_id TEXT PRIMARY KEY, station TEXT, district TEXT, cr_no TEXT, fir_date TEXT, n_documents INTEGER);
CREATE TABLE facts (fact_id TEXT PRIMARY KEY, case_id TEXT, field TEXT, value_json TEXT, status TEXT);
CREATE TABLE mention_links (fact_id TEXT, person_id TEXT, case_id TEXT, role TEXT);
CREATE TABLE resolved_persons (person_id TEXT PRIMARY KEY, canonical_name TEXT);
CREATE TABLE other_log (n INTEGER);
"""


def _store(path, n=3):
    con = sqlite3.connect(path)
    con.executescript(SCHEMA)
    for i in range(n):
        _add(con, i)
    con.commit()
    con.close()


def _add(con, i):
    con.execute("INSERT INTO cases VALUES (?,?,?,?,?,1)", (f"C{i}", "Station A", "District A", f"{i}/2025", "2025-01-01"))
    con.execute("INSERT INTO facts VALUES (?,?,?,?,?)", (f"F{i}", f"C{i}", "person", json.dumps({"name_as_written": f"Person {i}"}), "ok"))
    con.execute("INSERT INTO mention_links VALUES (?,?,?,?)", (f"F{i}", f"P{i}", f"C{i}", "accused"))
    con.execute("INSERT INTO resolved_persons VALUES (?,?)", (f"P{i}", f"Person {i}"))


def _touch_later(path):
    st = os.stat(path)
    os.utime(path, (st.st_atime + 5, st.st_mtime + 5))


def test_index_survives_writes_to_other_tables(tmp_path):
    p = tmp_path / "s.db"
    _store(p)
    before = S._DB["path"]
    try:
        S.configure(p)
        first = S._idx()
        assert len(first["cases"]) == 3 and len(first["spell_index"]) == 3
        con = sqlite3.connect(p)                             # what an audit entry or an officer decision does: another table, same file
        con.execute("INSERT INTO other_log VALUES (1)")
        con.commit(); con.close()
        _touch_later(p)                                      # the file's time has certainly moved
        assert S._idx() is first                             # ... and the index was not rebuilt
        con = S._con()                                       # the service's own decisions table is created without a rebuild either
        con.execute("INSERT INTO officer_decisions(object_type, object_id, action) VALUES ('fact', 'F0', 'accept')")
        con.commit(); con.close()
        _touch_later(p)
        assert S._idx() is first
    finally:
        S.configure(before)


def test_index_rebuilds_when_its_tables_change(tmp_path):
    p = tmp_path / "s.db"
    _store(p)
    before = S._DB["path"]
    try:
        S.configure(p)
        first = S._idx()
        con = sqlite3.connect(p)
        _add(con, 3)                                         # a new case with a new person
        con.commit(); con.close()
        _touch_later(p)
        second = S._idx()
        assert second is not first and "C3" in second["cases"] and "P3" in second["mentions"]
        con = sqlite3.connect(p)
        con.execute("DELETE FROM mention_links WHERE person_id = 'P3'")
        con.commit(); con.close()
        _touch_later(p)
        assert "P3" not in S._idx()["mentions"]
    finally:
        S.configure(before)


def test_index_rebuilds_for_a_replaced_file_and_on_configure(tmp_path):
    p, q = tmp_path / "s.db", tmp_path / "new.db"
    _store(p)
    before = S._DB["path"]
    try:
        S.configure(p)
        first = S._idx()
        _store(q)                                            # a rebuilt store with the same row counts, moved into place
        con = sqlite3.connect(q)
        con.execute("UPDATE resolved_persons SET canonical_name = 'Changed' WHERE person_id = 'P0'")
        con.commit(); con.close()
        os.replace(q, p)
        assert S._idx()["canon"]["P0"] == "Changed"          # a different file: rebuilt
        third = S._idx()
        S.configure(p)                                       # re-pointing always clears
        assert S._idx() is not third
        assert first["canon"]["P0"] == "Person 0"
    finally:
        S.configure(before)


def test_signature_is_not_recomputed_while_the_file_is_unchanged(tmp_path, monkeypatch):
    p = tmp_path / "s.db"
    _store(p)
    before = S._DB["path"]
    try:
        S.configure(p)
        S._idx()                                             # first build creates the decisions table in this new file ...
        S._idx()                                             # ... so the signature is checked once more, then settles
        opened = []
        real = S._connect
        monkeypatch.setattr(S, "_connect", lambda path: (opened.append(1), real(path))[1])
        for _ in range(50):                                  # the index is consulted many times per page
            S._idx()
        assert opened == []                                  # no store reads at all
    finally:
        monkeypatch.undo()
        S.configure(before)
