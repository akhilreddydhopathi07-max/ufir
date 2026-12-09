"""Write data/jurisdictions_testdata.json: the 14 stations of the test register, their districts and HQ (P13 item 2).

    python3 -m src.register.jurisdiction_map --db data/testdata/ufir_register.db

Built from the store's register_cases table: station names, districts and the mean of each station's case coordinates -
aggregates only. The register does not say which circle a station belongs to, so every station is its own placeholder
circle and the Circle Inspector role stays "pending a station -> circle list". Officer names are not in the register.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.ingest.jurisdiction import JURISDICTIONS, TESTDATA_JURISDICTIONS  # noqa: E402

CIRCLE_STATUS = "pending a station → circle list from the Department"


def build(con: sqlite3.Connection) -> dict:
    roles = json.loads(JURISDICTIONS.read_text(encoding="utf-8"))["roles"]
    districts, users = {}, {"hq": ["HQ", None, "Commissioner, Prohibition & Excise (HQ)"]}
    for code, station, district, lat, lon, n in con.execute(
            "SELECT station_code, station, district, AVG(lat), AVG(lon), COUNT(*) FROM register_cases GROUP BY station_code ORDER BY district, station"):
        d = districts.setdefault(district, {"district": district, "circles": []})
        d["circles"].append({"circle": f"{station} (circle pending)", "stations": [
            {"station": station, "code": code, "lat": round(lat, 5), "lon": round(lon, 5), "cases_in_test_register": n, "places": [],
             "sub_inspector": {"name": f"Sub-Inspector, {station}", "rank": "Sub-Inspector of Excise", "station": code}}]})
    for d in districts:
        users["ds_" + d.lower().replace(" ", "_")] = ["DS", d, f"District Prohibition & Excise Officer, {d}"]
    for d in districts.values():
        for c in d["circles"]:
            s = c["stations"][0]
            users["si_" + s["code"].lower()] = ["SI", s["code"], f"Sub-Inspector, {s['station']} station"]
    return {"kind": "register", "label": "Department test data: accused pseudonymised, personal details masked", "circle_status": CIRCLE_STATUS,
            "generated_from": "register_cases (station, district, mean case coordinates) - no personal data",
            "districts": list(districts.values()), "roles": roles, "demo_users": users}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True)
    ap.add_argument("--out", default=str(TESTDATA_JURISDICTIONS))
    a = ap.parse_args(argv)
    data = build(sqlite3.connect(a.db))
    Path(a.out).write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {a.out}: {sum(len(d['circles']) for d in data['districts'])} stations, {len(data['districts'])} districts, {len(data['demo_users'])} demo users")


if __name__ == "__main__":
    main()
