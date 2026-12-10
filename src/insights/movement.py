"""P19 item 2: where the accused live and where the cases are. Design: reports/testdata/designs/movement_map.md.
One count per accused entry; a movement is an entry whose residence mandal differs from the mandal of the place of offence.
It says where accused came from, not how liquor moved."""
from __future__ import annotations

import statistics
from collections import defaultdict

from .data import Case

MIN_FLOW = 5            # P19b: a route with fewer than 5 accused entries is never shown, on any screen or export


def norm(s: str) -> str:
    return "".join(ch for ch in (s or "").lower() if ch.isalnum())


def offence_mandal(c: Case) -> str:
    parts = [p.strip() for p in (c.locality or "").split(",") if p.strip()]
    return parts[-1] if parts else ""


def entries(cases: list[Case]) -> list[dict]:
    """One row per accused entry with both mandals known."""
    out = []
    for c in cases:
        om = offence_mandal(c)
        for a in c.accused:
            if a.mandal and om:
                out.append({"case_id": c.case_id, "station_code": c.station_code, "district": c.district, "date": c.date.isoformat(), "nature": c.nature,
                            "from_key": norm(a.mandal), "to_key": norm(om), "from_name": " ".join(a.mandal.split()).title(), "to_name": om.title(),
                            "moved": int(norm(a.mandal) != norm(om))})
    return out


def mandal_points(cases: list[Case]) -> dict:
    by = defaultdict(list)
    for c in cases:
        if c.lat is not None and offence_mandal(c):
            by[norm(offence_mandal(c))].append((c.lat, c.lon))
    return {k: (round(statistics.mean(p[0] for p in v), 5), round(statistics.mean(p[1] for p in v), 5), len(v)) for k, v in by.items()}


def flows(rows: list[dict], min_flow: int = MIN_FLOW) -> list[dict]:
    agg = defaultdict(lambda: {"n": 0, "cases": set(), "natures": defaultdict(int)})
    names = {}
    for r in rows:
        if not r["moved"]:
            continue
        k = (r["from_key"], r["to_key"])
        agg[k]["n"] += 1
        agg[k]["cases"].add(r["case_id"])
        agg[k]["natures"][r["nature"]] += 1
        names[r["from_key"]] = r["from_name"]; names[r["to_key"]] = r["to_name"]
    out = [{"from_key": a, "to_key": b, "from": names[a], "to": names[b], "entries": v["n"], "cases": sorted(v["cases"]),
            "top_nature": max(v["natures"], key=v["natures"].get)} for (a, b), v in agg.items() if v["n"] >= min_flow]
    return sorted(out, key=lambda f: (-f["entries"], f["from"], f["to"]))


def tally(cases: list[Case]) -> dict:
    rows, pts = entries(cases), mandal_points(cases)
    out = {}
    for label, rs in (("all", rows), ("2025", [r for r in rows if r["date"] < "2026"]), ("2026", [r for r in rows if r["date"] >= "2026"])):
        moved = [r for r in rs if r["moved"]]
        out[label] = {"entries_with_both_mandals": len(rs), "same_mandal": len(rs) - len(moved), "different_mandal": len(moved),
                      "different_pct": round(100 * len(moved) / len(rs), 1) if rs else None,
                      "residence_mandal_has_no_case_in_register": sum(1 for r in moved if r["from_key"] not in pts),
                      "flows_of_5_or_more": len(flows(rs)), "entries_in_those_flows": sum(f["entries"] for f in flows(rs))}
    out["accused_entries_total"] = sum(len(c.accused) for c in cases)
    return out
