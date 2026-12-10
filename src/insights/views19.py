"""Scoped reads for the P19 pattern screens. As in views.py: every function takes the signed-in user, counts only the cases
that user may see, and writes nothing."""
from __future__ import annotations

import datetime as dt
import json

from .. import service as S
from . import belts as B
from . import forecast as F
from . import movement as MV
from . import spikes as SP
from . import units as U
from .data import Accused, Case
from .params import FORECAST_CELL_H, FORECAST_CELL_KM, FORECAST_VILLAGE_H, SPIKE_ALPHA
from .views import _con, _metric, _scope, case_refs  # noqa: F401  (case_refs is used by the screens)


def _cases(user, station=None, district=None) -> list[Case]:
    """Light Case objects rebuilt from the derived file, for the cases in scope."""
    cond, args = _scope(user, station, district)
    con = _con()
    out = []
    for r in con.execute("SELECT r.case_id, r.station_code, r.station, r.district, r.cr_no, f.date, f.nature, f.lat, f.lon, f.locality, f.litres, f.wash_litres, f.manufacturing, "
                         f"f.unit, f.vehicles, f.has_accused, f.has_arrest FROM case_feat f JOIN case_ref r USING (case_id) WHERE {cond}", args):
        items = ([{"item": "Fermented Jaggery Wash", "quantity": r[11]}] if r[11] else [{"item": "Black Jaggery", "quantity": 0}] if r[12] else [])
        c = Case(r[0], r[1], r[2], r[3], r[4], dt.date.fromisoformat(r[5]), r[6], litres=r[10], lat=r[7], lon=r[8], locality=r[9] or "", items=items,
                 detected_by=(r[13] or "other") + ",", vehicles=r[14] or 0)
        if r[15]:
            c.accused = [Accused(r[0], None, "arrested" if r[16] else "to_be_arrested", False)]
        out.append(c)
    con.close()
    return out


def _as_of() -> dt.date:
    con = _con()
    last = con.execute("SELECT max(date) FROM case_ref").fetchone()[0]
    con.close()
    return dt.date.fromisoformat(last) + dt.timedelta(days=1)


def forecast_scores() -> dict:
    """The 2026 test, run once: for each kind of area, the score and its two baselines, and which ranking is shown."""
    out = {}
    for r in _metric("forecast_2026.json", "p19_metrics").get("results", []):
        pick = lambda x: {"hit": round(100 * x["top20_hit_rate"], 1), "index": round(x["top20_index"], 1), "sd": round(100 * x["top20_hit_rate_sd"], 1)}
        out[r["kind"]] = {"score": pick(r["score"]), "last3": pick(r["last_3_months"]), "all": pick(r["all_history"]), "shown": r["shown_ranking"],
                          "areas": r["score"]["areas_last_month"], "random": round(100 * r["score"]["random_top20_hit_rate"], 1)}
    for e in _metric("forecast_2026.json", "p19_metrics").get("emerging", []):
        out.setdefault(e["kind"], {})["emerging"] = {"flagged": e["flagged_with_a_case_next_month_pct"], "busy": e["those_with_a_case_next_month_pct"]}
    return out


def where_next(user, station=None, district=None, kind: str = "village", limit: int = 200) -> dict:
    """Areas ranked for the month after the register ends, from the cases in scope. The method shown for each kind of area is
    the one that passed its bar on 2026 (the score, or the better baseline, named)."""
    sc = forecast_scores().get(kind, {})
    method = sc.get("shown", "decay")
    h, size = (FORECAST_VILLAGE_H, 1.0) if kind == "village" else (FORECAST_CELL_H, FORECAST_CELL_KM)
    cases = _cases(user, station, district)
    rows = F.build(cases, kind, method, h, size, _as_of()) if cases else []
    return {"rows": rows[:limit], "areas": len(rows), "method": method, "h": h, "size_km": size if kind == "cell" else None, "scores": sc,
            "recently_risen": sum(r["emerging"] for r in rows), "as_of": _as_of().isoformat()}


