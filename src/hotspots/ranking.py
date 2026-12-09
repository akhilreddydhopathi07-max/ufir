"""Ranked hotspots on register coordinates (P13 item 5).

Detection is unchanged: the fixed rule of the proposal (>= 5 cases of one offence type within 1 km, DBSCAN, src/hotspots/hotspots.py).
On the Department's register that rule gives more than 200 clusters, so they are ranked.

    priority = sum over the cluster's cases of  recency_weight(case) x offence_weight(offence type)
    recency_weight = 0.5 ** (age in days / HALF_LIFE_DAYS), age measured from the newest case in the store ("as of")

Every parameter below was fixed BEFORE the 2026 cases were scored. HALF_LIFE_DAYS was chosen on 2025 cases only
(clusters from Jan-Jun 2025 ranked, scored on where Jul-Dec 2025 cases fell; see src/hotspots/ranking_eval.py). The offence
weights are our stated assumption - manufacture and illicit supply above licensed-liquor and consumption offences - and are
one line to change if the Department sets its own priorities.
"""
from __future__ import annotations

import datetime as dt
import json
import sqlite3
from collections import Counter

from .hotspots import EPS_KM, MIN_CASES, detect, haversine_km

HALF_LIFE_DAYS = 180
RECENT_DAYS = 90
WIDE_RADIUS_KM = 2.0            # DBSCAN can chain neighbouring groups; clusters wider than this are labelled "wide area"
OFFENCE_WEIGHT = {"Illicitly Distilled - Liquor": 1.0, "Fermented Jaggery Wash": 1.0, "Non-Duty Paid - Liquor": 1.0, "Non-Duty Paid - Beer": 1.0,
                  "Dry Ganja": 1.0, "Narcotics Drugs & Psychotropic Substances": 1.0, "Rectified Spirit": 1.0, "Black Jaggery": 0.8,
                  "Duty Paid - Liquor": 0.6, "Duty Paid - Beer": 0.6, "Public Consumption": 0.3}
DEFAULT_WEIGHT = 0.5
SCHEMA = """
CREATE TABLE IF NOT EXISTS hotspot_clusters (
  rank INTEGER, cluster_id TEXT PRIMARY KEY, offence TEXT, priority REAL, n_cases INTEGER, n_recent INTEGER, lat REAL, lon REAL, radius_km REAL,
  wide_area INTEGER, first_date TEXT, last_date TEXT, stations_json TEXT, districts_json TEXT, localities_json TEXT, case_ids_json TEXT,
  as_of TEXT, params_json TEXT);
"""


def params(half_life: int = HALF_LIFE_DAYS) -> dict:
    return {"eps_km": EPS_KM, "min_cases": MIN_CASES, "half_life_days": half_life, "recent_days": RECENT_DAYS, "offence_weight": OFFENCE_WEIGHT,
            "default_weight": DEFAULT_WEIGHT, "wide_radius_km": WIDE_RADIUS_KM}


def register_points(con: sqlite3.Connection, start: str | None = None, end: str | None = None, stations: set | None = None) -> list[dict]:
    q = "SELECT case_id, date, station_code, district, nature, lat, lon, locality FROM register_cases"
    return [{"case_id": c, "date": d, "station": s, "district": di, "offence": n, "place": loc, "lat": la, "lon": lo, "geocode": "register"}
            for c, d, s, di, n, la, lo, loc in con.execute(q)
            if (start is None or d >= start) and (end is None or d <= end) and (stations is None or s in stations)]


