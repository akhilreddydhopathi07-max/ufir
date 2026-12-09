"""Crime hotspots (O4): DBSCAN over geocoded offence locations, per offence type, optional date window.

Geocoding: the extracted offence-location name of each case is matched to the station's village list in the jurisdiction
master (data/jurisdictions.json — the Department's own station/village register, with coordinates); failing that, any village
of the same district; failing that, the station's own coordinates (flagged 'approximate' and left out of clustering).
The master's `hotspot` labels are NEVER read here — they are the planted ground truth and are opened only by evaluate.py.

Parameters fixed before looking at any result: a hotspot is at least MIN_CASES cases of one offence type within EPS_KM
(DBSCAN eps / min_samples, haversine metric).
"""
from __future__ import annotations

import datetime as dt
import json
import math
import re
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from rapidfuzz import fuzz
from sklearn.cluster import DBSCAN

from ..ingest.jurisdiction import JURISDICTIONS, lookup_case, station_code_from_case_id

EPS_KM = 1.0
MIN_CASES = 5
EARTH_KM = 6371.0088
OFFENCE_LABEL = {"arrack": "ID arrack", "wash": "Fermented wash / distillation", "liquor": "Liquor (NDPL / sale without licence)",
                 "ganja": "Ganja (NDPS)", "decoy_sale": "Sale to decoy"}
OFFENCE_LABEL_TE = {"arrack": "నాటుసారా", "wash": "బెల్లం ఊట / బట్టీ", "liquor": "మద్యం (NDPL / లైసెన్స్ లేని అమ్మకం)", "ganja": "గంజాయి (NDPS)",
                    "decoy_sale": "డికాయ్‌కు అమ్మకం"}


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def village_register() -> dict[str, list[dict]]:
    """station code -> villages {name, lat, lon, district} (no hotspot labels)."""
    data = json.loads(Path(JURISDICTIONS).read_text(encoding="utf-8"))
    out = defaultdict(list)
    for d in data["districts"]:
        for c in d["circles"]:
            for s in c["stations"]:
                for p in s.get("places", []):
                    out[s["code"]].append({"name": p["name"], "lat": p["lat"], "lon": p["lon"], "district": d["district"], "station": s["code"]})
    return out


def _offence_class(items: list[str]) -> str | None:
    s = " ".join(items).lower()
    if "wash" in s:
        return "wash"
    if "ganja" in s:
        return "ganja"
    if "currency" in s:
        return "decoy_sale"
    if "arrack" in s:
        return "arrack"
    if "liquor" in s or "imfl" in s:
        return "liquor"
    return None


def geocode_cases(con: sqlite3.Connection, stations: set[str] | None = None) -> list[dict]:
    reg = village_register()
    by_district = defaultdict(list)
    for code, vs in reg.items():
        for v in vs:
            by_district[v["district"]].append(v)
    fir = dict(con.execute("SELECT case_id, fir_date FROM cases"))
    places, items = defaultdict(list), defaultdict(list)
    for cid, vj, fid in con.execute("SELECT case_id, value_json, fact_id FROM facts WHERE field='place'"):
        v = json.loads(vj)
        if v.get("role") == "offence_location":
            places[cid].append((v["name"], fid))
    for cid, vj in con.execute("SELECT case_id, value_json FROM facts WHERE field='seizure'"):
        items[cid].append(json.loads(vj).get("item") or "")
    out = []
    for cid, date in sorted(fir.items()):
        code = station_code_from_case_id(cid)
        if stations is not None and code not in stations:
            continue
        j = lookup_case(cid) or {}
        hit, how, src_fact = None, "approximate", None
        for name, fid in places.get(cid, []):
            for pool, label in ((reg.get(code, []), "village_register_station"), (by_district.get(j.get("district"), []), "village_register_district")):
                best = max(pool, key=lambda v: fuzz.ratio(_norm(v["name"]), _norm(name)), default=None)
                if best and fuzz.ratio(_norm(best["name"]), _norm(name)) >= 88:
                    hit, how, src_fact = best, label, fid
                    break
            if hit:
                break
        lat, lon = (hit["lat"], hit["lon"]) if hit else (j.get("lat"), j.get("lon"))
        out.append({"case_id": cid, "date": date, "station": code, "district": j.get("district"), "offence": _offence_class(items.get(cid, [])),
                    "place": hit["name"] if hit else (places[cid][0][0] if places.get(cid) else None), "lat": lat, "lon": lon,
                    "geocode": how, "evidence_fact": src_fact})
    return out