def belts(user, station=None, district=None) -> dict:
    cases = _cases(user, station, district)
    end = _as_of() - dt.timedelta(days=1)
    m = _metric("belts_2026.json", "p19_metrics").get("result") or {}
    b25 = (_metric("belts_2025.json", "p19_metrics").get("result") or {}).get("y2025") or {}
    return {"belts": B.belts(cases, end), "villages": B.villages(cases, end - dt.timedelta(days=B.WINDOW_DAYS), end)[:300], "window_end": end.isoformat(),
            "persistence": {"cases_2025": b25.get("cases_pct"), "cases_2026": m.get("cases_pct"), "litres_2025": b25.get("litres_pct"), "litres_2026": m.get("litres_pct")}}


def movement(user, station=None, district=None) -> dict:
    cond, args = _scope(user, station, district)
    con = _con()
    rows = [dict(zip(("case_id", "station_code", "district", "date", "nature", "from_key", "to_key", "from_name", "to_name", "moved"), r))
            for r in con.execute("SELECT m.case_id, m.station_code, m.district, m.date, m.nature, m.from_key, m.to_key, m.from_name, m.to_name, m.moved "
                                 f"FROM move_entries m JOIN case_ref r USING (case_id) WHERE {cond}", args)]
    pts = {k: (la, lo) for k, la, lo, _ in con.execute("SELECT mandal_key, lat, lon, n FROM mandal_points")}
    con.close()
    fl = MV.flows(rows)
    for f in fl:
        f["from_pt"], f["to_pt"] = pts.get(f["from_key"]), pts.get(f["to_key"])
    moved = sum(r["moved"] for r in rows)
    return {"flows": fl, "entries": len(rows), "moved": moved, "moved_pct": round(100 * moved / len(rows), 1) if rows else None, "min_flow": MV.MIN_FLOW}


def word_flags(user, kind: str, station=None, district=None) -> dict:
    cond, args = _scope(user, station, district)
    con = _con()
    rows = [{"case_id": r[0], "station_code": r[1], "station": r[2], "district": r[3], "cr_no": r[4], "date": r[5], "nature": r[6], "name": r[7], "spans": json.loads(r[8])}
            for r in con.execute("SELECT r.case_id, r.station_code, r.station, r.district, r.cr_no, r.date, r.nature, w.name, w.spans_json FROM word_flags w "
                                 f"JOIN case_ref r USING (case_id) WHERE w.kind = ? AND {cond} ORDER BY r.date DESC, r.case_id", [kind] + args)]
    con.close()
    by = {}
    for r in rows:
        d = by.setdefault(r["name"], {"name": r["name"], "cases": 0, "y2025": 0, "y2026": 0, "stations": set()})
        d["cases"] += 1
        d["y2025" if r["date"] < "2026" else "y2026"] += 1
        d["stations"].add(r["station"])
    names = sorted(({**d, "stations": len(d["stations"])} for d in by.values()), key=lambda d: -d["cases"])
    return {"rows": rows, "names": names, "cases": len({r["case_id"] for r in rows}), "hand_check": (_metric("flags_2025.json", "p19_metrics").get("hand_check") or {}).get(kind) or {}}


def unit_yield(user, station=None, district=None) -> dict:
    """HQ only: descriptive, not a performance appraisal."""
    if user.role != "HQ":
        return {"restricted": True, "rows": []}
    return {"rows": U.table(_cases(user, station, district)), "note": U.NOTE}


def spike_alerts(user, station=None, district=None) -> dict:
    cond, args = _scope(user, station, district)
    con = _con()
    names = dict(con.execute("SELECT DISTINCT station_code, station FROM case_ref"))
    dists = dict(con.execute("SELECT DISTINCT station_code, district FROM case_ref"))
    ok = {r[0] for r in con.execute(f"SELECT DISTINCT r.station_code FROM case_ref r WHERE {cond}", args)}
    cur = [{"station_code": r[0], "station": names.get(r[0], r[0]), "nature": r[1], "as_of": r[2], "observed": r[3], "expected": r[4]}
           for r in con.execute("SELECT station_code, nature, as_of, observed, expected FROM spike_current ORDER BY observed DESC") if r[0] in ok]
    st = [{"station_code": r[0], "station": names.get(r[0], r[0]), "nature": r[1], "date": r[2], "observed": r[3], "expected": r[4], "next_28_days": r[5], "stayed_above": bool(r[6])}
          for r in con.execute("SELECT station_code, nature, date, observed, expected, next_28_days, stayed_above FROM spike_starts ORDER BY date DESC") if r[0] in ok]
    con.close()
    return {"current": cur, "starts": st, "alpha": SPIKE_ALPHA, "window": SP.WINDOW, "base": SP.BASE, "note": SP.NOTE, "districts": dists}


