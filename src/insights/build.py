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

from . import belts, charging, coords, flags, forecast, habitual, leads, movement, params, pending, quantity, registry, spikes, substance, units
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
CREATE TABLE case_feat (case_id TEXT PRIMARY KEY, station_code TEXT, district TEXT, date TEXT, nature TEXT, lat REAL, lon REAL, locality TEXT, litres REAL,
                        wash_litres REAL, manufacturing INTEGER, unit TEXT, vehicles INTEGER, has_accused INTEGER, has_arrest INTEGER);
CREATE TABLE move_entries (case_id TEXT, station_code TEXT, district TEXT, date TEXT, nature TEXT, from_key TEXT, to_key TEXT, from_name TEXT, to_name TEXT, moved INTEGER);
CREATE TABLE mandal_points (mandal_key TEXT PRIMARY KEY, lat REAL, lon REAL, n INTEGER);
CREATE TABLE word_flags (case_id TEXT, kind TEXT, name TEXT, spans_json TEXT, PRIMARY KEY (case_id, kind, name));
CREATE TABLE spike_starts (station_code TEXT, nature TEXT, date TEXT, observed INTEGER, expected REAL, next_28_days INTEGER, stayed_above INTEGER);
CREATE TABLE spike_current (station_code TEXT, nature TEXT, as_of TEXT, observed INTEGER, expected REAL);
CREATE TABLE charge_pred (case_id TEXT PRIMARY KEY, charged TEXT, share_charged REAL, top_json TEXT, top_station_json TEXT, out_of_fold INTEGER);   -- section level (P20b)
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


def _charging(con, cases) -> dict:
    """Charging practice (P20): fitted on the first year in the register; that year's cases get out-of-fold shares."""
    import warnings
    charged = [c for c in cases if c.charge_pattern]
    if not charged:
        return {"cases_scored": 0}
    first = min(c.year for c in charged)
    train = [c for c in charged if c.year == first]
    later = [c for c in charged if c.year != first]
    classes = charging.classes_from(train)
    if len(train) < 200 or len(classes) < 2:
        return {"cases_scored": 0, "reason": "too few cases in the first year to learn a practice"}
    bases = charging.base_map(charged)                       # P20b: everything stored and shown is at section level
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        rows = {}
        for key, ws, (kind, param) in (("top", False, params.CHARGING_NO_STATION), ("top_station", True, params.CHARGING_WITH_STATION)):
            oof = charging.out_of_fold(train, classes, kind, param, ws)
            model = charging.fit(train, classes, kind, param, ws)
            pred = charging.top(model, later, ws, k=len(classes) + 1) if later else []
            for c, p, flag in [(c, p, 1) for c, p in zip(train, oof)] + [(c, p, 0) for c, p in zip(later, pred)]:
                rows.setdefault(c.case_id, {"charged": c.charge_base or c.charge_pattern, "oof": flag})[key] = charging.to_core(p, bases)
    con.executemany("INSERT INTO charge_pred VALUES (?,?,?,?,?,?)",
                    [(cid, r["charged"], round(charging.share_of_charged(r["top"], r["charged"]), 4), json.dumps([(k, round(s, 4)) for k, s in r["top"][:3]]),
                      json.dumps([(k, round(s, 4)) for k, s in r["top_station"][:3]]), r["oof"]) for cid, r in rows.items()])
    low = sum(1 for r in rows.values() if charging.share_of_charged(r["top"], r["charged"]) < charging.LOW_SHARE)
    return {"cases_scored": len(rows), "trained_on_year": first, "patterns": len(classes) + 1, "charged_differently_from_most_cases_like_it": low}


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
    last = max(c.date for c in cases) if cases else None
    if any(f in feats for f in ("forecast", "belts", "units", "spikes")):
        con.executemany("INSERT INTO case_feat VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        [(c.case_id, c.station_code, c.district, c.date.isoformat(), c.nature, c.lat, c.lon, c.locality, c.litres, belts.wash_litres(c),
                          int(belts.is_manufacturing(c)), units.unit_kind(c.detected_by), c.vehicles, int(bool(c.accused)),
                          int(any(a.status == "arrested" for a in c.accused))) for c in cases])
    if "forecast" in feats and cases:
        v = forecast.build(cases, "village", "decay", params.FORECAST_VILLAGE_H, 1.0)
        counts["forecast"] = {"villages_ranked": len(v), "villages_recently_risen": sum(r["emerging"] for r in v), "village_half_life_months": params.FORECAST_VILLAGE_H,
                              "cell_km": params.FORECAST_CELL_KM}
    if "belts" in feats and cases:
        counts["belts"] = {"manufacturing_cases": sum(1 for c in cases if belts.is_manufacturing(c)), "belts_12_months_to_register_end": len(belts.belts(cases, last))}
    if "movement" in feats:
        rows = movement.entries(cases)
        con.executemany("INSERT INTO move_entries VALUES (:case_id,:station_code,:district,:date,:nature,:from_key,:to_key,:from_name,:to_name,:moved)", rows)
        con.executemany("INSERT INTO mandal_points VALUES (?,?,?,?)", [(k, v[0], v[1], v[2]) for k, v in movement.mandal_points(cases).items()])
        counts["movement"] = {"entries": len(rows), "different_mandal": sum(r["moved"] for r in rows), "flows_of_5_or_more": len(movement.flows(rows))}
    kinds = [k for k in ("brand", "source", "hazard") if k in feats]
    if kinds:
        rows = [r for r in flags.build(cases) if r["kind"] in kinds]
        con.executemany("INSERT INTO word_flags VALUES (?,?,?,?)", [(r["case_id"], r["kind"], r["name"], json.dumps(r["spans"])) for r in rows])
        for k in kinds:
            counts[k] = {"cases_flagged": len({r["case_id"] for r in rows if r["kind"] == k})}
    if "units" in feats:
        counts["units"] = {"cases": len(cases), "unit_kinds": len({units.unit_kind(c.detected_by) for c in cases})}
    if "spikes" in feats and cases:
        import datetime as _dt
        first = min(c.date for c in cases) + _dt.timedelta(days=spikes.BASE)
        st = spikes.starts(cases, spikes.mondays(first, last), params.SPIKE_ALPHA)
        cur = spikes.current(cases, last + _dt.timedelta(days=1), params.SPIKE_ALPHA)
        con.executemany("INSERT INTO spike_starts VALUES (:station_code,:nature,:date,:observed,:expected,:next_28_days,:stayed_above)", st)
        con.executemany("INSERT INTO spike_current VALUES (:station_code,:nature,:as_of,:observed,:expected)", cur)
        counts["spikes"] = {"alert_starts": len(st), "alerts_at_register_end": len(cur), "alpha": params.SPIKE_ALPHA}
    if "charging" in feats:
        counts["charging"] = _charging(con, cases)
    if "groups" in feats:
        try:
            src = connect_ro(store_path)
            sizes = [r[0] for r in src.execute("SELECT size FROM networks")]
            src.close()
            counts["groups"] = {"groups": len(sizes), "groups_of_3_or_more": sum(1 for x in sizes if x >= 3)}
        except sqlite3.Error:
            counts["groups"] = {"groups": 0}
    shown = {r[0] for t in ("quantity_flags", "substance_flags") for r in con.execute(f"SELECT case_id FROM {t}")}
    shown |= {r[0] for r in con.execute("SELECT case_id FROM word_flags WHERE kind IN ('source', 'hazard')")}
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
