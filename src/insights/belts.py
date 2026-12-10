"""P19 item 3: manufacturing belts. Design: reports/testdata/designs/manufacturing_belts.md.
Villages and mandals where fermented jaggery wash or black jaggery is repeatedly detected. Village names, not coordinates."""
from __future__ import annotations

import datetime as dt
from collections import defaultdict

from .data import Case
from .movement import norm, offence_mandal

ITEMS = ("Fermented Jaggery Wash", "Black Jaggery")
MIN_VILLAGES, MIN_CASES, WINDOW_DAYS = 3, 3, 365


def is_manufacturing(c: Case) -> bool:
    return c.nature in ITEMS or any(i.get("item") in ITEMS for i in c.items)


def wash_litres(c: Case) -> float:
    return sum(float(i.get("quantity") or 0) for i in c.items if i.get("item") == "Fermented Jaggery Wash")


def villages(cases: list[Case], start: dt.date | None = None, end: dt.date | None = None) -> list[dict]:
    by = defaultdict(list)
    for c in cases:
        if is_manufacturing(c) and c.locality and (start is None or c.date >= start) and (end is None or c.date <= end):
            by[(norm(offence_mandal(c)), norm(c.locality))].append(c)
    out = []
    for (mk, vk), cs in by.items():
        out.append({"mandal_key": mk, "village_key": vk, "village": cs[0].locality, "mandal": offence_mandal(cs[0]).title(), "cases": len(cs),
                    "wash_litres": round(sum(wash_litres(c) for c in cs), 1), "no_accused": sum(1 for c in cs if not c.accused),
                    "first": min(c.date for c in cs).isoformat(), "last": max(c.date for c in cs).isoformat(), "stations": sorted({c.station_code for c in cs}),
                    "case_ids": sorted(c.case_id for c in cs)})
    return sorted(out, key=lambda v: (-v["cases"], -v["wash_litres"], v["village"]))


def belts(cases: list[Case], end: dt.date) -> list[dict]:
    """Mandals where, in the 12 months to `end`, 3 or more villages each have 3 or more manufacturing cases."""
    vs = villages(cases, end - dt.timedelta(days=WINDOW_DAYS), end)
    by = defaultdict(list)
    for v in vs:
        by[v["mandal_key"]].append(v)
    out = []
    for mk, rows in by.items():
        core = [v for v in rows if v["cases"] >= MIN_CASES]
        if len(core) >= MIN_VILLAGES:
            out.append({"mandal_key": mk, "mandal": rows[0]["mandal"], "villages_3_or_more": len(core), "villages": len(rows), "cases": sum(v["cases"] for v in rows),
                        "wash_litres": round(sum(v["wash_litres"] for v in rows), 1), "stations": sorted({s for v in rows for s in v["stations"]})})
    return sorted(out, key=lambda b: (-b["cases"], b["mandal"]))


def persistence(cases: list[Case]) -> dict:
    """Belts found from 2025 alone; then the share of 2026 manufacturing cases and wash litres in those mandals."""
    c25 = [c for c in cases if c.year == 2025]
    b25 = belts(c25, dt.date(2025, 12, 31))
    keys = {b["mandal_key"] for b in b25}
    share = lambda cs: {"manufacturing_cases": sum(1 for c in cs if is_manufacturing(c)),
                        "in_2025_belts": sum(1 for c in cs if is_manufacturing(c) and norm(offence_mandal(c)) in keys),
                        "wash_litres": round(sum(wash_litres(c) for c in cs), 1),
                        "wash_litres_in_2025_belts": round(sum(wash_litres(c) for c in cs if norm(offence_mandal(c)) in keys), 1)}
    out = {"belts_2025": len(b25), "mandals_with_a_manufacturing_case_2025": len({norm(offence_mandal(c)) for c in c25 if is_manufacturing(c)}),
           "y2025": share(c25)}
    for k in ("y2025",):
        s = out[k]
        s["cases_pct"] = round(100 * s["in_2025_belts"] / s["manufacturing_cases"], 1) if s["manufacturing_cases"] else None
        s["litres_pct"] = round(100 * s["wash_litres_in_2025_belts"] / s["wash_litres"], 1) if s["wash_litres"] else None
    return out, keys


def persistence_2026(cases: list[Case], keys: set) -> dict:
    cs = [c for c in cases if c.year == 2026]
    m = [c for c in cs if is_manufacturing(c)]
    inb = [c for c in m if norm(offence_mandal(c)) in keys]
    wl, wb = sum(wash_litres(c) for c in cs), sum(wash_litres(c) for c in inb)
    last = max(c.date for c in cases)
    now = belts(cases, last)
    return {"manufacturing_cases": len(m), "in_2025_belts": len(inb), "cases_pct": round(100 * len(inb) / len(m), 1) if m else None,
            "wash_litres": round(wl, 1), "wash_litres_in_2025_belts": round(wb, 1), "litres_pct": round(100 * wb / wl, 1) if wl else None,
            "belts_12_months_to_register_end": len(now), "of_which_also_2025_belts": sum(1 for b in now if b["mandal_key"] in keys)}
