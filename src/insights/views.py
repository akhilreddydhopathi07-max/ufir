"""Scoped reads of the derived tables for the screens. Every function takes the signed-in user and returns only what that user
may see (the same station scope as the rest of the service). Page views write nothing, here or in the store."""
from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from pathlib import Path

from .. import service as S
from . import habitual as H
from . import pending as PD
from . import registry
from .data import connect_ro, derived_path
from .params import AGE_BANDS, LEADS_D_KM, LEADS_T_DAYS, QTY_FLOOR_L, QTY_REL

BANDS = [b[2] for b in AGE_BANDS]
LABEL = "pseudonymised records"


def _path() -> Path:
    return derived_path(S._DB["path"])


def status() -> dict:
    """Is the derived file there, and was it built from the register now in the store?"""
    p = _path()
    if not S.is_register():
        return {"ok": False, "reason": "register_only"}
    if not p.exists():
        return {"ok": False, "reason": "missing", "path": str(p)}
    try:
        con = connect_ro(p)
        meta = dict(con.execute("SELECT key, value FROM meta"))
        con.close()
        from .build import source_signature
        now = source_signature(S._DB["path"])
    except sqlite3.Error:
        return {"ok": False, "reason": "missing", "path": str(p)}
    if json.loads(meta.get("source_signature", "{}")) != now:
        return {"ok": False, "reason": "stale", "path": str(p)}
    return {"ok": True, "built_at": meta.get("built_at"), "features": [f for f in json.loads(meta.get("features", "[]")) if registry.enabled(f)],
            "as_of": now["last_date"], "path": str(p)}


def _con() -> sqlite3.Connection:
    return connect_ro(_path())


def _scope(user, station: str | None = None, district: str | None = None) -> tuple[str, list]:
    """SQL condition on case_ref (alias r): the user's stations, narrowed by the drill-down filter."""
    codes = sorted(user.stations)
    if station:
        codes = [c for c in codes if c == station]
    cond = f"r.station_code IN ({','.join('?' * len(codes))})" if codes else "0"
    args = list(codes)
    if district:
        cond += " AND r.district = ?"
        args.append(district)
    return cond, args


REF = "r.case_id, r.station_code, r.station, r.district, r.cr_no, r.date, r.nature"


def _ref(row) -> dict:
    return {"case_id": row[0], "station_code": row[1], "station": row[2], "district": row[3], "cr_no": row[4], "date": row[5], "nature": row[6]}


def pending(user, station=None, district=None) -> dict:
    cond, args = _scope(user, station, district)
    con = _con()
    rows = [_ref(r) | {"age_days": r[7], "band": r[8], "n_named": r[9], "n_placeholder": r[10], "placeholder_only": bool(r[11])}
            for r in con.execute(f"SELECT {REF}, p.age_days, p.band, p.n_named, p.n_placeholder, p.placeholder_only FROM pending p JOIN case_ref r USING (case_id) "
                                 f"WHERE {cond} ORDER BY p.age_days DESC, r.case_id", args)]
    as_of = con.execute("SELECT max(as_of) FROM pending").fetchone()[0]
    con.close()
    bands = {b: {"named": 0, "placeholder_only": 0} for b in BANDS}
    for r in rows:
        bands[r["band"]]["placeholder_only" if r["placeholder_only"] else "named"] += 1
    return {"rows": rows, "bands": bands, "as_of": as_of, "note": PD.NOTE, "label": LABEL}


def leads(user, station=None, district=None) -> dict:
    """Cases with no accused entry, each with the number of leads this user may see."""
    cond, args = _scope(user, station, district)
    con = _con()
    targets = [_ref(r) for r in con.execute(f"SELECT {REF} FROM case_ref r WHERE r.has_accused = 0 AND {cond} ORDER BY r.date DESC, r.case_id", args)]
    n = defaultdict(int)
    for cid, sup in con.execute("SELECT case_id, support_json FROM leads"):
        if any(user.sees(c) for c in json.loads(sup)):
            n[cid] += 1
    con.close()
    for t in targets:
        t["n_leads"] = n.get(t["case_id"], 0)
    return {"rows": targets, "with_lead": sum(1 for t in targets if t["n_leads"]), "d_km": LEADS_D_KM, "t_days": LEADS_T_DAYS, "label": LABEL}


