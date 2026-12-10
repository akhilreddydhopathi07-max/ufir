"""P19 item 1: where next - a ranking of areas for the coming month, and areas where cases have recently risen.
Design: reports/testdata/designs/emerging_hotspots.md. Two kinds of area, scored the same way: map cells and villages.
The ranking follows where cases were detected; it is a list of areas for review, not a forecast of offending."""
from __future__ import annotations

import datetime as dt
import math
import statistics
from collections import defaultdict

from .data import Case

H_GRID = (1, 2, 3, 6, 12)          # half-life, months
CELL_GRID = (1.0, 2.0, 5.0)        # km
TOP = 20


def village_key(c: Case) -> str:
    return "".join(ch for ch in (c.locality or "").lower() if ch.isalnum() or ch == ",")


def cell_key(c: Case, size_km: float) -> str:
    y = c.lat * 110.574
    x = c.lon * 111.320 * math.cos(math.radians(16.9))        # one projection for both districts
    return f"{math.floor(x / size_km)}:{math.floor(y / size_km)}"


def area_of(c: Case, kind: str, size_km: float = 1.0) -> str | None:
    if kind == "village":
        return village_key(c) or None
    return cell_key(c, size_km) if c.lat is not None and c.lon is not None else None


def month_starts(first: dt.date, last: dt.date) -> list[dt.date]:
    out, d = [], dt.date(first.year, first.month, 1)
    while d <= last:
        out.append(d)
        d = dt.date(d.year + (d.month == 12), d.month % 12 + 1, 1)
    return out


def _next_month(d: dt.date) -> dt.date:
    return dt.date(d.year + (d.month == 12), d.month % 12 + 1, 1)


def scores(history: list[tuple], as_of: dt.date, method: str, h: float = 3) -> dict:
    """history = [(area, date)] of cases before `as_of`. method: 'decay' | 'last3' | 'all'."""
    s = defaultdict(float)
    for area, d in history:
        age = (as_of - d).days / 30.4375
        if method == "decay":
            s[area] += 0.5 ** (age / h)
        elif method == "all":
            s[area] += 1.0
        elif method == "last3":
            s[area] += 1.0 if age <= 3 else 0.0
    return s


def rank(s: dict, last_seen: dict) -> list[str]:
    """Highest score first; ties to the area seen most recently, then by name (so that a ranking is always the same)."""
    return sorted(s, key=lambda a: (-s[a], -last_seen[a].toordinal(), a))


def evaluate(cases: list[Case], kind: str, months: list[dt.date], method: str, h: float = 3, size_km: float = 1.0, nature: str | None = None) -> dict:
    rows = sorted(((area_of(c, kind, size_km), c.date) for c in cases if (nature is None or c.nature == nature)), key=lambda r: r[1])
    rows = [r for r in rows if r[0]]
    out = []
    for m in months:
        end = _next_month(m)
        hist = [r for r in rows if r[1] < m]
        target = [r for r in rows if m <= r[1] < end]
        if not hist or not target:
            continue
        last_seen = {}
        for a, d in hist:
            last_seen[a] = d
        ranked = rank(scores(hist, m, method, h), last_seen)
        n_areas = len(last_seen)
        k5 = max(1, math.ceil(0.05 * n_areas))
        res = {"month": m.isoformat()[:7], "cases": len(target), "areas": n_areas}
        for name, k in (("top20", min(TOP, n_areas)), ("top5pct", k5)):
            top = set(ranked[:k])
            hit = sum(1 for a, _ in target if a in top) / len(target)
            res[name] = {"k": k, "hit_rate": hit, "index": hit / (k / n_areas)}
        out.append(res)
    mean = lambda f: round(statistics.mean(f(r) for r in out), 4) if out else None
    return {"kind": kind, "method": method, "h": h if method == "decay" else None, "size_km": size_km if kind == "cell" else None, "nature": nature or "all",
            "months": len(out), "cases": sum(r["cases"] for r in out), "areas_last_month": out[-1]["areas"] if out else 0,
            "top20_hit_rate": mean(lambda r: r["top20"]["hit_rate"]), "top20_index": mean(lambda r: r["top20"]["index"]),
            "top20_hit_rate_sd": round(statistics.pstdev(r["top20"]["hit_rate"] for r in out), 4) if out else None,
            "top5pct_hit_rate": mean(lambda r: r["top5pct"]["hit_rate"]), "top5pct_index": mean(lambda r: r["top5pct"]["index"]),
            "top5pct_k_last_month": out[-1]["top5pct"]["k"] if out else 0, "random_top20_hit_rate": mean(lambda r: r["top20"]["k"] / r["areas"])}


