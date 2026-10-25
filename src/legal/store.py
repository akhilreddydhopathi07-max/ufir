"""Persist legal suggestions and consistency flags (P9a) so the service layer, the API and the audit log read one stored
version instead of recomputing per request. Officer decisions on them are written by src/service.py (and logged)."""
from __future__ import annotations

import json
import sqlite3

LEGAL_SCHEMA = """
CREATE TABLE IF NOT EXISTS legal_suggestions (
  suggestion_id TEXT PRIMARY KEY, case_id TEXT, act TEXT, section TEXT, citation TEXT, tier TEXT, role TEXT, index_id TEXT,
  card_json TEXT, status TEXT DEFAULT 'suggested', decided_by TEXT, decided_at TEXT, officer_note TEXT);
CREATE INDEX IF NOT EXISTS idx_legal_case ON legal_suggestions(case_id);
CREATE TABLE IF NOT EXISTS consistency_flags (
  flag_id TEXT PRIMARY KEY, case_id TEXT, flag_type TEXT, act TEXT, section TEXT, flag_json TEXT,
  status TEXT DEFAULT 'for_review', decided_by TEXT, decided_at TEXT, officer_note TEXT);
CREATE INDEX IF NOT EXISTS idx_flags_case ON consistency_flags(case_id);
CREATE TABLE IF NOT EXISTS legal_case_meta (case_id TEXT PRIMARY KEY, era TEXT, offence_date TEXT, notes_json TEXT, facts_json TEXT);
"""


def save_case_legal(con: sqlite3.Connection, case_id: str, res: dict, chk: dict, facts_json: dict | None = None) -> None:
    """Replace the stored suggestions / flags of one case, keeping officer decisions on items that are unchanged."""
    con.executescript(LEGAL_SCHEMA)
    kept = {r[0]: r[1:] for r in con.execute("SELECT suggestion_id, status, decided_by, decided_at, officer_note FROM legal_suggestions WHERE case_id=?", (case_id,))}
    kept_f = {r[0]: r[1:] for r in con.execute("SELECT flag_id, status, decided_by, decided_at, officer_note FROM consistency_flags WHERE case_id=?", (case_id,))}
    con.execute("DELETE FROM legal_suggestions WHERE case_id=?", (case_id,))
    con.execute("DELETE FROM consistency_flags WHERE case_id=?", (case_id,))
    for c in res["suggestions"]:
        sid = f"{case_id}:L:{c['map_entry']}"
        st = kept.get(sid, ("suggested", None, None, None))
        con.execute("INSERT INTO legal_suggestions VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (sid, case_id, c["act"], c["section"], c["citation"], c["tier"], c["role"], c["index_id"], json.dumps(c, ensure_ascii=False), *st))
    for i, f in enumerate(chk["flags"]):
        fid = f"{case_id}:C:{f['type']}:{f['act']}:{f['section']}"
        st = kept_f.get(fid, ("for_review", None, None, None))
        con.execute("INSERT OR REPLACE INTO consistency_flags VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (fid, case_id, f["type"], f["act"], f["section"], json.dumps(f, ensure_ascii=False), *st))
    con.execute("INSERT OR REPLACE INTO legal_case_meta VALUES (?,?,?,?,?)",
                (case_id, res["era"], res["offence_date"], json.dumps(res.get("notes", []), ensure_ascii=False),
                 json.dumps(facts_json or {}, ensure_ascii=False)))
