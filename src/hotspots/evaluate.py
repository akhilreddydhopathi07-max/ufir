"""Hotspot evaluation against the four planted hotspots (H1–H4) — the ONLY place their labels are read.

    python3 -m src.hotspots.evaluate      → reports/hotspots_eval.{md,json}, reports/hotspots_map.html
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.extract.store import DB_PATH  # noqa: E402
from src.hotspots.hotspots import EPS_KM, MIN_CASES, OFFENCE_LABEL, detect, detect_all, folium_map, geocode_cases, haversine_km  # noqa: E402

MATCH_KM = 2.0
# offence types the planted hotspots were described with (data/jurisdictions.json → hotspots)
HOTSPOT_TYPES = {"H1": {"arrack", "wash"}, "H2": {"liquor"}, "H3": {"ganja"}, "H4": {"liquor"}}
WINDOWS = {"all years": (None, None), "2021–2023": ("2021-01-01", "2023-12-31"), "2024–2026": ("2024-01-01", "2026-12-31")}


def planted() -> dict[str, dict]:
    data = json.loads((ROOT / "data" / "jurisdictions.json").read_text(encoding="utf-8"))
    out = {h: {"label": d, "places": []} for h, d in data["hotspots"].items()}
    for d in data["districts"]:
        for c in d["circles"]:
            for s in c["stations"]:
                for p in s.get("places", []):
                    if p.get("hotspot"):
                        out[p["hotspot"]]["places"].append({"name": p["name"], "lat": p["lat"], "lon": p["lon"], "station": s["code"]})
    return out


def match(clusters: list[dict], hs: dict) -> tuple[dict, list[dict]]:
    """hotspot -> matching cluster ids; clusters not within MATCH_KM of any planted hotspot place."""
    found = {h: [] for h in hs}
    false = []
    for c in clusters:
        near = [h for h, v in hs.items() if any(haversine_km(c["lat"], c["lon"], p["lat"], p["lon"]) <= MATCH_KM for p in v["places"])]
        for h in near:
            if c["offence"] == "all" or c["offence"] in HOTSPOT_TYPES[h]:
                found[h].append(c["cluster_id"])
        if not near:
            false.append(c)
    return found, false


def main():
    con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    pts = geocode_cases(con)
    hs = planted()
    geo = {k: sum(1 for p in pts if p["geocode"] == k) for k in ("village_register_station", "village_register_district", "approximate")}
    results = {}
    for wname, (s, e) in WINDOWS.items():
        cl = detect_all(pts, s, e)
        per_type = {off: c for off, c in cl.items() if off != "all"}
        typed = [c for cs in per_type.values() for c in cs]
        found, false = match(typed, hs)
        found_all, false_all = match(cl["all"], hs)
        results[wname] = {"clusters_by_type": {k: len(v) for k, v in cl.items()}, "recovered_by_type_clustering": {h: v for h, v in found.items()},
                          "recall_type": sum(1 for v in found.values() if v) / len(hs), "false_clusters_type": [c["cluster_id"] for c in false],
                          "recovered_all_offences": {h: v for h, v in found_all.items()}, "recall_all": sum(1 for v in found_all.values() if v) / len(hs),
                          "false_clusters_all": [c["cluster_id"] for c in false_all],
                          "clusters": {k: [{x: c[x] for x in ("cluster_id", "n_cases", "lat", "lon", "radius_km", "places", "districts", "first", "last", "offence_mix")}
                                           for c in v] for k, v in cl.items()}}
    # sensitivity of the fixed parameters (reported, not used to choose)
    sens = {}
    for mc in (3, 4, 5, 6, 8):
        typed = [c for off in ("arrack", "wash", "liquor", "ganja", "decoy_sale") for c in detect(pts, off, min_cases=mc)]
        f, fa = match(typed, hs)
        sens[mc] = {"recall": sum(1 for v in f.values() if v) / len(hs), "clusters": len(typed), "false": len(fa)}
    out = {"eps_km": EPS_KM, "min_cases": MIN_CASES, "match_km": MATCH_KM, "geocoding": geo, "n_cases": len(pts), "planted": hs,
           "windows": results, "sensitivity_min_cases": sens}
    rep = ROOT / "reports"; rep.mkdir(exist_ok=True)
    (rep / "hotspots_eval.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    folium_map(pts, detect_all(pts), rep / "hotspots_map.html")
    L = ["# Hotspots (O4) — DBSCAN on geocoded offence locations", "",
         f"Parameters fixed before looking at results: a hotspot is ≥ {MIN_CASES} cases of one offence type within {EPS_KM:g} km (DBSCAN, haversine). "
         f"A planted hotspot counts as recovered when a cluster of a matching offence type has its centre within {MATCH_KM:g} km of the planted place. "
         "Planted hotspot labels are read only by this evaluation.", "",
         f"Geocoding of the {len(pts)} cases: {geo['village_register_station']} matched to a village of their own station in the jurisdiction master, "
         f"{geo['village_register_district']} to a village elsewhere in the district, {geo['approximate']} left at the station's coordinates (not clustered).", "",
         "| Window | Recall of planted hotspots (per-type clustering) | Clusters found | Clusters not near a planted hotspot | Recall (all offences pooled) |", "|---|---|---|---|---|"]
    for w, r in results.items():
        n_typed = sum(v for k, v in r["clusters_by_type"].items() if k != "all")
        L.append(f"| {w} | {r['recall_type']:.0%} ({sum(1 for v in r['recovered_by_type_clustering'].values() if v)} of 4) | {n_typed} | {len(r['false_clusters_type'])} | {r['recall_all']:.0%} |")
    L += ["", "## Planted hotspots", "", "| Hotspot | Description | Recovered by (all years) |", "|---|---|---|"]
    ra = results["all years"]
    for h, v in hs.items():
        L.append(f"| {h} | {v['label']} | {', '.join(ra['recovered_by_type_clustering'][h]) or '—'} |")
    L += ["", "## Clusters found (all years)", "", "| Cluster | Offence type | Cases | Main places | Districts | Span | Near a planted hotspot? |", "|---|---|---|---|---|---|---|"]
    false_ids = set(ra["false_clusters_type"])
    for off in ("arrack", "wash", "liquor", "ganja", "decoy_sale"):
        for c in ra["clusters"][off]:
            L.append(f"| {c['cluster_id']} | {OFFENCE_LABEL[off]} | {c['n_cases']} | {', '.join(f'{n} ({k})' for n, k in c['places'])} | {', '.join(c['districts'])} | "
                     f"{c['first']} → {c['last']} | {'no' if c['cluster_id'] in false_ids else 'yes'} |")
    L += ["", "A cluster that is not near a planted hotspot is not necessarily wrong: it is a real concentration of cases in the synthetic data that the "
          "generator did not label as a hotspot. Officers judge it on the map.", "",
          "## Sensitivity (reported only; the parameters above were fixed in advance)", "",
          "| min cases | recall | clusters | not near a planted hotspot |", "|---|---|---|---|"]
    for mc, r in sens.items():
        L.append(f"| {mc} | {r['recall']:.0%} | {r['clusters']} | {r['false']} |")
    L += ["", "Map: reports/hotspots_map.html (case points coloured by offence type, detected hotspots as circles; planted labels are not drawn).", ""]
    (rep / "hotspots_eval.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