def choose(results: list[dict]) -> dict:
    """Highest mean top-20 hit rate; ties to the shorter half-life and the smaller cell."""
    return sorted(results, key=lambda r: (-r["top20_hit_rate"], r["h"], r["size_km"] or 0))[0]


def emerging(rows: list[tuple], as_of: dt.date) -> dict:
    """Fixed rule: 3 or more cases in the last 90 days and at least twice as many as in the 90 days before. rows = [(area, date)]."""
    recent, prior = defaultdict(int), defaultdict(int)
    for a, d in rows:
        age = (as_of - d).days
        if 0 < age <= 90:
            recent[a] += 1
        elif 90 < age <= 180:
            prior[a] += 1
    return {a: {"recent": n, "prior": prior.get(a, 0)} for a, n in recent.items() if n >= 3 and n >= 2 * prior.get(a, 0)}


def emerging_check(cases: list[Case], kind: str, months: list[dt.date], size_km: float = 1.0) -> dict:
    rows = [(area_of(c, kind, size_km), c.date) for c in cases]
    rows = [r for r in rows if r[0]]
    f = fh = b = bh = 0
    for m in months:
        end = _next_month(m)
        nxt = {a for a, d in rows if m <= d < end}
        hist = [r for r in rows if r[1] < m]
        flagged = set(emerging(hist, m))
        busy = defaultdict(int)
        for a, d in hist:
            if 0 < (m - d).days <= 90:
                busy[a] += 1
        base = {a for a, n in busy.items() if n >= 3}
        f += len(flagged); fh += len(flagged & nxt); b += len(base); bh += len(base & nxt)
    pct = lambda x, y: round(100 * x / y, 1) if y else None
    return {"kind": kind, "months": len(months), "flagged_area_months": f, "flagged_with_a_case_next_month_pct": pct(fh, f),
            "all_areas_with_3_or_more_recent_cases": b, "those_with_a_case_next_month_pct": pct(bh, b)}


def build(cases: list[Case], kind: str, method: str, h: float, size_km: float, as_of: dt.date | None = None) -> list[dict]:
    """The ranking as of the day after the register's last date, with what the screen needs for each area."""
    cases = [c for c in cases if area_of(c, kind, size_km)]
    as_of = as_of or (max(c.date for c in cases) + dt.timedelta(days=1))
    by = defaultdict(list)
    for c in cases:
        by[area_of(c, kind, size_km)].append(c)
    hist = [(area_of(c, kind, size_km), c.date) for c in cases if c.date < as_of]
    last_seen = {a: max(c.date for c in cs) for a, cs in by.items()}
    s = scores(hist, as_of, method, h)
    em = emerging(hist, as_of)
    out = []
    for r, a in enumerate(rank(s, last_seen), 1):
        cs = by[a]
        names = defaultdict(int)
        for c in cs:
            names[c.locality] += 1
        out.append({"kind": kind, "rank": r, "area": a, "label": max(names, key=names.get), "score": round(s[a], 3), "n_cases": len(cs),
                    "n_90": sum(1 for c in cs if 0 < (as_of - c.date).days <= 90), "n_prior_90": sum(1 for c in cs if 90 < (as_of - c.date).days <= 180),
                    "emerging": int(a in em), "last": last_seen[a].isoformat(), "lat": round(statistics.mean(c.lat for c in cs), 5),
                    "lon": round(statistics.mean(c.lon for c in cs), 5), "n_villages": len(names), "stations": sorted({c.station_code for c in cs}),
                    "top_nature": max({c.nature for c in cs}, key=lambda n: sum(1 for c in cs if c.nature == n)), "case_ids": [c.case_id for c in cs]})
    return out