def _metric(name: str, folder: str = "p18_metrics") -> dict:
    """A committed counts-only metrics file (reports/testdata/p18_metrics/ or p19_metrics/); {} when it is not there."""
    try:
        return json.loads((Path(__file__).resolve().parents[2] / "reports" / "testdata" / folder / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def leads_scores() -> dict:
    """The 2026 test of the leads list, run once: both pairs of numbers, as measured."""
    r = _metric("leads_2026.json").get("result") or {}
    b = r.get("station_regulars") or {}
    if not r:
        return {}
    return {"overall": r.get("recall_top10_pct"), "overall_regulars": b.get("recall_top10_pct"),
            "reachable": r.get("reachable_recall_top10_pct"), "reachable_regulars": b.get("reachable_recall_top10_pct")}


def substance_check() -> dict:
    return (_metric("substance_2025.json").get("hand_check") or {})


def leads_for(user, case_id: str) -> dict:
    if not user.sees(case_id):
        return {"rows": [], "restricted": True}
    con = _con()
    out = []
    for rank, pid, n_cases, last, kmin, sup in con.execute("SELECT rank, person_id, n_cases, last_date, min_km, support_json FROM leads WHERE case_id = ? ORDER BY rank", (case_id,)):
        vis = [c for c in json.loads(sup) if user.sees(c)]
        if vis:                                               # a lead is never shown outside the viewer's scope
            out.append({"rank": rank, "person_id": pid, "name": S._display_name(user, pid), "n_cases": len(vis), "last_date": last, "min_km": kmin, "cases": vis})
    con.close()
    return {"rows": out, "d_km": LEADS_D_KM, "t_days": LEADS_T_DAYS}


def habitual(user, station=None, district=None, min_cases: int = 3) -> dict:
    cond, args = _scope(user, station, district)
    con = _con()
    rows = [{"person_id": r[0], "case_id": r[1], "date": r[2], "nature": r[3], "station_code": r[4]}
            for r in con.execute(f"SELECT pc.person_id, pc.case_id, pc.date, pc.nature, pc.station_code FROM person_cases pc JOIN case_ref r USING (case_id) WHERE {cond}", args)]
    con.close()
    people = H.people(rows, min_cases)
    for p in people:
        p["name"] = S._display_name(user, p["person_id"])
    return {"rows": people, "provisions": provisions(), "note": H.NOTE, "label": LABEL, "min_cases": min_cases}


def provisions() -> list[dict]:
    """The two repeat-offence provisions, read from the verified statute index as it is (never written)."""
    out = []
    try:
        idx = json.loads((Path(__file__).resolve().parents[2] / "data" / "statutes" / "index.json").read_text(encoding="utf-8"))
        for eid in H.PROVISION_IDS:
            for e in idx.get("entries", []):
                if e.get("id") == eid:
                    out.append({"id": eid, "act": e.get("act", ""), "section": e.get("section", ""), "title": e.get("title", ""), "text": e.get("text", "")})
    except (OSError, ValueError):
        pass
    return out


def _flag_rows(table: str, cols: str, user, station, district) -> list:
    cond, args = _scope(user, station, district)
    con = _con()
    rows = con.execute(f"SELECT {REF}, {cols} FROM {table} f JOIN case_ref r USING (case_id) WHERE {cond} ORDER BY r.date DESC, r.case_id", args).fetchall()
    con.close()
    return rows


def quantity(user, station=None, district=None) -> dict:
    rows = [_ref(r) | {"implied_l": r[7], "recorded_l": r[8], "diff_l": r[9], "count_as_litres": bool(r[10]), "spans": json.loads(r[11])}
            for r in _flag_rows("quantity_flags", "f.implied_l, f.recorded_l, f.diff_l, f.count_as_litres, f.spans_json", user, station, district)]
    return {"rows": rows, "rel": QTY_REL, "floor_l": QTY_FLOOR_L}


def substance(user, station=None, district=None) -> dict:
    rows = [_ref(r) | {"listed": r[7], "not_listed": json.loads(r[8]), "spans": json.loads(r[9])}
            for r in _flag_rows("substance_flags", "f.listed, f.not_listed_json, f.spans_json", user, station, district)]
    return {"rows": rows}


def description(user, case_id: str) -> str | None:
    """The description of a flagged case the user may see, as masked by the current rules when the lists were built (P18b)."""
    if not user.sees(case_id):
        return None
    con = _con()
    row = con.execute("SELECT description FROM case_text WHERE case_id = ?", (case_id,)).fetchone()
    con.close()
    return row[0] if row else None


def shared_points(user, station=None, district=None, heavy_only: bool = False) -> dict:
    """Shared coordinates, counting only the cases this user may see; a point is listed when at least two of them are visible."""
    cond, args = _scope(user, station, district)
    con = _con()
    vis = defaultdict(list)
    for pid, cid in con.execute(f"SELECT pc.point_id, pc.case_id FROM point_cases pc JOIN case_ref r USING (case_id) WHERE {cond}", args):
        vis[pid].append(cid)
    pts = []
    for r in con.execute("SELECT point_id, lat, lon, n_cases, n_localities, n_stations, kind, heavy, first, last, localities_json FROM shared_points ORDER BY n_cases DESC, point_id"):
        cs = vis.get(r[0], [])
        if len(cs) < 2 or (heavy_only and len(cs) < 5):
            continue
        whole = len(cs) == r[3]                               # every case at the point is visible: its village names may be shown
        pts.append({"point_id": r[0], "lat": r[1], "lon": r[2], "n_cases": len(cs), "n_localities": r[4] if whole else None, "kind": r[6] if whole else None,
                    "first": r[8], "last": r[9], "localities": json.loads(r[10]) if whole else [], "cases": cs})
    con.close()
    return {"rows": pts, "cases": sum(p["n_cases"] for p in pts)}


def case_refs(user, case_ids: list[str]) -> list[dict]:
    ids = [c for c in case_ids if user.sees(c)]
    if not ids:
        return []
    con = _con()
    rows = [_ref(r) for r in con.execute(f"SELECT {REF} FROM case_ref r WHERE r.case_id IN ({','.join('?' * len(ids))}) ORDER BY r.date DESC", ids)]
    con.close()
    return rows


NOTE_KINDS = ("section_spelling_ambiguous", "section_not_in_index", "rule_text_not_supplied")


def health(user, station=None, district=None) -> dict:
    """Counts per station for the register-health page. Counts only; nothing here is called an error and stations are not ranked."""
    cond, args = _scope(user, station, district)
    con = _con()
    st = {}
    for code, name, dist, n in con.execute(f"SELECT r.station_code, r.station, r.district, count(*) FROM case_ref r WHERE {cond} GROUP BY 1 ORDER BY r.district, r.station", args):
        st[code] = {"station_code": code, "station": name, "district": dist, "cases": n, "pending_named": 0, "pending_placeholder": 0, "pending_over_365": 0,
                    "no_accused": 0, "no_accused_with_lead": 0, "quantity": 0, "substance": 0, "shared_other_village": 0, "heavy_points": 0,
                    **{k: 0 for k in NOTE_KINDS}}

    def add(sql, key, a=args):
        for code, n in con.execute(sql, a):
            if code in st:
                st[code][key] = n
    j = f"JOIN case_ref r USING (case_id) WHERE {cond}"
    add(f"SELECT r.station_code, count(*) FROM pending p {j} AND p.placeholder_only = 0 GROUP BY 1", "pending_named")
    add(f"SELECT r.station_code, count(*) FROM pending p {j} AND p.placeholder_only = 1 GROUP BY 1", "pending_placeholder")
    add(f"SELECT r.station_code, count(*) FROM pending p {j} AND p.band = 'over 365' GROUP BY 1", "pending_over_365")
    add(f"SELECT r.station_code, count(*) FROM case_ref r WHERE r.has_accused = 0 AND {cond} GROUP BY 1", "no_accused")
    add(f"SELECT r.station_code, count(*) FROM quantity_flags f {j} GROUP BY 1", "quantity")
    add(f"SELECT r.station_code, count(*) FROM substance_flags f {j} GROUP BY 1", "substance")
    add(f"SELECT r.station_code, count(*) FROM point_cases pc JOIN shared_points sp USING (point_id) {j} AND sp.kind = 'several_villages' GROUP BY 1", "shared_other_village")
    for k in NOTE_KINDS:
        add(f"SELECT r.station_code, count(DISTINCT n.case_id) FROM register_notes n {j} AND n.kind = ? GROUP BY 1", k, args + [k])
    con.close()
    for t in leads(user, station, district)["rows"]:
        st[t["station_code"]]["no_accused_with_lead"] += bool(t["n_leads"])
    for p in shared_points(user, station, district, heavy_only=True)["rows"]:
        for c in {S.station_code_from_case_id(x) for x in p["cases"]}:
            if c in st:
                st[c]["heavy_points"] += 1
    rows = list(st.values())
    total = {k: sum(r[k] for r in rows) for k in rows[0] if isinstance(rows[0][k], int)} if rows else {}
    return {"rows": rows, "total": total, "quantity_shown": registry.enabled("quantity")}