def rank_clusters(points: list[dict], as_of: str | None = None, half_life: int = HALF_LIFE_DAYS, by: str = "priority") -> list[dict]:
    """Detect per offence type, then rank. `by`: 'priority' (count x recency x offence weight) or 'count' (the baseline)."""
    if not points:
        return []
    as_of_d = dt.date.fromisoformat(as_of or max(p["date"] for p in points))
    date_of = {p["case_id"]: dt.date.fromisoformat(p["date"]) for p in points}
    out = []
    for off in sorted({p["offence"] for p in points}):
        for c in detect(points, off):
            ages = [(as_of_d - date_of[cid]).days for cid in c["case_ids"]]
            w = OFFENCE_WEIGHT.get(off, DEFAULT_WEIGHT)
            c["priority"] = round(sum(0.5 ** (max(a, 0) / half_life) for a in ages) * w, 3)
            c["n_recent"] = sum(1 for a in ages if a <= RECENT_DAYS)
            c["wide_area"] = c["radius_km"] > WIDE_RADIUS_KM
            c["offence"] = off
            out.append(c)
    key = (lambda c: (-c["priority"], -c["n_cases"], c["offence"], c["lat"])) if by == "priority" else (lambda c: (-c["n_cases"], c["offence"], c["lat"]))
    out.sort(key=key)
    for i, c in enumerate(out, 1):
        c["rank"] = i
        c["cluster_id"] = f"H{i:03d}"
    return out


def build_ranked_hotspots(con: sqlite3.Connection) -> dict:
    con.executescript(SCHEMA)
    con.execute("DELETE FROM hotspot_clusters")
    pts = register_points(con)
    as_of = max(p["date"] for p in pts)
    cl = rank_clusters(pts, as_of)
    pj = json.dumps(params())
    con.executemany("INSERT INTO hotspot_clusters VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    [(c["rank"], c["cluster_id"], c["offence"], c["priority"], c["n_cases"], c["n_recent"], c["lat"], c["lon"], c["radius_km"], int(c["wide_area"]),
                      c["first"], c["last"], json.dumps(c["stations"]), json.dumps(c["districts"]),
                      json.dumps([p for p, _ in c["places"]]), json.dumps(c["case_ids"]), as_of, pj) for c in cl])
    con.commit()
    return {"clusters": len(cl), "cases_in_clusters": sum(c["n_cases"] for c in cl), "as_of": as_of, "wide_area": sum(c["wide_area"] for c in cl),
            "by_offence": dict(Counter(c["offence"] for c in cl).most_common())}


def load_ranked(con: sqlite3.Connection, stations: set | None = None, offence: str | None = None, limit: int | None = None) -> list[dict]:
    """Stored ranked clusters. For a scoped user only clusters lying wholly inside the user's stations are returned
    (a cluster that crosses into another station is a matter for the district / HQ view)."""
    rows = con.execute("SELECT rank, cluster_id, offence, priority, n_cases, n_recent, lat, lon, radius_km, wide_area, first_date, last_date, "
                       "stations_json, districts_json, localities_json, case_ids_json, as_of FROM hotspot_clusters ORDER BY rank").fetchall()
    out = []
    for r in rows:
        st = json.loads(r[12])
        if stations is not None and not set(st) <= set(stations):
            continue
        if offence and r[2] != offence:
            continue
        out.append({"rank": r[0], "cluster_id": r[1], "offence": r[2], "priority": r[3], "n_cases": r[4], "n_recent": r[5], "lat": r[6], "lon": r[7],
                    "radius_km": r[8], "wide_area": bool(r[9]), "first": r[10], "last": r[11], "stations": st, "districts": json.loads(r[13]),
                    "localities": json.loads(r[14]), "case_ids": json.loads(r[15]), "as_of": r[16]})
    return out[:limit] if limit else out


def capture(clusters: list[dict], later_points: list[dict], top_k: int, radius_km: float = EPS_KM) -> dict:
    """Share of later cases of the same offence type that fall within `radius_km` of one of the top-k ranked cluster centres."""
    top = clusters[:top_k]
    hit = 0
    for p in later_points:
        hit += any(c["offence"] == p["offence"] and haversine_km(c["lat"], c["lon"], p["lat"], p["lon"]) <= max(radius_km, min(c["radius_km"], WIDE_RADIUS_KM))
                   for c in top)
    return {"top_k": top_k, "later_cases": len(later_points), "captured": hit, "capture_pct": round(100 * hit / len(later_points), 1) if later_points else None}