def spike_cases(user, station_code: str, nature: str, end: str, days: int = SP.WINDOW) -> list[dict]:
    """The cases behind an alert: that station and offence type in the `days` up to and including `end`."""
    e = dt.date.fromisoformat(end)
    con = _con()
    ids = [r[0] for r in con.execute("SELECT case_id FROM case_ref WHERE station_code = ? AND nature = ? AND date > ? AND date <= ?",
                                     (station_code, nature, (e - dt.timedelta(days=days)).isoformat(), e.isoformat()))]
    con.close()
    return case_refs(user, ids)


def groups(user, min_size: int = 3) -> dict:
    """Co-accused groups through the service's own scoped functions (unchanged)."""
    nets = S.list_networks(user, min_size=min_size).get("networks", [])
    return {"rows": sorted(nets, key=lambda n: (-n["size"], n["network_id"]))}


def group(user, network_id: str) -> dict:
    return S.get_network(user, network_id)


# ------------------------------------------------------------------------------------------------ P20: charging practice
def charging_scores() -> dict:
    """The 2026 test, run once. P20b: the figures shown are at section level (analysis done after the run; the pattern-level
    figures of the original run stay in charging_2026.json and are returned too, never as the lead)."""
    m = _metric("charging_2026.json", "p20_metrics")
    core = (_metric("charging_2026_core.json", "p20_metrics").get("results") or {})
    if not m:
        return {}
    g = lambda name, scope, key: ((core.get(name) or {}).get(scope) or {}).get(key)  # noqa: E731
    return {"shown": bool(m.get("bar_met_without_station")), "shown_station": bool(m.get("bar_met_with_station")),
            "core_model": g("model_without_station", "all_2026", "core_top1_pct"), "core_baseline": g("baseline_offence_type_2025", "all_2026", "core_top1_pct"),
            "core_recent_station": g("recency_baseline_offence_type_and_station_jul_dec_2025", "all_2026", "core_top1_pct"),
            "outside_dp_model": g("model_without_station", "outside_duty_paid_liquor", "pattern_top1_pct"),
            "outside_dp_baseline": g("baseline_offence_type_2025", "outside_duty_paid_liquor", "pattern_top1_pct"),
            "pattern_model": m["without_station"]["top1_pct"], "pattern_baseline": m["baseline_offence_type"]["top1_pct"]}


def charging_for(user, case_id: str) -> dict:
    """What cases like this one were charged as (top 3 with shares), and what this case was charged as."""
    if not user.sees(case_id):
        return {"restricted": True}
    con = _con()
    r = con.execute("SELECT charged, share_charged, top_json, top_station_json, out_of_fold FROM charge_pred WHERE case_id = ?", (case_id,)).fetchone()
    con.close()
    if not r:
        return {}
    return {"charged": r[0], "share_charged": r[1], "top": json.loads(r[2]), "top_station": json.loads(r[3]), "out_of_fold": bool(r[4])}


def charging_unusual(user, station=None, district=None) -> dict:
    """Cases charged differently from most cases like them (the practice model gives the charged pattern under 5%). For legal-cell review."""
    from .charging import LOW_SHARE, NOTE
    cond, args = _scope(user, station, district)
    con = _con()
    rows = [{"case_id": r[0], "station_code": r[1], "station": r[2], "district": r[3], "cr_no": r[4], "date": r[5], "nature": r[6], "charged": r[7], "share_charged": r[8],
             "usual": (json.loads(r[9]) or [["", 0]])[0]}
            for r in con.execute("SELECT r.case_id, r.station_code, r.station, r.district, r.cr_no, r.date, r.nature, p.charged, p.share_charged, p.top_json FROM charge_pred p "
                                 f"JOIN case_ref r USING (case_id) WHERE p.share_charged < ? AND {cond} ORDER BY r.date DESC, r.case_id", [LOW_SHARE] + args)]
    n = con.execute(f"SELECT count(*) FROM charge_pred p JOIN case_ref r USING (case_id) WHERE {cond}", args).fetchone()[0]
    con.close()
    return {"rows": rows, "scored": n, "note": NOTE, "threshold_pct": round(100 * LOW_SHARE), "scores": charging_scores()}
