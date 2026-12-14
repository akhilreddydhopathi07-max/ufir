"""Append-only, hash-chained audit log (SQLite).

Every AI output (facts, identity merges and review cards, networks, legal suggestions, consistency flags, risk scores) and
every officer action (accept / edit / reject with before and after values, role, jurisdiction, time and reason) is one row.
Each row stores the hash of the previous row and its own hash over its full content, so changing, inserting, deleting or
re-ordering any row breaks the chain from that point on (`verify_chain`). UPDATE and DELETE are refused by triggers; the
triggers stop accidents and casual edits, the chain catches deliberate tampering (someone who drops the triggers).

Limit, stated honestly: truncating the newest rows leaves a valid shorter chain. Deployment anchors the head hash outside the
database (signed daily digest to the HQ server / printed in the daily report) — `head()` returns it.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import sqlite3

GENESIS = "0" * 64
FIELDS = ["seq", "ts", "actor_type", "actor_id", "role", "jurisdiction", "event_type", "object_type", "object_id", "case_id",
          "scope_stations", "action", "before_json", "after_json", "reason", "model_version", "prev_hash"]

AUDIT_SCHEMA = """
CREATE TABLE IF NOT EXISTS audit_log (
  seq INTEGER PRIMARY KEY, ts TEXT NOT NULL, actor_type TEXT NOT NULL, actor_id TEXT NOT NULL, role TEXT, jurisdiction TEXT,
  event_type TEXT NOT NULL, object_type TEXT NOT NULL, object_id TEXT NOT NULL, case_id TEXT, scope_stations TEXT,
  action TEXT NOT NULL, before_json TEXT, after_json TEXT, reason TEXT, model_version TEXT,
  prev_hash TEXT NOT NULL, row_hash TEXT NOT NULL UNIQUE);
CREATE INDEX IF NOT EXISTS idx_audit_object ON audit_log(object_type, object_id);
CREATE INDEX IF NOT EXISTS idx_audit_case ON audit_log(case_id);
CREATE TRIGGER IF NOT EXISTS audit_no_update BEFORE UPDATE ON audit_log BEGIN SELECT RAISE(ABORT, 'audit_log is append-only'); END;
CREATE TRIGGER IF NOT EXISTS audit_no_delete BEFORE DELETE ON audit_log BEGIN SELECT RAISE(ABORT, 'audit_log is append-only'); END;
"""


_SCHEMA_OBJECTS = {"audit_log", "idx_audit_object", "idx_audit_case", "audit_no_update", "audit_no_delete"}


def ensure(con: sqlite3.Connection) -> None:
    # Skip the script when every object is already there: newer SQLite (3.5x) refuses even CREATE TRIGGER IF NOT EXISTS
    # on a read-only connection, which the read-only store checks (demo_store.head, verify_chain) use.
    have = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE name IN (%s)" % ",".join("?" * len(_SCHEMA_OBJECTS)), sorted(_SCHEMA_OBJECTS))}
    if have != _SCHEMA_OBJECTS:
        con.executescript(AUDIT_SCHEMA)


def _canon(row: dict) -> str:
    return json.dumps([row.get(f) for f in FIELDS], ensure_ascii=False, separators=(",", ":"), sort_keys=False)


def row_hash(row: dict) -> str:
    return hashlib.sha256(_canon(row).encode("utf-8")).hexdigest()


def head(con: sqlite3.Connection) -> tuple[int, str]:
    r = con.execute("SELECT seq, row_hash FROM audit_log ORDER BY seq DESC LIMIT 1").fetchone()
    return (r[0], r[1]) if r else (0, GENESIS)


def _j(v):
    if v is None or isinstance(v, str):
        return v
    return json.dumps(v, ensure_ascii=False, sort_keys=True, default=str)


def append_many(con: sqlite3.Connection, entries: list[dict], commit: bool = True) -> list[int]:
    """Append entries in order. Each entry: actor_type ('ai' | 'officer' | 'system'), actor_id, event_type ('ai_output' |
    'officer_action' | 'system'), object_type, object_id, action; optional role, jurisdiction, case_id, scope_stations (list),
    before, after, reason, model_version, ts."""
    ensure(con)
    seq, prev = head(con)
    out = []
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    for e in entries:
        seq += 1
        row = {"seq": seq, "ts": e.get("ts") or now, "actor_type": e["actor_type"], "actor_id": e["actor_id"], "role": e.get("role"),
               "jurisdiction": e.get("jurisdiction"), "event_type": e["event_type"], "object_type": e["object_type"], "object_id": str(e["object_id"]),
               "case_id": e.get("case_id"), "scope_stations": _j(sorted(set(e.get("scope_stations") or []))) if e.get("scope_stations") is not None else None,
               "action": e["action"], "before_json": _j(e.get("before")), "after_json": _j(e.get("after")), "reason": e.get("reason"),
               "model_version": e.get("model_version"), "prev_hash": prev}
        h = row_hash(row)
        con.execute(f"INSERT INTO audit_log({', '.join(FIELDS)}, row_hash) VALUES ({', '.join('?' * len(FIELDS))}, ?)", [row[f] for f in FIELDS] + [h])
        prev = h
        out.append(seq)
    if commit:
        con.commit()
    return out


def append(con: sqlite3.Connection, entry: dict, commit: bool = True) -> int:
    return append_many(con, [entry], commit)[0]


def verify_chain(con: sqlite3.Connection) -> dict:
    """Recompute every row hash and link. Returns ok, number of rows checked, the first bad seq and why."""
    ensure(con)
    prev, n, expected_seq = GENESIS, 0, 1
    cols = FIELDS + ["row_hash"]
    for r in con.execute(f"SELECT {', '.join(cols)} FROM audit_log ORDER BY seq"):
        row = dict(zip(cols, r))
        n += 1
        if row["seq"] != expected_seq:
            return {"ok": False, "rows_checked": n, "first_bad_seq": row["seq"], "reason": f"sequence gap: expected {expected_seq}"}
        if row["prev_hash"] != prev:
            return {"ok": False, "rows_checked": n, "first_bad_seq": row["seq"], "reason": "previous-hash link broken (a row before it was changed, removed or inserted)"}
        if row_hash(row) != row["row_hash"]:
            return {"ok": False, "rows_checked": n, "first_bad_seq": row["seq"], "reason": "row content does not match its hash (row was modified)"}
        prev = row["row_hash"]
        expected_seq += 1
    return {"ok": True, "rows_checked": n, "head_seq": expected_seq - 1, "head_hash": prev}


def rows(con: sqlite3.Connection, limit: int = 200, offset: int = 0, object_type: str | None = None, object_id: str | None = None,
         case_id: str | None = None, event_type: str | None = None) -> list[dict]:
    ensure(con)
    q, args = "SELECT " + ", ".join(FIELDS + ["row_hash"]) + " FROM audit_log WHERE 1=1", []
    for col, v in (("object_type", object_type), ("object_id", object_id), ("case_id", case_id), ("event_type", event_type)):
        if v:
            q += f" AND {col}=?"; args.append(v)
    q += " ORDER BY seq DESC LIMIT ? OFFSET ?"; args += [limit, offset]
    return [dict(zip(FIELDS + ["row_hash"], r)) for r in con.execute(q, args)]