def detect(points: list[dict], offence: str | None = None, start: str | None = None, end: str | None = None,
           eps_km: float = EPS_KM, min_cases: int = MIN_CASES) -> list[dict]:
    pts = [p for p in points if p["geocode"] != "approximate" and (offence is None or p["offence"] == offence)
           and (start is None or p["date"] >= start) and (end is None or p["date"] <= end)]
    if len(pts) < min_cases:
        return []
    X = np.radians([[p["lat"], p["lon"]] for p in pts])
    lab = DBSCAN(eps=eps_km / EARTH_KM, min_samples=min_cases, metric="haversine", algorithm="ball_tree").fit(X).labels_
    clusters = []
    for k in sorted(set(lab) - {-1}):
        mem = [p for p, l in zip(pts, lab) if l == k]
        lat, lon = float(np.mean([p["lat"] for p in mem])), float(np.mean([p["lon"] for p in mem]))
        radius = max(haversine_km(lat, lon, p["lat"], p["lon"]) for p in mem)
        clusters.append({"offence": offence or "all", "n_cases": len(mem), "lat": round(lat, 5), "lon": round(lon, 5), "radius_km": round(radius, 2),
                         "places": Counter(p["place"] for p in mem).most_common(3), "districts": sorted({p["district"] for p in mem}),
                         "stations": sorted({p["station"] for p in mem}), "first": min(p["date"] for p in mem), "last": max(p["date"] for p in mem),
                         "offence_mix": dict(Counter(p["offence"] for p in mem)), "case_ids": sorted(p["case_id"] for p in mem)})
    clusters.sort(key=lambda c: -c["n_cases"])
    for i, c in enumerate(clusters, 1):
        c["cluster_id"] = f"{(offence or 'all').upper()}-{i}"
    return clusters


def haversine_km(lat1, lon1, lat2, lon2) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_KM * math.asin(math.sqrt(a))


def detect_all(points: list[dict], start: str | None = None, end: str | None = None) -> dict[str, list[dict]]:
    out = {"all": detect(points, None, start, end)}
    for off in ("arrack", "wash", "liquor", "ganja", "decoy_sale"):
        out[off] = detect(points, off, start, end)
    return out


def folium_map(points: list[dict], clusters: dict[str, list[dict]], path: Path | None = None, lang: str = "en"):
    import folium
    # P15: the same colour per offence type as every other screen (src/ui/style.py OFFENCE)
    colors = {"arrack": "#B42318", "wash": "#B54708", "liquor": "#175CD3", "ganja": "#067647", "decoy_sale": "#C11574", None: "#344054"}
    pts = [p for p in points if p["lat"] is not None]
    center = [float(np.mean([p["lat"] for p in pts])), float(np.mean([p["lon"] for p in pts]))] if pts else [16.5, 81.0]
    m = folium.Map(location=center, zoom_start=8, tiles="OpenStreetMap", control_scale=True)
    labels = OFFENCE_LABEL_TE if lang == "te" else OFFENCE_LABEL
    case_layer = folium.FeatureGroup(name="Cases" if lang == "en" else "కేసులు")
    for p in pts:
        folium.CircleMarker([p["lat"], p["lon"]], radius=3, color=colors.get(p["offence"], "#52514e"), fill=True, fill_opacity=0.7, weight=0,
                            tooltip=f"{p['case_id']} · {labels.get(p['offence'], '—')} · {p['place'] or '?'}" + (" (approx.)" if p["geocode"] == "approximate" else "")).add_to(case_layer)
    case_layer.add_to(m)
    for off, cl in clusters.items():
        if off == "all":
            continue
        grp = folium.FeatureGroup(name=(labels.get(off, off) + (" hotspots" if lang == "en" else " హాట్‌స్పాట్‌లు")))
        for c in cl:
            tip = f"{c['cluster_id']}: {c['n_cases']} cases · {', '.join(n for n, _ in c['places'])} · {c['first']} → {c['last']}"
            folium.Circle([c["lat"], c["lon"]], radius=max(600, c["radius_km"] * 1000 + 400), color=colors.get(off), weight=2, fill=True, fill_opacity=0.12,
                          tooltip=tip).add_to(grp)
            # fixed-size ring so the hotspot stays visible at district / state zoom
            folium.CircleMarker([c["lat"], c["lon"]], radius=16, color=colors.get(off), weight=3, fill=True, fill_opacity=0.08, tooltip=tip).add_to(grp)
        grp.add_to(m)
    folium.LayerControl(collapsed=False).add_to(m)
    if path:
        m.save(str(path))
    return m
