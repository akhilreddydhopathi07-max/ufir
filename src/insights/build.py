"""Build the derived tables for the P18 review lists, in a separate file beside the store.

    python -m src.insights.build                 # the store named by UFIR_STORE (demo, testdata or a path)
    python -m src.insights.build path/to/store.db

The store itself is opened read-only and is never written. The derived file (<store name>.insights.db) is rebuilt from scratch on
every run and can be deleted at any time. Each output type gets one line in the file's own build log (counts only, hash-chained);
nothing is added to the store's audit trail by this step."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import sqlite3
import sys
import time
from pathlib import Path

from . import coords, habitual, leads, params, pending, quantity, registry, substance
from .data import connect_ro, derived_path, load

SCHEMA = """
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE case_ref (case_id TEXT PRIMARY KEY, station_code TEXT, station TEXT, district TEXT, cr_no TEXT, date TEXT, nature TEXT, has_accused INTEGER);
CREATE TABLE pending (case_id TEXT PRIMARY KEY, age_days INTEGER, band TEXT, n_named INTEGER, n_placeholder INTEGER, placeholder_only INTEGER, as_of TEXT);
CREATE TABLE leads (case_id TEXT, rank INTEGER, person_id TEXT, n_cases INTEGER, last_date TEXT, min_km REAL, support_json TEXT, PRIMARY KEY (case_id, rank));
CREATE TABLE person_cases (person_id TEXT, case_id TEXT, date TEXT, nature TEXT, station_code TEXT, district TEXT, status TEXT, PRIMARY KEY (person_id, case_id));
CREATE TABLE quantity_flags (case_id TEXT PRIMARY KEY, implied_l REAL, recorded_l REAL, diff_l REAL, count_as_litres INTEGER, pairs_json TEXT, spans_json TEXT);
CREATE TABLE substance_flags (case_id TEXT PRIMARY KEY, listed TEXT, not_listed_json TEXT, spans_json TEXT);
CREATE TABLE shared_points (point_id INTEGER PRIMARY KEY, lat REAL, lon REAL, n_cases INTEGER, n_localities INTEGER, n_stations INTEGER, kind TEXT, heavy INTEGER,
                            first TEXT, last TEXT, localities_json TEXT);
