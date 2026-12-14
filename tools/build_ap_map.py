"""Build web/src/maps/ap.json, the offline Andhra Pradesh map the hotspot pages draw (web/src/APMap.tsx).

Source: github.com/datta07/INDIAN-SHAPEFILES (MIT licence), STATES/ANDHRA PRADESH/
  - "ANDHRA PRADESH_NEW_DISTRICTS.geojson"   current districts (state outline = their union)
  - "ANDHRA PRADESH_SUBDISTRICTS.geojson"    mandals (2011 district names; kept by location, around the test-data stations)
The raw downloads are not kept in git. Usage:
  python tools/build_ap_map.py <new_districts.geojson> <subdistricts.geojson>

Output (compact): every ring is simplified (Douglas-Peucker), stored as integers in 1/10,000 degree, delta-encoded
[x0, y0, dx1, dy1, ...] with x = longitude, y = latitude. Nothing else is read or written.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "web" / "src" / "maps" / "ap.json"
Q = 10_000                        # 1/10,000 degree, about 11 m
TOL_DISTRICT = 0.0035             # simplification tolerance in degrees (about 350 m)
TOL_MANDAL = 0.0018
MANDAL_BOX = (15.9, 18.25, 79.9, 82.7)   # lat min, lat max, lon min, lon max: around the 14 test-data stations


def _dp(pts: list[tuple[float, float]], tol: float) -> list[tuple[float, float]]:
    """Douglas-Peucker, iterative."""
    if len(pts) < 4:
        return pts
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        (x1, y1), (x2, y2) = pts[a], pts[b]
        dx, dy = x2 - x1, y2 - y1
        n2 = dx * dx + dy * dy
        best, idx = -1.0, -1
        for i in range(a + 1, b):
            x, y = pts[i]
            if n2 == 0:
                d = (x - x1) ** 2 + (y - y1) ** 2
            else:
                t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / n2))
                d = (x - x1 - t * dx) ** 2 + (y - y1 - t * dy) ** 2
            if d > best:
                best, idx = d, i
        if best > tol * tol:
            keep[idx] = True
            stack += [(a, idx), (idx, b)]
    return [p for p, k in zip(pts, keep) if k]


def _area(ring) -> float:
    return abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]))) / 2


def _encode(ring) -> list[int]:
    out, px, py = [], 0, 0
    for i, (x, y) in enumerate(ring):
        qx, qy = round(x * Q), round(y * Q)
        if i and qx == px and qy == py:
            continue
        out += [qx - px, qy - py] if i else [qx, qy]
        px, py = qx, qy
    return out


def _rings(geom) -> list[list[tuple[float, float]]]:
    polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"] if geom["type"] == "MultiPolygon" else []
    return [[(float(x), float(y)) for x, y, *_ in ring] for poly in polys for ring in poly[:1]]   # outer rings only


def _simplify(geom, tol: float, min_area: float) -> list[list[int]]:
    out = []
    for ring in _rings(geom):
        if _area(ring) < min_area:
            continue
        s = _dp(ring[:-1] if ring[0] == ring[-1] else ring, tol)
        if len(s) >= 3:
            out.append(_encode(s))
    return out


def _centroid(geom) -> tuple[float, float]:
    rings = _rings(geom)
    ring = max(rings, key=_area)
    xs, ys = [p[0] for p in ring], [p[1] for p in ring]
    return sum(xs) / len(xs), sum(ys) / len(ys)


def build(districts_path: Path, mandals_path: Path) -> dict:
    d = json.loads(districts_path.read_text(encoding="utf-8"))
    m = json.loads(mandals_path.read_text(encoding="utf-8"))
    districts = []
    for f in sorted(d["features"], key=lambda f: f["properties"]["district"]):
        cx, cy = _centroid(f["geometry"])
        districts.append({"n": f["properties"]["district"], "c": [round(cx * Q), round(cy * Q)], "r": _simplify(f["geometry"], TOL_DISTRICT, 0.0004)})
    la0, la1, lo0, lo1 = MANDAL_BOX
    mandals = []
    for f in m["features"]:
        cx, cy = _centroid(f["geometry"])
        if la0 <= cy <= la1 and lo0 <= cx <= lo1:
            p = f["properties"]
            mandals.append({"n": p["sdtname"], "c": [round(cx * Q), round(cy * Q)], "r": _simplify(f["geometry"], TOL_MANDAL, 0.00005)})
    mandals.sort(key=lambda x: x["n"])
    return {"source": "github.com/datta07/INDIAN-SHAPEFILES (MIT licence): ANDHRA PRADESH_NEW_DISTRICTS and _SUBDISTRICTS, simplified",
            "q": Q, "districts": districts, "mandals": mandals}


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    data = build(Path(sys.argv[1]), Path(sys.argv[2]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    print(f"{OUT.relative_to(ROOT)}: {len(data['districts'])} districts, {len(data['mandals'])} mandals, {OUT.stat().st_size / 1000:.0f} KB")
