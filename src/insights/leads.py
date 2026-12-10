"""P18 item 2: leads for cases with no named accused. Design: reports/testdata/designs/leads_unknown_accused.md.

A lead is a person accused in earlier cases of the same offence type, nearby and recently. It is a lead for review, not evidence."""
from __future__ import annotations

import datetime as dt
import statistics
from collections import defaultdict

from .data import Case, km

D_GRID = (0.5, 1.0, 2.0, 5.0)          # km
T_GRID = (30, 90, 180, 365)            # days
TOP = 10


def _persons(c: Case) -> list[str]:
    return sorted({a.person_id for a in c.accused if a.person_id})


def by_nature(cases: list[Case]) -> dict:
    out = defaultdict(list)
    for c in cases:
        if c.lat is not None and c.lon is not None and _persons(c):
            out[c.nature].append(c)
    for v in out.values():
        v.sort(key=lambda c: (c.date, c.case_id))
    return out


def candidates(target: Case, history: list[Case], d_km: float, t_days: int) -> list[dict]:
    """Ranked leads for one case. `history` = cases of the same offence type that name a person.
    Rank: number of qualifying earlier cases, then the most recent of them, then the nearest."""
    lo = target.date - dt.timedelta(days=t_days)
    agg = {}
    for h in history:
        if h.date >= target.date:
            break                                              # history is in date order: strictly earlier cases only
        if h.date < lo or h.case_id == target.case_id:
            continue
        dist = km(target.lat, target.lon, h.lat, h.lon)
        if dist > d_km:
            continue
        for pid in _persons(h):
            a = agg.setdefault(pid, {"person_id": pid, "n": 0, "last": h.date, "dist": dist, "cases": []})
            a["n"] += 1
            a["cases"].append(h.case_id)
            a["last"] = max(a["last"], h.date)
            a["dist"] = min(a["dist"], dist)
    return sorted(agg.values(), key=lambda a: (-a["n"], -a["last"].toordinal(), a["dist"], a["person_id"]))


def evaluate(cases: list[Case], d_km: float, t_days: int, target_year: int) -> dict:
    """Hide-and-recall. One trial per (case, accused person). Counts only.
    History is whatever is passed in: 2025 targets are scored with 2025 cases only; 2026 targets with all cases."""
    groups = by_nature(cases)
    first_seen = {}
    for c in sorted(cases, key=lambda c: (c.date, c.case_id)):
        for pid in _persons(c):
            first_seen.setdefault(pid, c.date)
    n = hit3 = hit10 = reach = rhit3 = rhit10 = 0
    b3 = b10 = rb3 = rb10 = 0
    rnd3 = rnd10 = 0.0
    lengths = []
    for nature, hist in groups.items():
        by_station = defaultdict(list)
        for h in hist:
            by_station[h.station_code].append(h)
        for tgt in hist:
            if tgt.year != target_year:
                continue
            cand = [a["person_id"] for a in candidates(tgt, hist, d_km, t_days)]
            lengths.append(len(cand))
            reg = defaultdict(lambda: [0, dt.date.min])
            for h in by_station[tgt.station_code]:
                if h.date >= tgt.date:
                    break
                for pid in _persons(h):
                    reg[pid][0] += 1
                    reg[pid][1] = max(reg[pid][1], h.date)
            regulars = [p for p, _ in sorted(reg.items(), key=lambda kv: (-kv[1][0], -kv[1][1].toordinal(), kv[0]))]
            for pid in _persons(tgt):
                n += 1
                reachable = first_seen[pid] < tgt.date          # the person has an earlier case anywhere, of any offence type
                h3, h10 = pid in cand[:3], pid in cand[:TOP]
                g3, g10 = pid in regulars[:3], pid in regulars[:TOP]
                hit3 += h3; hit10 += h10; b3 += g3; b10 += g10
                if pid in reg:
                    rnd3 += min(3, len(reg)) / len(reg); rnd10 += min(TOP, len(reg)) / len(reg)
                if reachable:
                    reach += 1; rhit3 += h3; rhit10 += h10; rb3 += g3; rb10 += g10
    pct = lambda a, b: round(100 * a / b, 1) if b else None
    return {"d_km": d_km, "t_days": t_days, "target_year": target_year, "trials": n, "reachable": reach,
            "hit_top3": hit3, "hit_top10": hit10, "recall_top3_pct": pct(hit3, n), "recall_top10_pct": pct(hit10, n),
            "reachable_recall_top3_pct": pct(rhit3, reach), "reachable_recall_top10_pct": pct(rhit10, reach),
            "station_regulars": {"hit_top3": b3, "hit_top10": b10, "recall_top3_pct": pct(b3, n), "recall_top10_pct": pct(b10, n),
                                 "reachable_recall_top3_pct": pct(rb3, reach), "reachable_recall_top10_pct": pct(rb10, reach)},
            "random_from_station": {"expected_recall_top3_pct": pct(rnd3, n), "expected_recall_top10_pct": pct(rnd10, n)},
            "median_list_length": statistics.median(lengths) if lengths else 0,
            "lists_empty": sum(1 for x in lengths if x == 0), "lists": len(lengths)}


def choose(grid_results: list[dict]) -> dict:
    """Design rule: highest recall in the top 10 on 2025 among pairs whose median list length is 10 or fewer; ties to the smaller
    window (smaller distance first, then fewer days)."""
    ok = [r for r in grid_results if r["median_list_length"] <= 10]
    return sorted(ok, key=lambda r: (-r["hit_top10"], r["d_km"], r["t_days"]))[0]


def build(cases: list[Case], d_km: float, t_days: int) -> list[dict]:
    """Leads for every case with no accused entry at all. Rows for the derived table."""
    groups = by_nature(cases)
    rows = []
    for tgt in cases:
        if tgt.accused or tgt.lat is None:
            continue
        for rank, a in enumerate(candidates(tgt, groups.get(tgt.nature, []), d_km, t_days)[:TOP], 1):
            rows.append({"case_id": tgt.case_id, "rank": rank, "person_id": a["person_id"], "n_cases": a["n"], "last_date": a["last"].isoformat(),
                         "min_km": round(a["dist"], 2), "support_cases": a["cases"]})
    return rows
