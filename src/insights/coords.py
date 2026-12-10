"""P18 item 6: shared coordinates for the station to review. Design and count: reports/testdata/designs/coordinate_check.md and
reports/testdata/p18_metrics/coordinate_precision.json.

A point is a latitude and longitude as recorded (6 decimals). When cases in different villages carry the same point, the
coordinate is not a scene location. The app works from the stored (masked) data, so it uses the village and mandal of each case
(the P13 locality), not the withheld door or street detail: it cannot tell "same premises" apart and does not try."""
from __future__ import annotations

from collections import defaultdict

from .data import Case

HEAVY = 5


def _loc(c: Case) -> str:
    return " ".join((c.locality or "").lower().split())


def build(cases: list[Case]) -> tuple[list[dict], list[dict]]:
    by = defaultdict(list)
    for c in cases:
        if c.lat is not None and c.lon is not None:
            by[(round(c.lat, 6), round(c.lon, 6))].append(c)
    points, members = [], []
    shared = sorted(((k, v) for k, v in by.items() if len(v) >= 2), key=lambda kv: (-len(kv[1]), kv[0]))
    for i, ((lat, lon), cs) in enumerate(shared, 1):
        locs = sorted({_loc(c) for c in cs} - {""})
        points.append({"point_id": i, "lat": lat, "lon": lon, "n_cases": len(cs), "n_localities": len(locs), "n_stations": len({c.station_code for c in cs}),
                       "kind": "one_village" if len(locs) <= 1 else "several_villages", "heavy": int(len(cs) >= HEAVY),
                       "first": min(c.date for c in cs).isoformat(), "last": max(c.date for c in cs).isoformat(), "localities": locs[:12]})
        members += [{"point_id": i, "case_id": c.case_id, "station_code": c.station_code} for c in sorted(cs, key=lambda c: (c.date, c.case_id))]
    return points, members


def tally(cases: list[Case]) -> dict:
    points, members = build(cases)
    n = sum(1 for c in cases if c.lat is not None)
    k = lambda f: {"points": sum(1 for p in points if f(p)), "cases": sum(p["n_cases"] for p in points if f(p))}
    return {"cases_with_coordinates": n, "shared_points": k(lambda p: True), "cases_on_a_shared_point_pct": round(100 * len(members) / n, 1) if n else None,
            "one_village": k(lambda p: p["kind"] == "one_village"), "several_villages": k(lambda p: p["kind"] == "several_villages"),
            "heavy_5_or_more": k(lambda p: p["heavy"]), "heavy_several_villages": k(lambda p: p["heavy"] and p["kind"] == "several_villages"),
            "shared_across_stations": k(lambda p: p["n_stations"] > 1),
            "note": "village = the P13 locality (village and mandal) as stored; the withheld door or street detail is not used"}