CREATE TABLE point_cases (point_id INTEGER, case_id TEXT, station_code TEXT, PRIMARY KEY (point_id, case_id));
CREATE INDEX idx_point_cases_case ON point_cases(case_id);
CREATE TABLE case_text (case_id TEXT PRIMARY KEY, description TEXT);   -- flagged cases only: the description as masked by the current rules
CREATE TABLE register_notes (case_id TEXT, kind TEXT, PRIMARY KEY (case_id, kind));
CREATE TABLE build_log (seq INTEGER PRIMARY KEY, ts TEXT, output_type TEXT, counts_json TEXT, prev_hash TEXT, hash TEXT);
"""


def source_signature(store_path) -> dict:
    """What the derived tables were built from: enough to notice that the register in the store has changed."""
    con = connect_ro(store_path)
    n, first, last = con.execute("SELECT count(*), min(date), max(date) FROM register_cases").fetchone()
    con.close()
    return {"cases": n, "first_date": first, "last_date": last}


def register_notes(store_path) -> list[tuple]:
    """(case_id, kind) for three P13 findings: a section spelling that could be read two ways, a section outside the verified index,
    and a rule or order cited whose text was not supplied (or that is not named)."""
    con = connect_ro(store_path)
    out = []
    for cid, vj, nj in con.execute("SELECT case_id, value_json, normalized_json FROM facts WHERE field = 'section'"):
        v, n = json.loads(vj), json.loads(nj or "{}")
        if v.get("ambiguous"):
            out.append((cid, "section_spelling_ambiguous"))
        if not n.get("in_index"):
            out.append((cid, "section_not_in_index"))
    for cid, vj in con.execute("SELECT case_id, value_json FROM facts WHERE field = 'rule_citation'"):
        st = json.loads(vj).get("status")
        if st in ("not supplied", "not identifiable"):
            out.append((cid, "rule_text_not_supplied"))
    con.close()
    return sorted(set(out))


def _log(con, output_type: str, counts: dict) -> None:
    prev = con.execute("SELECT hash FROM build_log ORDER BY seq DESC LIMIT 1").fetchone()
    prev = prev[0] if prev else ""
    ts = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    body = json.dumps(counts, sort_keys=True)
    h = hashlib.sha256((prev + ts + output_type + body).encode()).hexdigest()
    con.execute("INSERT INTO build_log(ts, output_type, counts_json, prev_hash, hash) VALUES (?,?,?,?,?)", (ts, output_type, body, prev, h))


def build(store_path, out_path=None, features: list[str] | None = None) -> dict:
    t0 = time.time()
    store_path = Path(store_path)
    out_path = Path(out_path) if out_path else derived_path(store_path)
    feats = registry.active() if features is None else features
    cases = load(store_path)
    tmp = out_path.with_name(out_path.name + ".building")
    if tmp.exists():
        tmp.unlink()
    con = sqlite3.connect(tmp)
    con.executescript(SCHEMA)
    con.executemany("INSERT INTO case_ref VALUES (?,?,?,?,?,?,?,?)",
                    [(c.case_id, c.station_code, c.station, c.district, c.cr_no, c.date.isoformat(), c.nature, int(bool(c.accused))) for c in cases])
    counts = {}
    if "pending" in feats:
        rows = pending.build(cases)
        con.executemany("INSERT INTO pending VALUES (:case_id,:age_days,:band,:n_named,:n_placeholder,:placeholder_only,:as_of)", rows)
        counts["pending"] = {"cases": len(rows), "cases_with_a_named_entry": sum(1 for r in rows if not r["placeholder_only"])}
    if "habitual" in feats or "leads" in feats:
        rows = habitual.person_cases(cases)
        con.executemany("INSERT INTO person_cases VALUES (:person_id,:case_id,:date,:nature,:station_code,:district,:status)", rows)
        if "habitual" in feats:
            counts["habitual"] = {"persons_3_or_more_in_365_days": len(habitual.people(rows, 3)), "persons_2_or_more_in_365_days": len(habitual.people(rows, 2))}
    if "leads" in feats:
        rows = leads.build(cases, params.LEADS_D_KM, params.LEADS_T_DAYS)
        con.executemany("INSERT INTO leads VALUES (?,?,?,?,?,?,?)",
                        [(r["case_id"], r["rank"], r["person_id"], r["n_cases"], r["last_date"], r["min_km"], json.dumps(r["support_cases"])) for r in rows])
        targets = sum(1 for c in cases if not c.accused)
        counts["leads"] = {"cases_with_no_accused_entry": targets, "cases_with_at_least_one_lead": len({r["case_id"] for r in rows}), "lead_rows": len(rows),
                           "d_km": params.LEADS_D_KM, "t_days": params.LEADS_T_DAYS}
    if "quantity" in feats:
        rows = quantity.build(cases, params.QTY_REL, params.QTY_FLOOR_L)
        con.executemany("INSERT INTO quantity_flags VALUES (?,?,?,?,?,?,?)",
                        [(r["case_id"], r["implied_l"], r["recorded_l"], r["diff_l"], int(abs(r["recorded_l"] - sum(n for n, _ in r["pairs"])) < 1e-6),
                          json.dumps(r["pairs"]), json.dumps(r["spans"])) for r in rows])
        counts["quantity"] = {"flagged": len(rows), "rel": params.QTY_REL, "floor_l": params.QTY_FLOOR_L}
    if "substance" in feats:
        rows = substance.build(cases)
        con.executemany("INSERT INTO substance_flags VALUES (?,?,?,?)", [(r["case_id"], r["listed"], json.dumps(r["not_listed"]), json.dumps(r["spans"])) for r in rows])
        counts["substance"] = {"flagged": len(rows)}
    if "coords" in feats:
        pts, mem = coords.build(cases)
        con.executemany("INSERT INTO shared_points VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                        [(p["point_id"], p["lat"], p["lon"], p["n_cases"], p["n_localities"], p["n_stations"], p["kind"], p["heavy"], p["first"], p["last"],
                          json.dumps(p["localities"])) for p in pts])
        con.executemany("INSERT INTO point_cases VALUES (:point_id,:case_id,:station_code)", mem)
        counts["coords"] = {"shared_points": len(pts), "cases_on_shared_points": len(mem), "heavy_points": sum(p["heavy"] for p in pts)}
    shown = {r[0] for t in ("quantity_flags", "substance_flags") for r in con.execute(f"SELECT case_id FROM {t}")}
    con.executemany("INSERT INTO case_text VALUES (?,?)", [(c.case_id, c.description) for c in cases if c.case_id in shown])
    if "health" in feats:                                    # P13 findings already reported to the Department, per case
        notes = register_notes(store_path)
        con.executemany("INSERT OR IGNORE INTO register_notes VALUES (?,?)", notes)
        kinds = {}
        for _, k in set(notes):
            kinds[k] = kinds.get(k, 0) + 1
        counts["health"] = kinds
    for k, v in counts.items():
        _log(con, k, v)
    sig = source_signature(store_path)
    meta = {"source": store_path.name, "source_signature": json.dumps(sig), "built_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "features": json.dumps(feats), "label": "pseudonymised records", "counts": json.dumps(counts)}
    con.executemany("INSERT INTO meta VALUES (?,?)", list(meta.items()))
    con.commit()
    con.close()
    os.replace(tmp, out_path)
    return {"out": str(out_path), "seconds": round(time.time() - t0, 2), "source": sig, "counts": counts}


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv:
        store = Path(argv[0])
    else:
        from .. import service as S
        store = Path(S.select_store()["path"])
    out = build(store, argv[1] if len(argv) > 1 else None)
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
